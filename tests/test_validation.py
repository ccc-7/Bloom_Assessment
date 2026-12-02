"""Entirely synthetic fixtures: never read the historical pilot or production data."""
import copy
import csv
import hashlib
import io
import tempfile
import unittest
from contextlib import contextmanager
from uuid import uuid4
from pathlib import Path

from bloom.contracts import DATA_TABLES, FIELDS, SPEC_SHA256, columns, enums
from bloom.data import read_csv, strict_json
from bloom.validation import ValidationError, validate_dataset, validate_manifest, validate_table

TIME = '2026-12-02T00:00:00Z'


@contextmanager
def temporary_directory():
    cache = Path(__file__).resolve().parents[1] / '.cache'
    cache.mkdir(exist_ok=True)
    folder = cache / ('synthetic_validation_' + uuid4().hex)
    folder.mkdir()  # Default inherited Windows ACL; tempfile's mode=700 is unsuitable here.
    assert folder.resolve().is_relative_to(cache.resolve())
    try:
        yield str(folder)
    finally:
        for child in folder.iterdir():
            child.unlink()
        folder.rmdir()


def row(table, **changes):
    result = {}
    for spec in FIELDS[table]:
        name, kind, required = spec[:3]
        value = None
        if required == 'R':
            value = {'bool': False, 'int': 1, 'float': 0.1, 'datetime': TIME,
                     'date': '2026-12-02', 'sha256': 'a' * 64,
                     'JSON array': [], 'JSON object': {}}.get(kind, 'synthetic_fixture')
            if enums(spec):
                value = enums(spec)[0]
        result[name] = value
    result.update(changes)
    return result


def dataset():
    """Synthetic records representing a valid schema, not collected authentic data."""
    d = {t: [] for t in DATA_TABLES}
    d['source_manifest'] = [row('source_manifest', source_id='S1',
        licence='synthetic_fixture_only', permission_status='approved_for_defined_use',
        permission_evidence_ref='synthetic/evidence', permission_checked_on='2026-12-02',
        permission_reviewer='reviewer_fixture', conditions_satisfied=True,
        external_api_permission='unknown')]
    d['groups'] = [row('groups', group_id='G1', root_source_id='S1', split='train',
                       split_version='fixture_split', frozen_at=TIME)]
    d['topic_registry'] = [row('topic_registry', course_code='DSA', topic_code='T1')]
    d['questions'] = [row('questions', question_id='Q1', group_id='G1', source_id='S1',
        source_type='authentic_en', original_language='en', course_code='DSA', topic_code='T1',
        question_text='Synthetic fixture: recall a term.', context_text=None,
        original_text_ref='synthetic/item', context_status='complete',
        final_bloom='Remember', review_status='accepted', annotation_evidence='recall a term',
        annotation_rationale='Synthetic self-contained fixture, no extra context needed.',
        guideline_version='fixture_rubric', final_reviewer='reviewer_fixture', reviewed_at=TIME,
        final_annotation_id='L1', provenance_source_ids=['S1'])]
    d['answers'] = [row('answers', answer_id='A1', question_id='Q1',
        answer_source_type='author_written', answer_text='Synthetic fixture response.',
        demonstrated_bloom='Remember', evidence_status='present', alignment_status='demonstrates',
        answer_evidence='fixture response', alignment_rationale='Synthetic test rationale.',
        feedback_suggestion='Retain the explicit recall.', review_status='accepted',
        guideline_version='fixture_rubric', final_reviewer='reviewer_fixture', reviewed_at=TIME,
        final_annotation_id='L2', provenance_source_ids=['S1'])]
    for kind, eid, lid in [('question', 'Q1', 'L1'), ('answer', 'A1', 'L2')]:
        d['annotation_log'].append(row('annotation_log', annotation_id=lid,
            entity_type=kind, entity_id=eid, sequence_no=1, stage='human_final',
            annotator_id='reviewer_fixture', annotator_role='student', annotation_at=TIME,
            rubric_version='fixture_rubric', suggested_bloom='Remember',
            suggested_alignment='demonstrates' if kind == 'answer' else None,
            evidence_status='present' if kind == 'answer' else None,
            evidence='Synthetic evidence.', rationale='Synthetic human decision.', decision='confirmed'))
    return d


def csv_bytes(table, rows):
    import json
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=columns(table), lineterminator='\n')
    writer.writeheader()
    for r in rows:
        writer.writerow({k: '' if v is None else 'true' if v is True else 'false' if v is False
                         else json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in r.items()})
    return stream.getvalue().encode('utf-8')


