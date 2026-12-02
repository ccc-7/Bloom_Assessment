"""First-pass schema and core relationship validation, not research certification."""
from dataclasses import dataclass, field
from datetime import datetime, date
import hashlib
import math
import re
from pathlib import Path

from .contracts import FIELDS, DATA_TABLES, BLOOM, columns, enums


class ValidationError(ValueError):
    """Only safe rule codes are exposed; never include record text or secrets."""


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    @property
    def valid(self):
        return not self.errors
    def raise_for_errors(self):
        if self.errors:
            raise ValidationError(self.errors)


def convert(value, kind):
    from .data import strict_json
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, str) and value in ('None', 'nan', 'null'):
        raise ValueError('null literal')
    if kind == 'bool':
        if type(value) is bool:
            return value
        if value not in ('true', 'false'):
            raise ValueError('bool')
        return value == 'true'
    if kind in ('int', 'float'):
        if type(value) is bool:
            raise ValueError('number')
        if kind == 'int':
            if not re.fullmatch(r'-?\d+', str(value)):
                raise ValueError('int')
            return int(value)
        number = float(value)
        if not math.isfinite(number):
            raise ValueError('float')
        return number
    if kind.startswith('JSON'):
        value = strict_json(value) if isinstance(value, str) else value
        expected = list if kind == 'JSON array' else dict
        if not isinstance(value, expected):
            raise ValueError('json type')
        # Reject nonfinite values also in programmatically constructed data.
        import json
        json.dumps(value, allow_nan=False)
        return value
    if not isinstance(value, str):
        raise ValueError('string')
    if kind == 'datetime':
        if not value.endswith('Z'):
            raise ValueError('utc')
        datetime.fromisoformat(value[:-1] + '+00:00')
    if kind == 'date':
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
            raise ValueError('date')
        date.fromisoformat(value)
    if kind == 'sha256' and not re.fullmatch(r'[a-fA-F0-9]{64}', value):
        raise ValueError('hash')
    return value


def validate_table(table, rows):
    report = Report()
    seen = set()
    for index, row in enumerate(rows):
        prefix = f'{table}[{index}]'
        if set(row) != set(columns(table)):
            report.errors.append(prefix + '.fields')
            continue
        for spec in FIELDS[table]:
            name, kind, required = spec[:3]
            try:
                value = convert(row[name], kind)
                if value != row[name] or type(value) != type(row[name]):
                    raise ValueError('typed values required')
                if required == 'R' and value is None:
                    raise ValueError('required')
                allowed = enums(spec)
                if value is not None and allowed and value not in allowed:
                    raise ValueError('enum')
                if name == 'secondary_blooms' and value is not None:
                    if len(value) != len(set(value)) or any(v not in BLOOM for v in value):
                        raise ValueError('labels')
                if name in ('input_tokens', 'output_tokens', 'latency_ms', 'cost_amount',
                            'n_expected', 'n_success', 'n_failed', 'n_abstained') and value is not None and value < 0:
                    raise ValueError('negative')
                if name == 'sequence_no' and value is not None and value <= 0:
                    raise ValueError('sequence')
            except (ValueError, TypeError, OverflowError):
                report.errors.append(prefix + '.' + name + '.type_required_or_enum')
        keys = [f[0] for f in FIELDS[table] if 'PK' in f[3]]
        key = tuple(row[k] for k in keys)
        try:
            if key in seen:
                report.errors.append(prefix + '.duplicate_pk')
            seen.add(key)
        except TypeError:
            report.errors.append(prefix + '.pk_type')
        def required(*names):
            if any(row[n] is None for n in names):
                report.errors.append(prefix + '.conditional_required')
        def empty(*names):
            if any(row[n] is not None for n in names):
                report.errors.append(prefix + '.conditional_null')
        if table in ('generation_runs', 'experiment_runs'):
            if row['status'] != 'planned':
                required('started_at')
            if row['status'] not in ('planned', 'running'):
                required('finished_at')
            if table == 'generation_runs':
                if row['status'] == 'success':
                    required('generated_at')
                else:
                    empty('generated_at')
        if 'cost_basis' in row:
            if row['cost_basis'] in ('actual', 'estimated'):
                required('cost_amount', 'currency')
                if row['cost_basis'] == 'estimated':
                    required('pricing_version')
            else:
                empty('cost_amount', 'currency', 'pricing_version')
            if row['status'] == 'failed':
                required('error_code')
        if table == 'predictions':
            if row['status'] == 'success':
                required('predicted_bloom')
            else:
                empty('predicted_bloom')
        if table in ('predictions', 'answer_predictions'):
            if row['status'] == 'abstained':
                required('abstention_reason')
            else:
                empty('abstention_reason')
            confidence, scores = row['confidence'], row['scores_json']
            if (confidence is None) != (row['confidence_kind'] == 'none') or (scores is None) != (row['score_type'] == 'none'):
                report.errors.append(prefix + '.score_nullability')
            if confidence is not None and (type(confidence) not in (int, float) or not 0 <= confidence <= 1):
                report.errors.append(prefix + '.confidence_range')
            if scores is not None:
                if not isinstance(scores, dict) or set(scores) != set(BLOOM) or any(type(v) not in (int, float) or not math.isfinite(v) for v in scores.values()):
                    report.errors.append(prefix + '.score_vector')
                elif row['score_type'] == 'probability':
                    label = row.get('predicted_bloom', row.get('predicted_demonstrated_bloom'))
                    if any(not 0 <= v <= 1 for v in scores.values()) or abs(sum(scores.values()) - 1) > 1e-6 or label not in scores or confidence is None or abs(scores.get(label, 0) - confidence) > 1e-6:
                        report.errors.append(prefix + '.probability')
            if (row['score_type'] == 'probability') != (row['confidence_kind'] in ('model_probability', 'calibrated_probability')):
                report.errors.append(prefix + '.score_kind')
    return report


