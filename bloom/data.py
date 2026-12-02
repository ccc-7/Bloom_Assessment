"""Strict CSV reading and fail-closed model input export. No network or writes."""
import csv
import io
import json
from pathlib import Path

from .contracts import DATA_TABLES, FIELDS, columns


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    def invalid(_):
        raise ValueError('nonfinite JSON number')
    return json.loads(text, object_pairs_hook=pairs, parse_constant=invalid)


def read_csv(path, table):
    """Return typed dictionaries, preserving nonblank text and string IDs."""
    from .validation import ValidationError, convert
    raw = Path(path).read_bytes()
    if raw.startswith(b'\xef\xbb\xbf') or b'\r' in raw:
        raise ValidationError(['csv.encoding_or_newline'])
    try:
        reader = csv.DictReader(io.StringIO(raw.decode('utf-8'), newline=''), strict=True)
        if tuple(reader.fieldnames or ()) != columns(table):
            raise ValidationError([f'{table}.header'])
        rows = []
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValidationError([f'{table}.row_width'])
            rows.append({f[0]: convert(row[f[0]], f[1]) for f in FIELDS[table]})
        return rows
    except (UnicodeError, csv.Error, ValueError, TypeError):
        raise ValidationError([f'{table}.csv_parse']) from None


def load_dataset(directory):
    return {name: read_csv(Path(directory) / (name + '.csv'), name) for name in DATA_TABLES}


def export_input(tables, entity_id, task, *, operation='local_research', service=None,
                 usage='development_fixture'):
    """Development-only, in-memory helper; not a dataset release authorization.

    Formal train/dev/test workflows must use export_experiment_inputs, which
    reloads the on-disk package and validates its manifest and cohort.
    """
    from .validation import validate_dataset, ValidationError, check_permission
    if usage != 'development_fixture':
        raise ValidationError(['export.formal_requires_package_gate'])
    validate_dataset(tables).raise_for_errors()
    if task not in ('question_classification', 'independent_answer_classification',
                    'question_conditioned_answer_analysis'):
        raise ValidationError(['export.task'])
    questions = {q['question_id']: q for q in tables['questions']}
    try:
        answer = None if task == 'question_classification' else next(
            a for a in tables['answers'] if a['answer_id'] == entity_id)
        question = questions[entity_id if answer is None else answer['question_id']]
    except (KeyError, StopIteration):
        raise ValidationError(['export.entity']) from None
    entities = [question] + ([] if answer is None else [answer])
    if any(e['review_status'] != 'accepted' for e in entities):
        raise ValidationError(['export.not_accepted'])
    group = next(g for g in tables['groups'] if g['group_id'] == question['group_id'])
    if group['split'] == 'unassigned' or not group['frozen_at']:
        raise ValidationError(['export.split_not_frozen'])
    sources = {s['source_id']: s for s in tables['source_manifest']}
    for source_id in {s for e in entities for s in e['provenance_source_ids']}:
        check_permission(sources[source_id], operation, service)
    if task == 'independent_answer_classification':
        return {'answer_text': answer['answer_text']}
    result = {key: question[key] for key in ('question_text', 'context_text')}
    if answer is not None:
        result['answer_text'] = answer['answer_text']
    return result


def export_experiment_inputs(directory, cohort_id, *, usage, operation='local_research',
                             service=None, run=None, related_runs=(), manifest_name='dataset_manifest.json',
                             previous_manifests=None, task=None, related_predictions=(),
                             related_answer_predictions=()):
    """Formal gate: usage is training, development, or heldout_evaluation.

    No status mutation and no API calls. Returns text-only records in roster order.
    A test cohort requires a complete planned experiment run with a locked config.

    Training purpose maps to question_classification or independent_answer_classification,
    selected by task (or inferred from entity_type). A supplied run still describes
    dev/test evaluation; its config must name this training_cohort_id. No train value
    is added to experiment_runs.evaluation_split. Historical baseline dependencies
    require related_runs plus related_predictions/related_answer_predictions; terminal
    run headers alone cannot establish that components completed their roster.
    A tfidf_svm run always requires a task-matched training_cohort_id in its checked
    config, even when exporting evaluation inputs; validate_experiments enforces it.
    """
    from .release import inspect_package, input_text, safe_path, digest, time_value, cohort_supports_task
    from .experiments import validate_experiments
    from .validation import ValidationError
    package = inspect_package(directory, manifest_name, previous_manifests=previous_manifests)
    package.raise_for_errors()
    cohort = package.cohorts.get(cohort_id)
    if cohort is None:
        raise ValidationError(['export.cohort'])
    c, roster = cohort
    splits = {'training': 'train', 'development': 'dev', 'heldout_evaluation': 'test'}
    if usage not in splits or c['split'] != splits[usage]:
        raise ValidationError(['export.usage_split'])
    if (usage == 'training') != (c['purpose'] == 'training'):
        raise ValidationError(['export.purpose'])
    effective_task = task or (run.get('task') if isinstance(run, dict) else None)
    if effective_task is None:
        effective_task = ({'question': 'question_classification', 'answer': 'independent_answer_classification'}[c['entity_type']]
                          if usage == 'training' else c['purpose'])
    if not cohort_supports_task(c, effective_task, training=usage == 'training'):
        raise ValidationError(['export.cohort_task'])
    if operation not in c['allowed_operations'] or (operation == 'external_api' and service not in c['external_services']):
        raise ValidationError(['export.cohort_permission'])
    if run is not None and not isinstance(run, dict):
        raise ValidationError(['export.run_structure'])
    if run is not None and run.get('method') in ('qwen_zero_shot', 'qwen_few_shot', 'question_conditioned_qwen') and operation != 'external_api':
        raise ValidationError(['export.qwen_requires_external_permission'])
    if usage == 'heldout_evaluation' and run is None:
        raise ValidationError(['export.test_requires_locked_run'])
    if run is not None:
        if (run.get('cohort_id') != cohort_id and usage != 'training') or run.get('status') != 'planned' or run.get('task') != effective_task:
            raise ValidationError(['export.run_binding'])
        validate_experiments(package.tables, [run, *related_runs], list(related_predictions),
                             list(related_answer_predictions), package, directory).raise_for_errors()
        if usage == 'training':
            config = strict_json(safe_path(directory, run['config_ref']).read_text(encoding='utf-8'))
            if config.get('training_cohort_id') != cohort_id:
                raise ValidationError(['export.training_run_config'])
        if usage == 'heldout_evaluation':
            if not run['configuration_locked_at'] or time_value(run['configuration_locked_at']) < time_value(package.manifest['split']['frozen_at']):
                raise ValidationError(['export.test_lock'])
    # Recheck operation-specific permission, never rely solely on a cached report.
    from .validation import check_permission
    sources = {s['source_id']: s for s in package.tables['source_manifest']}
    questions = {q['question_id']: q for q in package.tables['questions']}
    answers = {a['answer_id']: a for a in package.tables['answers']}
    output = []
    for item in roster:
        entity = (questions if c['entity_type'] == 'question' else answers)[item['entity_id']]
        for sid in entity['provenance_source_ids']:
            check_permission(sources[sid], operation, service)
        output.append(input_text(package.tables, item['entity_id'], c['entity_type'], c['purpose']))
    # Detect post-validation tampering before handing any text to a caller.
    if any(digest(safe_path(directory, ref).read_bytes()) != checksum
           for ref, checksum in package.artifact_hashes.items()):
        raise ValidationError(['export.package_changed'])
    return output