def manifest_fixture(directory, d):
    m = dict.fromkeys(['manifest_version', 'dataset_version', 'schema_version', 'guideline_version',
        'topic_registry_version', 'status', 'created_at', 'created_by', 'files', 'split',
        'authorized_cohorts', 'counts', 'validation', 'lineage', 'notes'])
    m.update(manifest_version='0.1.1', schema_version='0.1.1', dataset_version='fixture',
        guideline_version='fixture_rubric', topic_registry_version='synthetic_fixture',
        status='draft', created_at=TIME, created_by='fixture', authorized_cohorts=[], files={},
        split=dict.fromkeys(('version', 'seed', 'algorithm', 'config_ref', 'config_sha256',
                             'frozen_at', 'group_roster_ref', 'group_roster_sha256')),
        counts={k: {} for k in ('table_rows', 'questions_by_split', 'answers_by_split',
            'questions_by_label', 'questions_by_review_status', 'answers_by_review_status',
            'questions_by_source_type', 'groups_by_split')},
        validation=dict(status='not_run', checked_at=None, validator_version=None,
                        report_ref=None, report_sha256=None),
        lineage=dict(previous_dataset_version=None, previous_manifest_sha256=None,
                     change_reason='Synthetic initial snapshot.'))
    for t in DATA_TABLES:
        raw = csv_bytes(t, d[t]); name = t + '.csv'
        (Path(directory) / name).write_bytes(raw)
        m['files'][name] = dict(path=name, sha256=hashlib.sha256(raw).hexdigest(),
            row_count=len(d[t]), columns=list(columns(t)), encoding='UTF-8', newline='LF')
    return m


