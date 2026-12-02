"""Read-only dataset release gates for frozen interface 0.1.1.

Reports and roster encodings are local artifacts, not extra CSV columns.
Every formal export revalidates bytes; a prior report is never an access token.
"""
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath

from jsonschema import Draft202012Validator, FormatChecker

from .contracts import ALIGN, BLOOM, DATA_TABLES, REVIEW, SPLIT, columns
from .data import read_csv, strict_json
from .validation import ValidationError, check_permission, validate_dataset, validate_table


VALIDATOR_VERSION = 'release-gates-0.1.1-r1'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')


def safe_path(root, reference):
    if not isinstance(reference, str) or not reference or '\\' in reference or ':' in reference:
        raise ValidationError(['artifact.path'])
    relative = PurePosixPath(reference)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValidationError(['artifact.path'])
    base = Path(root).resolve()
    target = (base / reference).resolve()
    if target == base or not target.is_relative_to(base):
        raise ValidationError(['artifact.escape'])
    return target


def binding_artifacts(artifacts, directory, manifest_name, report_ref):
    """One exclusion rule for report production and verification, including aliases.

    Excluded files still remain in artifact_hashes/snapshots for integrity checks.
    """
    excluded = {safe_path(directory, manifest_name)}
    if report_ref is not None:
        excluded.add(safe_path(directory, report_ref))
    return {ref: checksum for ref, checksum in artifacts.items()
            if safe_path(directory, ref) not in excluded}


def cohort_supports_task(cohort, task, *, training=False):
    """Data purpose is distinct from model task; training is never evaluation."""
    entity = {'question_classification': 'question',
              'independent_answer_classification': 'answer',
              'answer_analysis': 'answer'}.get(task)
    if training:
        return (task in ('question_classification', 'independent_answer_classification')
                and cohort['purpose'] == 'training' and cohort['split'] == 'train'
                and cohort['entity_type'] == entity)
    return (entity is not None and cohort['purpose'] == task
            and cohort['entity_type'] == entity and cohort['split'] in ('dev', 'test'))


def time_value(value):
    if not isinstance(value, str) or not value.endswith('Z'):
        raise ValueError('UTC timestamp required')
    return datetime.fromisoformat(value[:-1] + '+00:00')


def obj(fields):
    return dict(type='object', properties=fields, required=list(fields), additionalProperties=False)


TEXT = dict(type='string', minLength=1, pattern=r'\S')
HASH = dict(type='string', pattern=r'^[0-9a-fA-F]{64}$')
TIME = dict(type='string', format='date-time', pattern='Z$')
COUNT = dict(type='integer', minimum=0)


def nullable(schema):
    return {'anyOf': [schema, {'type': 'null'}]}


def array(schema, minimum=0):
    return dict(type='array', items=schema, minItems=minimum, uniqueItems=True)


def enum(values):
    return {'enum': list(values)}


FILE_ENTRY = obj(dict(path=TEXT, sha256=HASH, row_count=COUNT,
    columns=array(TEXT, 1), encoding={'const': 'UTF-8'}, newline={'const': 'LF'}))
COHORT = obj(dict(cohort_id=TEXT, entity_type=enum(('question', 'answer')),
    split=enum(('train', 'dev', 'test')),
    purpose=enum(('training', 'question_classification', 'independent_answer_classification', 'answer_analysis')),
    input_policy_version=TEXT, roster_ref=TEXT, roster_file_sha256=HASH, cohort_sha256=HASH,
    entity_count=COUNT, allowed_operations=array(enum(('local_research', 'external_api')), 1),
    external_services=array(obj({k: TEXT for k in ('provider', 'service', 'region', 'purpose')})),
    permission_evidence_refs=array(TEXT, 1), permission_checked_at=TIME,
    permission_reviewer_id=TEXT, frozen_at=nullable(TIME)))
COUNTS = obj(dict(table_rows=obj({t + '.csv': COUNT for t in DATA_TABLES}),
    questions_by_split=obj({s: COUNT for s in SPLIT}),
    answers_by_split=obj({s: COUNT for s in SPLIT}),
    questions_by_label=obj({s: COUNT for s in (*BLOOM, 'unresolved')}),
    questions_by_review_status=obj({s: COUNT for s in REVIEW}),
    answers_by_review_status=obj({s: COUNT for s in REVIEW}),
    questions_by_source_type=obj({s: COUNT for s in ('authentic_en', 'translated', 'adapted', 'ai_generated')}),
    groups_by_split=obj({s: COUNT for s in SPLIT})))