def validate_dataset(tables):
    """Validate seven master tables and core semantics; experimental tables are separate."""
    result = Report()
    if set(tables) != set(DATA_TABLES):
        return Report(['dataset.tables'])
    for table, rows in tables.items():
        result.errors.extend(validate_table(table, rows).errors)
    if result.errors:
        return result
    indexes = {t: {r[columns(t)[0]]: r for r in tables[t]} for t in DATA_TABLES}
    def error(code):
        result.errors.append(code)
    def require(row, names, code):
        if any(row[n] is None for n in names.split()):
            error(code)
    def fk(table, value, code):
        if value is not None and value not in indexes[table]:
            error(code)
            return None
        return indexes[table].get(value)
    for t, rows in tables.items():
        for r in rows:
            for spec in FIELDS[t]:
                field_name, key = spec[0], spec[3]
                if t == 'annotation_log' and field_name == 'entity_id':
                    continue  # Polymorphic FK is resolved using entity_type below.
                for target, col in re.findall(r'FK (\w+)\.(\w+)', key):
                    if target in indexes:
                        values = r[field_name] if spec[1] == 'JSON array' else [r[field_name]]
                        for value in values or []:
                            if not isinstance(value, (str, type(None))):
                                error(t + '.' + field_name + '.fk_type')
                            else:
                                fk(target, value, t + '.' + field_name + '.fk')
    logs = tables['annotation_log']
    logseq = set()
    for log in logs:
        identity = (log['entity_type'], log['entity_id'])
        entity = fk('questions' if identity[0] == 'question' else 'answers', identity[1], 'annotation.entity_fk')
        seq = (*identity, log['sequence_no'])
        if seq in logseq:
            error('annotation.sequence_unique')
        logseq.add(seq)
        stage = log['stage']
        role = {'human_final': 'student', 'revision': 'student', 'human_initial': 'student',
                'ai_candidate': 'ai', 'supervisor_check': 'supervisor'}[stage]
        if log['annotator_role'] != role:
            error('annotation.role')
        if stage in ('human_final', 'revision'):
            require(log, 'evidence rationale', 'annotation.final_required')
            if identity[0] == 'question':
                require(log, 'suggested_bloom', 'annotation.question_label')
            else:
                require(log, 'evidence_status suggested_alignment', 'annotation.answer_final')
        if identity[0] == 'question' and (log['suggested_alignment'] or log['evidence_status']):
            error('annotation.question_answer_fields')
        if identity[0] == 'answer':
            if log['evidence_status'] == 'present':
                require(log, 'suggested_bloom', 'annotation.answer_label')
            elif log['evidence_status'] in ('no_evidence', 'uncertain') and log['suggested_bloom']:
                error('annotation.no_evidence_label')
        for field_name, trigger in [('prior_annotation_id', 'revision'), ('reviewed_annotation_id', 'supervisor_check')]:
            if stage == trigger:
                require(log, field_name, 'annotation.reference_required')
                prior = indexes['annotation_log'].get(log[field_name])
                if prior and ((prior['entity_type'], prior['entity_id']) != identity or prior['sequence_no'] >= log['sequence_no']):
                    error('annotation.reference_order')
        if stage == 'ai_candidate':
            require(log, 'generation_id', 'annotation.generation_required')
            generation = indexes['generation_runs'].get(log['generation_id'])
            if generation and generation['purpose'] != 'ai_annotation':
                error('annotation.generation_purpose')
        if entity and stage == 'human_initial' and identity[0] == 'question' and entity['context_status'] == 'complete' and entity['context_text'] is None:
            require(log, 'rationale', 'annotation.self_contained_rationale')
    for g in tables['groups']:
        if g['split'] != 'unassigned':
            require(g, 'split_version', 'group.split_version')
        if g['calibration_flag'] and g['split'] not in ('train', 'unassigned'):
            error('group.calibration_split')
    versions = {g['split_version'] for g in tables['groups'] if g['split'] != 'unassigned'}
    if len(versions) > 1:
        error('group.split_versions')
    fingerprints = {}
    for q in tables['questions']:
        fingerprint = ' '.join(((q['context_text'] or '') + '\n' + q['question_text']).split())
        if fingerprint in fingerprints and fingerprints[fingerprint] != q['group_id']:
            error('questions.duplicate_cross_group')
        fingerprints[fingerprint] = q['group_id']
    for table, label in [('questions', 'final_bloom'), ('answers', 'demonstrated_bloom')]:
        for r in tables[table]:
            kind = 'question' if table == 'questions' else 'answer'
            accepted = r['review_status'] == 'accepted'
            if r['review_status'] in ('excluded', 'needs_resolution'):
                require(r, 'exclusion_reason', table + '.exclusion_reason')
            if accepted:
                required = 'guideline_version final_reviewer reviewed_at final_annotation_id'
                required += ' final_bloom annotation_evidence annotation_rationale' if kind == 'question' else ' alignment_status answer_evidence alignment_rationale feedback_suggestion'
                require(r, required, table + '.accepted_required')
                log = indexes['annotation_log'].get(r['final_annotation_id'])
                candidates = [l for l in logs if (l['entity_type'], l['entity_id']) == (kind, r[columns(table)[0]]) and l['stage'] in ('human_final', 'revision') and l['decision'] == 'confirmed' and l['annotator_role'] == 'student']
                current = max(candidates, key=lambda l: l['sequence_no'], default=None)
                if log is None or log is not current:
                    error(table + '.final_pointer')
                else:
                    for master, journal in [(label, 'suggested_bloom'), ('guideline_version', 'rubric_version'), ('final_reviewer', 'annotator_id'), ('reviewed_at', 'annotation_at')]:
                        if r[master] != log[journal]:
                            error(table + '.final_mismatch')
                    if kind == 'answer' and (r['alignment_status'] != log['suggested_alignment'] or r['evidence_status'] != log['evidence_status']):
                        error('answers.final_mismatch')
                    if any(l['decision'] == 'disputed' and l['sequence_no'] > log['sequence_no'] for l in logs if (l['entity_type'], l['entity_id']) == (kind, r[columns(table)[0]])):
                        error(table + '.unresolved_dispute')
            provenance = r['provenance_source_ids']
            if not provenance or any(not isinstance(s, str) for s in provenance) or len(provenance) != len(set(provenance)):
                error(table + '.provenance')
                continue
            for source in provenance:
                fk('source_manifest', source, table + '.provenance_fk')
            if kind == 'question':
                if r['source_id'] not in provenance:
                    error('questions.source_lineage')
                group = indexes['groups'].get(r['group_id'])
                if group and r['source_type'] != 'authentic_en' and group['split'] in ('dev', 'test'):
                    error('questions.synthetic_split')
                if r['source_type'] in ('authentic_en', 'translated', 'adapted'):
                    require(r, 'original_text_ref', 'questions.original_ref')
                if r['source_type'] in ('translated', 'adapted'):
                    require(r, 'parent_question_id text_edit_notes', 'questions.parent_required')
                if r['source_type'] == 'ai_generated' or r['generation_id']:
                    require(r, 'generation_id target_bloom', 'questions.generation_required')
                parent = indexes['questions'].get(r['parent_question_id'])
                if parent and (parent['group_id'] != r['group_id'] or not set(parent['provenance_source_ids']).issubset(provenance)):
                    error('questions.parent_group_lineage')
                chain, cursor = set(), r
                while cursor:
                    if cursor['question_id'] in chain:
                        error('questions.parent_cycle')
                        break
                    chain.add(cursor['question_id'])
                    cursor = indexes['questions'].get(cursor['parent_question_id'])
                if not any(t['course_code'] == r['course_code'] and t['topic_code'] == r['topic_code'] for t in tables['topic_registry']):
                    error('questions.topic_fk')
                if r['ambiguity_flag'] or r['context_status'] != 'complete':
                    require(r, 'ambiguity_notes', 'questions.ambiguity_notes')
                if accepted and r['context_status'] != 'complete':
                    error('questions.context_incomplete')
                if r['context_status'] == 'complete' and r['context_text'] is None:
                    support = r['annotation_rationale'] if accepted else next((l['rationale'] for l in logs if l['entity_type'] == 'question' and l['entity_id'] == r['question_id'] and l['stage'] == 'human_initial'), None)
                    if not support:
                        error('questions.self_contained_evidence')
                if accepted and r['annotation_evidence'] not in (r['question_text'] + '\n' + (r['context_text'] or '')):
                    error('questions.evidence_not_in_input')
            else:
                q = indexes['questions'].get(r['question_id'])
                if q and (not set(q['provenance_source_ids']).issubset(provenance) or (accepted and q['review_status'] != 'accepted')):
                    error('answers.parent_lineage_or_status')
                if r['answer_source_type'] == 'ai_generated':
                    require(r, 'generation_id', 'answers.generation_required')
                if r['evidence_status'] != 'no_evidence':
                    require(r, 'answer_text', 'answers.text_required')
                if r['evidence_status'] == 'present':
                    require(r, 'demonstrated_bloom', 'answers.bloom_required')
                elif r['demonstrated_bloom'] is not None:
                    error('answers.no_evidence_bloom')
                if accepted and r['alignment_status'] != 'demonstrates':
                    require(r, 'missing_reasoning', 'answers.missing_reasoning')
    for s in tables['source_manifest']:
        if s['permission_status'] == 'approved_for_defined_use':
            require(s, 'permission_evidence_ref permission_checked_on permission_reviewer', 'source.permission_evidence')
        if any(s[f[0]] == 'conditional' for f in FIELDS['source_manifest'] if f[0].endswith('_permission')):
            require(s, 'permission_conditions', 'source.conditions')
        if s['external_api_permission'] in ('allowed', 'conditional'):
            require(s, 'external_api_scope_json', 'source.api_scope')
    for generation in tables['generation_runs']:
        if generation['status'] == 'success' and not generation['output_refs_json']:
            error('generation.outputs_required')
    topic_versions = {r['version'] for r in tables['topic_registry']}
    if len(topic_versions) > 1:
        error('topic.multiple_versions')
    return result