class ValidationTests(unittest.TestCase):
    def test_valid_core(self):
        self.assertEqual([], validate_dataset(dataset()).errors)

    def test_invalid_labels(self):
        for label in ('remember', 'Analyze', 'Unknown'):
            with self.subTest(label=label):
                d = dataset(); d['questions'][0]['final_bloom'] = label
                self.assertFalse(validate_dataset(d).valid)

    def test_required_fields(self):
        d = dataset(); d['questions'][0]['question_text'] = None
        self.assertFalse(validate_dataset(d).valid)
        del d['questions'][0]['question_text']
        self.assertFalse(validate_dataset(d).valid)

    def test_duplicate_pk(self):
        d = dataset(); d['questions'].append(copy.deepcopy(d['questions'][0]))
        self.assertFalse(validate_dataset(d).valid)

    def test_orphan_fk(self):
        d = dataset(); d['answers'][0]['question_id'] = 'missing'
        self.assertFalse(validate_dataset(d).valid)

    def test_pointer_wrong_entity_ai_or_unconfirmed(self):
        for field, value in [('final_annotation_id', 'L2')]:
            d = dataset(); d['questions'][0][field] = value
            self.assertFalse(validate_dataset(d).valid)
        for field, value in [('decision', 'proposed'), ('stage', 'ai_candidate'), ('annotator_role', 'ai')]:
            d = dataset(); d['annotation_log'][0][field] = value
            self.assertFalse(validate_dataset(d).valid)

    def test_latest_pointer(self):
        d = dataset(); newer = copy.deepcopy(d['annotation_log'][0])
        newer.update(annotation_id='L3', stage='revision', sequence_no=2, prior_annotation_id='L1')
        d['annotation_log'].append(newer)
        self.assertFalse(validate_dataset(d).valid)

    def test_cross_partition_parent(self):
        d = dataset(); parent = copy.deepcopy(d['questions'][0])
        parent.update(question_id='Q2', group_id='G2', review_status='pending', final_annotation_id=None)
        d['questions'].append(parent)
        g = copy.deepcopy(d['groups'][0]); g.update(group_id='G2', split='test')
        d['groups'].append(g); d['questions'][0]['parent_question_id'] = 'Q2'
        self.assertFalse(validate_dataset(d).valid)

    def test_synthetic_test_rejected(self):
        d = dataset(); d['groups'][0]['split'] = 'test'; d['questions'][0]['source_type'] = 'adapted'
        self.assertFalse(validate_dataset(d).valid)

    def test_no_evidence_empty_answer(self):
        d = dataset(); a = d['answers'][0]
        a.update(answer_text=None, evidence_status='no_evidence', demonstrated_bloom=None,
                 alignment_status='does_not_demonstrate', missing_reasoning='No reasoning supplied.')
        d['annotation_log'][1].update(evidence_status='no_evidence', suggested_bloom=None,
                                     suggested_alignment='does_not_demonstrate')
        self.assertEqual([], validate_dataset(d).errors)
        a['evidence_status'] = 'present'
        self.assertFalse(validate_dataset(d).valid)

    def test_initial_self_contained_rationale(self):
        d = dataset(); q = d['questions'][0]
        q.update(review_status='pending', final_bloom=None, final_annotation_id=None,
                 annotation_rationale=None)
        d['answers'] = []; d['annotation_log'] = [d['annotation_log'][0]]
        d['annotation_log'][0].update(stage='human_initial', decision='proposed', rationale=None)
        self.assertFalse(validate_dataset(d).valid)
        d['annotation_log'][0]['rationale'] = 'Synthetic self-contained rationale.'
        self.assertTrue(validate_dataset(d).valid)

    def test_csv_roundtrip_and_bad_headers(self):
        d = dataset()
        with temporary_directory() as folder:
            p = Path(folder) / 'questions.csv'
            p.write_bytes(csv_bytes('questions', d['questions']))
            self.assertEqual(d['questions'], read_csv(p, 'questions'))
            p.write_text('question_id,question_id\nQ1,Q1\n', encoding='utf-8')
            with self.assertRaises(ValidationError):
                read_csv(p, 'questions')

    def test_manifest_hash_and_escape(self):
        with temporary_directory() as folder:
            m = manifest_fixture(folder, dataset())
            self.assertTrue(validate_manifest(m, folder).valid)
            m['files']['questions.csv']['sha256'] = '0' * 64
            self.assertFalse(validate_manifest(m, folder).valid)
            m['files']['questions.csv']['path'] = '../outside.csv'
            self.assertFalse(validate_manifest(m, folder).valid)

    def test_types_and_json(self):
        d = dataset(); d['groups'][0]['calibration_flag'] = 'false'
        self.assertFalse(validate_dataset(d).valid)
        for value in ('NaN', '{"a":1,"a":2}'):
            with self.assertRaises(ValueError):
                strict_json(value)

    def test_parent_cycles_and_duplicate_groups(self):
        d = dataset(); d['questions'][0]['parent_question_id'] = 'Q1'
        self.assertFalse(validate_dataset(d).valid)
        d = dataset(); other = copy.deepcopy(d['questions'][0])
        other.update(question_id='Q2', group_id='G2')
        d['questions'].append(other)
        g = copy.deepcopy(d['groups'][0]); g['group_id'] = 'G2'; d['groups'].append(g)
        self.assertIn('questions.duplicate_cross_group', validate_dataset(d).errors)

    def test_manifest_structure_and_malformed_hash(self):
        with temporary_directory() as folder:
            m = manifest_fixture(folder, dataset())
            m['split'] = {}
            self.assertFalse(validate_manifest(m, folder).valid)
            m = manifest_fixture(folder, dataset())
            m['files']['questions.csv']['sha256'] = None
            self.assertFalse(validate_manifest(m, folder).valid)

    def test_csv_rejects_bom_crlf_and_bad_json(self):
        with temporary_directory() as folder:
            p = Path(folder) / 'questions.csv'
            raw = csv_bytes('questions', dataset()['questions'])
            for payload in (b'\xef\xbb\xbf' + raw, raw.replace(b'\n', b'\r\n')):
                p.write_bytes(payload)
                with self.assertRaises(ValidationError):
                    read_csv(p, 'questions')

    def test_runtime_conditional_and_scores(self):
        r = row('predictions', status='success', predicted_bloom=None,
                cost_basis='not_applicable', confidence_kind='none', score_type='none')
        self.assertFalse(validate_table('predictions', [r]).valid)
        r['predicted_bloom'] = 'Remember'
        self.assertTrue(validate_table('predictions', [r]).valid)
        r['confidence'] = 0.9
        self.assertFalse(validate_table('predictions', [r]).valid)

    def test_contract_matches_frozen_document(self):
        p = Path(__file__).resolve().parents[1] / 'docs/data_interface_v0.1.1.md'
        self.assertEqual(SPEC_SHA256, hashlib.sha256(p.read_bytes()).hexdigest())
        self.assertEqual(10, len(FIELDS))
        for table, fields in FIELDS.items():
            self.assertEqual(len(fields), len(set(columns(table))))
            for f in fields:
                if f[1] == 'enum':
                    self.assertTrue(enums(f))