MANIFEST_SCHEMA = obj(dict(manifest_version={'const': '0.1.1'}, dataset_version=TEXT,
    schema_version={'const': '0.1.1'}, guideline_version=TEXT, topic_registry_version=TEXT,
    status=enum(('draft', 'frozen')), created_at=TIME, created_by=TEXT,
    files=obj({t + '.csv': FILE_ENTRY for t in DATA_TABLES}),
    split=obj(dict(version=nullable(TEXT), seed=nullable({'type': 'integer'}),
        algorithm=nullable(TEXT), config_ref=nullable(TEXT), config_sha256=nullable(HASH),
        frozen_at=nullable(TIME), group_roster_ref=nullable(TEXT), group_roster_sha256=nullable(HASH))),
    authorized_cohorts=array(COHORT), counts=COUNTS,
    validation=obj(dict(status=enum(('not_run', 'passed', 'failed')), checked_at=nullable(TIME),
        validator_version=nullable(TEXT), report_ref=nullable(TEXT), report_sha256=nullable(HASH))),
    lineage=obj(dict(previous_dataset_version=nullable(TEXT), previous_manifest_sha256=nullable(HASH),
        change_reason=TEXT)), notes=nullable(TEXT)))


def actual_counts(tables):
    questions = {r['question_id']: r for r in tables['questions']}
    groups = {r['group_id']: r for r in tables['groups']}
    def counted(rows, getter, keys):
        counts = Counter(getter(r) for r in rows)
        return {k: counts[k] for k in keys}
    return dict(table_rows={t + '.csv': len(tables[t]) for t in DATA_TABLES},
        questions_by_split=counted(tables['questions'], lambda q: groups[q['group_id']]['split'], SPLIT),
        answers_by_split=counted(tables['answers'], lambda a: groups[questions[a['question_id']]['group_id']]['split'], SPLIT),
        questions_by_label=counted(tables['questions'], lambda q: q['final_bloom'] or 'unresolved', (*BLOOM, 'unresolved')),
        questions_by_review_status=counted(tables['questions'], lambda q: q['review_status'], REVIEW),
        answers_by_review_status=counted(tables['answers'], lambda a: a['review_status'], REVIEW),
        questions_by_source_type=counted(tables['questions'], lambda q: q['source_type'],
            ('authentic_en', 'translated', 'adapted', 'ai_generated')),
        groups_by_split=counted(tables['groups'], lambda g: g['split'], SPLIT))


def input_text(tables, entity_id, entity_type, purpose):
    questions = {q['question_id']: q for q in tables['questions']}
    if entity_type == 'question':
        q = questions[entity_id]
        return {k: q[k] for k in ('question_text', 'context_text')}
    a = next(a for a in tables['answers'] if a['answer_id'] == entity_id)
    if purpose == 'independent_answer_classification':
        return {'answer_text': a['answer_text']}
    # Training answer classifiers must use the independent policy, never context.
    if purpose == 'training':
        return {'answer_text': a['answer_text']}
    q = questions[a['question_id']]
    return dict(question_text=q['question_text'], context_text=q['context_text'], answer_text=a['answer_text'])


def canonical_roster(rows):
    return b''.join(canonical(r) + b'\n' for r in sorted(rows, key=lambda r: r['entity_id']))


@dataclass
class PackageReport:
    errors: dict = field(default_factory=lambda: {k: [] for k in ('csv', 'core', 'manifest', 'freeze')})
    tables: dict = field(default_factory=dict, repr=False)
    manifest: dict = field(default_factory=dict, repr=False)
    cohorts: dict = field(default_factory=dict, repr=False)
    artifact_hashes: dict = field(default_factory=dict, repr=False)

    @property
    def csv_valid(self):
        return set(self.tables) == set(DATA_TABLES) and not self.errors['csv']

    @property
    def core_valid(self):
        return self.csv_valid and not self.errors['core']

    @property
    def manifest_valid(self):
        return self.core_valid and not self.errors['manifest']

    @property
    def frozen(self):
        return self.manifest_valid and not self.errors['freeze']

    def raise_for_errors(self, frozen=True):
        if not (self.frozen if frozen else self.manifest_valid):
            raise ValidationError([f'{stage}.{code}' for stage, errors in self.errors.items()
                                   if frozen or stage != 'freeze' for code in errors])