def check_permission(source, operation, service=None):
    if operation not in ('local_research', 'external_api'):
        raise ValidationError(['permission.operation'])
    value = source[operation + '_permission']
    if source['permission_status'] != 'approved_for_defined_use' or value not in ('allowed', 'conditional'):
        raise ValidationError(['permission.denied_or_unknown'])
    if value == 'conditional' and (not source['conditions_satisfied'] or not source['permission_conditions']):
        raise ValidationError(['permission.conditions'])
    if operation == 'external_api':
        scope = source['external_api_scope_json']
        if not isinstance(scope, dict) or not isinstance(service, dict) or any(
            not scope.get(k) or scope[k] != service.get(k) for k in ('provider', 'service', 'region', 'purpose')):
            raise ValidationError(['permission.api_scope'])
        if not scope.get('retention_conditions') or not scope.get('evidence_ref'):
            raise ValidationError(['permission.api_evidence'])


def validate_manifest(manifest, directory):
    """Basic manifest keys, safe paths and seven table byte hashes/headers/counts.

    Does not certify cohort, semantic annotation quality or actual legal permission.
    """
    from .data import read_csv
    report = Report()
    keys = {'manifest_version', 'dataset_version', 'schema_version', 'guideline_version',
            'topic_registry_version', 'status', 'created_at', 'created_by', 'files',
            'split', 'authorized_cohorts', 'counts', 'validation', 'lineage', 'notes'}
    if not isinstance(manifest, dict) or set(manifest) != keys:
        return Report(['manifest.fields'])
    if manifest['manifest_version'] != '0.1.1' or manifest['schema_version'] != '0.1.1' or manifest['status'] not in ('draft', 'frozen'):
        report.errors.append('manifest.version_or_status')
    for key in ('dataset_version', 'guideline_version', 'topic_registry_version', 'created_by'):
        if not isinstance(manifest[key], str) or not manifest[key].strip():
            report.errors.append('manifest.' + key)
    try:
        convert(manifest['created_at'], 'datetime')
        if manifest['created_at'] is None:
            raise ValueError('created_at')
    except (ValueError, TypeError):
        report.errors.append('manifest.created_at')
    shapes = {
        'split': {'version', 'seed', 'algorithm', 'config_ref', 'config_sha256', 'frozen_at', 'group_roster_ref', 'group_roster_sha256'},
        'counts': {'table_rows', 'questions_by_split', 'answers_by_split', 'questions_by_label', 'questions_by_review_status', 'answers_by_review_status', 'questions_by_source_type', 'groups_by_split'},
        'validation': {'status', 'checked_at', 'validator_version', 'report_ref', 'report_sha256'},
        'lineage': {'previous_dataset_version', 'previous_manifest_sha256', 'change_reason'},
    }
    for key, shape in shapes.items():
        if not isinstance(manifest[key], dict) or set(manifest[key]) != shape:
            report.errors.append('manifest.' + key + '.structure')
    if not isinstance(manifest['authorized_cohorts'], list):
        report.errors.append('manifest.cohorts.structure')
    if report.errors:
        return report
    if manifest['status'] == 'frozen' and (manifest['validation']['status'] != 'passed' or not manifest['split']['frozen_at'] or not manifest['authorized_cohorts']):
        report.errors.append('manifest.freeze_prerequisites')
    expected = {t + '.csv' for t in DATA_TABLES}
    if not isinstance(manifest['files'], dict) or set(manifest['files']) != expected:
        return Report(report.errors + ['manifest.files'])
    base = Path(directory).resolve()
    used = set()
    for name, entry in manifest['files'].items():
        try:
            if set(entry) != {'path', 'sha256', 'row_count', 'columns', 'encoding', 'newline'}:
                raise ValueError('entry')
            relative = entry['path']
            if not isinstance(relative, str) or '\\' in relative or ':' in relative or '..' in Path(relative).parts:
                raise ValueError('path')
            target = (base / relative).resolve()
            if not target.is_relative_to(base) or target == base or target in used:
                raise ValueError('escape or duplicate')
            used.add(target)
            if hashlib.sha256(target.read_bytes()).hexdigest() != entry['sha256'].lower():
                raise ValueError('hash')
            table = name[:-4]
            rows = read_csv(target, table)
            report.errors.extend(validate_table(table, rows).errors)
            if entry['encoding'] != 'UTF-8' or entry['newline'] != 'LF' or entry['columns'] != list(columns(table)) or type(entry['row_count']) is not int or entry['row_count'] != len(rows):
                raise ValueError('metadata')
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            report.errors.append('manifest.' + name + '.file_integrity')
    return report