def inspect_package(directory, manifest_name='dataset_manifest.json', *, previous_manifests=None):
    """Never writes frozen state or trusts a previous successful report."""
    result = PackageReport()
    snapshots = {}
    bound_report = None
    def read(reference, expected=None):
        path = safe_path(directory, reference)
        raw = path.read_bytes()
        checksum = digest(raw)
        if expected is not None and checksum != expected.lower():
            raise ValidationError(['artifact.hash'])
        snapshots[path] = checksum
        result.artifact_hashes[reference] = checksum
        return raw
    def document(reference, expected=None):
        return strict_json(read(reference, expected).decode('utf-8'))
    try:
        m = document(manifest_name)
        result.manifest = m
        errors = list(Draft202012Validator(MANIFEST_SCHEMA, format_checker=FormatChecker()).iter_errors(m))
        if errors:
            result.errors['manifest'].append('structure')
            result.errors['csv'].append('unresolved_file_map')
            return result
        targets = set()
        for name, entry in m['files'].items():
            path = safe_path(directory, entry['path'])
            if path in targets:
                raise ValidationError(['files.duplicate_path'])
            targets.add(path)
            raw = read(entry['path'])
            if digest(raw) != entry['sha256'].lower():
                result.errors['manifest'].append('files.hash')
            table = name[:-4]
            rows = read_csv(path, table)
            result.tables[table] = rows
            result.errors['csv'].extend(validate_table(table, rows).errors)
            if entry['row_count'] != len(rows) or entry['columns'] != list(columns(table)):
                result.errors['manifest'].append('files.metadata')
        if not result.csv_valid:
            return result
        result.errors['core'].extend(validate_dataset(result.tables).errors)
        if not result.core_valid:
            return result
        t = result.tables
        from .experiments import validate_generation
        result.errors['core'].extend(validate_generation(t, m['dataset_version']).errors)
        if not result.core_valid:
            return result
        if m['counts'] != actual_counts(t):
            result.errors['manifest'].append('counts.mismatch')
        if any(r['version'] != m['topic_registry_version'] for r in t['topic_registry']):
            result.errors['manifest'].append('topic_version')
        if any(r['review_status'] == 'accepted' and r['guideline_version'] != m['guideline_version']
               for name in ('questions', 'answers') for r in t[name]):
            result.errors['manifest'].append('guideline_version')
        split = m['split']
        allocated = [g for g in t['groups'] if g['split'] != 'unassigned']
        if allocated:
            if any(split[k] is None for k in ('version', 'algorithm', 'config_ref', 'config_sha256',
                                              'group_roster_ref', 'group_roster_sha256')):
                raise ValidationError(['split.required'])
            config = document(split['config_ref'], split['config_sha256'])
            if not isinstance(config, dict) or not config:
                raise ValidationError(['split.config'])
            roster = document(split['group_roster_ref'], split['group_roster_sha256'])
            expected = sorted(({k: g[k] for k in ('group_id', 'split', 'split_version')}
                               for g in t['groups']), key=lambda g: g['group_id'])
            if roster != expected or any(g['split_version'] != split['version'] for g in allocated):
                result.errors['manifest'].append('split.roster')
            # Config is an implementation artifact; no new CSV fields. Compare any
            # declared actual seed/version to the manifest rather than inventing them.
            if config.get('seed') != split['seed']:
                result.errors['manifest'].append('split.seed')
            if config.get('algorithm') != split['algorithm']:
                result.errors['manifest'].append('split.algorithm')
        elif any(split[k] is not None for k in ('version', 'algorithm', 'config_ref', 'config_sha256',
                                               'group_roster_ref', 'group_roster_sha256', 'frozen_at')):
            result.errors['manifest'].append('split.unassigned')
        if m['status'] == 'frozen':
            if not split['frozen_at'] or not allocated or any(g['frozen_at'] != split['frozen_at'] for g in allocated):
                result.errors['freeze'].append('split.not_frozen')
        elif split['frozen_at'] is not None:
            result.errors['manifest'].append('draft.frozen_at')
        questions = {q['question_id']: q for q in t['questions']}
        answers = {a['answer_id']: a for a in t['answers']}
        groups = {g['group_id']: g for g in t['groups']}
        sources = {s['source_id']: s for s in t['source_manifest']}
        for c in m['authorized_cohorts']:
            cid = c['cohort_id']
            if cid in result.cohorts:
                raise ValidationError(['cohort.duplicate_id'])
            if (c['purpose'] == 'question_classification' and c['entity_type'] != 'question') or (
                c['purpose'] in ('independent_answer_classification', 'answer_analysis') and c['entity_type'] != 'answer'):
                raise ValidationError(['cohort.entity_type'])
            raw = read(c['roster_ref'], c['roster_file_sha256'])
            rows = [strict_json(line) for line in raw.decode('utf-8').splitlines()]
            if any(not isinstance(r, dict) or set(r) != {'entity_id', 'question_id', 'input_sha256'}
                   or any(not isinstance(v, str) for v in r.values()) for r in rows):
                raise ValidationError(['cohort.roster_structure'])
            if len(rows) != c['entity_count'] or len({r['entity_id'] for r in rows}) != len(rows) or rows != sorted(rows, key=lambda r: r['entity_id']) or digest(canonical_roster(rows)) != c['cohort_sha256']:
                raise ValidationError(['cohort.roster_hash_or_count'])
            if not c['input_policy_version']:
                raise ValidationError(['cohort.policy'])
            evidence = set(c['permission_evidence_refs'])
            for ref in evidence:
                if not read(ref).strip():
                    raise ValidationError(['permission.evidence_empty'])
            if ('external_api' in c['allowed_operations']) != bool(c['external_services']):
                raise ValidationError(['cohort.external_services'])
            for r in rows:
                entity = (questions if c['entity_type'] == 'question' else answers).get(r['entity_id'])
                q = questions.get(r['question_id'])
                if entity is None or q is None or (c['entity_type'] == 'question' and entity is not q) or (
                    c['entity_type'] == 'answer' and entity['question_id'] != q['question_id']):
                    raise ValidationError(['cohort.entity_fk'])
                if any(e['review_status'] != 'accepted' for e in (entity, q)) or groups[q['group_id']]['split'] != c['split']:
                    raise ValidationError(['cohort.review_or_split'])
                if digest(canonical(input_text(t, r['entity_id'], c['entity_type'], c['purpose']))) != r['input_sha256']:
                    raise ValidationError(['cohort.input_fingerprint'])
                if c['purpose'] == 'training' and c['split'] != 'train':
                    raise ValidationError(['cohort.training_test_leakage'])
                for sid in set(entity['provenance_source_ids']) | set(q['provenance_source_ids']):
                    source = sources[sid]
                    if source['permission_evidence_ref'] not in evidence:
                        raise ValidationError(['cohort.permission_coverage'])
                    # Storage rights do not imply local or external processing rights.
                    if source['storage_permission'] not in ('allowed', 'conditional'):
                        raise ValidationError(['permission.storage'])
                    if source['storage_permission'] == 'conditional' and not source['conditions_satisfied']:
                        raise ValidationError(['permission.storage_conditions'])
                    for operation in c['allowed_operations']:
                        services = c['external_services'] if operation == 'external_api' else [None]
                        for service in services:
                            check_permission(source, operation, service)
                            if service and source['external_api_scope_json']['evidence_ref'] not in evidence:
                                raise ValidationError(['permission.api_evidence_coverage'])
                    if time_value(c['permission_checked_at']).date().isoformat() < source['permission_checked_on']:
                        raise ValidationError(['permission.checked_at'])
            if c['frozen_at'] != split['frozen_at']:
                raise ValidationError(['cohort.frozen_at'])
            if c['frozen_at'] and time_value(c['permission_checked_at']) > time_value(c['frozen_at']):
                raise ValidationError(['cohort.permission_after_freeze'])
            result.cohorts[cid] = (c, rows)
        validation = m['validation']
        if validation['status'] == 'not_run':
            if any(validation[k] is not None for k in ('checked_at', 'validator_version', 'report_ref', 'report_sha256')):
                raise ValidationError(['validation.not_run_fields'])
        else:
            if any(validation[k] is None for k in ('checked_at', 'validator_version', 'report_ref', 'report_sha256')):
                raise ValidationError(['validation.required'])
            report = document(validation['report_ref'], validation['report_sha256'])
            bound_report = report
            # Report serialization is not defined by the CSV interface: this is the
            # local validator artifact contract, explicitly bound to data bytes.
            expected_binding = {name: entry['sha256'].lower() for name, entry in m['files'].items()}
            if (not isinstance(report, dict) or report.get('dataset_version') != m['dataset_version']
                or report.get('schema_version') != m['schema_version']
                or report.get('validator_version') != validation['validator_version']
                or report.get('checked_at') != validation['checked_at']
                or report.get('file_hashes') != expected_binding or report.get('status') != validation['status']):
                raise ValidationError(['validation.report_binding'])
            if validation['status'] == 'passed' and report.get('errors') != []:
                raise ValidationError(['validation.report_errors'])
            if time_value(validation['checked_at']) < time_value(m['created_at']):
                raise ValidationError(['validation.time'])
        lineage = m['lineage']
        previous = lineage['previous_dataset_version']
        if (previous is None) != (lineage['previous_manifest_sha256'] is None) or previous == m['dataset_version']:
            raise ValidationError(['lineage.previous'])
        if previous is not None:
            # Caller supplies safe local references; no implied directory convention.
            seen = {m['dataset_version']}
            expected_hash = lineage['previous_manifest_sha256']
            while previous is not None:
                if previous in seen or previous not in (previous_manifests or {}):
                    raise ValidationError(['lineage.unresolved_or_cycle'])
                seen.add(previous)
                predecessor = document(previous_manifests[previous], expected_hash)
                if (not Draft202012Validator(MANIFEST_SCHEMA, format_checker=FormatChecker()).is_valid(predecessor)
                    or predecessor['dataset_version'] != previous or predecessor['status'] != 'frozen'):
                    raise ValidationError(['lineage.predecessor'])
                previous = predecessor['lineage']['previous_dataset_version']
                expected_hash = predecessor['lineage']['previous_manifest_sha256']
                if (previous is None) != (expected_hash is None):
                    raise ValidationError(['lineage.reference_pair'])
        if m['status'] != 'frozen' or validation['status'] != 'passed' or not result.cohorts:
            result.errors['freeze'].append('status_or_validation_or_cohorts')
        if m['status'] == 'frozen' and validation['checked_at'] and split['frozen_at']:
            if time_value(validation['checked_at']) > time_value(split['frozen_at']):
                result.errors['freeze'].append('validation_after_freeze')
        if bound_report is not None and bound_report.get('artifact_hashes') != binding_artifacts(
            result.artifact_hashes, directory, manifest_name, validation['report_ref']):
            raise ValidationError(['validation.artifact_binding'])
        # Report itself is deliberately included in these final integrity checks.
        if any(digest(path.read_bytes()) != checksum for path, checksum in snapshots.items()):
            result.errors['manifest'].append('artifact.changed_during_validation')
    except (OSError, ValueError, TypeError, KeyError, StopIteration, AttributeError):
        result.errors['manifest'].append('invalid_or_missing_artifact')
    return result


def validation_record(directory, manifest_name='dataset_manifest.json', *, previous_manifests=None):
    """Build an actual, in-memory audit record; never write or set frozen state.

    A record certifies the inspected structures/bytes, not licence authenticity
    or the truth of human labels. A later artifact change invalidates its binding.
    """
    result = inspect_package(directory, manifest_name, previous_manifests=previous_manifests)
    m = result.manifest if isinstance(result.manifest, dict) else {}
    metadata = m.get('validation') if isinstance(m.get('validation'), dict) else {}
    files = m.get('files') if isinstance(m.get('files'), dict) else {}
    errors = [f'{stage}.{code}' for stage, values in result.errors.items()
              if stage != 'freeze' for code in values]
    return dict(dataset_version=m.get('dataset_version'), schema_version=m.get('schema_version'),
        validator_version=VALIDATOR_VERSION,
        checked_at=datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        status='passed' if result.manifest_valid else 'failed', errors=errors,
        file_hashes={name: entry['sha256'].lower() for name, entry in files.items()
                     if isinstance(entry, dict) and isinstance(entry.get('sha256'), str)},
        artifact_hashes=binding_artifacts(result.artifact_hashes, directory,
                                         manifest_name, metadata.get('report_ref')))
