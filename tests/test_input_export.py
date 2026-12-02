"""Input leakage and permission tests with synthetic fixtures only."""
import unittest
from test_validation import dataset

from bloom.data import export_input
from bloom.validation import ValidationError


class InputExportTests(unittest.TestCase):
    def test_exact_whitelists(self):
        d = dataset()
        for task, entity, keys in [
            ('question_classification', 'Q1', {'question_text', 'context_text'}),
            ('independent_answer_classification', 'A1', {'answer_text'}),
            ('question_conditioned_answer_analysis', 'A1', {'question_text', 'context_text', 'answer_text'})]:
            with self.subTest(task=task):
                output = export_input(d, entity, task)
                self.assertEqual(keys, set(output))
                self.assertNotIn('Remember', output.values())
                self.assertNotIn('annotation_rationale', output)

    def test_permissions_fail_closed(self):
        for value in ('unknown', 'denied', 'not_applicable', 'conditional'):
            d = dataset(); d['source_manifest'][0]['local_research_permission'] = value
            with self.subTest(permission=value), self.assertRaises(ValidationError):
                export_input(d, 'Q1', 'question_classification')

    def test_candidate_source_rejected(self):
        d = dataset(); d['source_manifest'][0]['permission_status'] = 'candidate'
        with self.assertRaises(ValidationError):
            export_input(d, 'Q1', 'question_classification')

    def test_external_requires_exact_scope(self):
        d = dataset(); s = d['source_manifest'][0]
        s['external_api_permission'] = 'allowed'
        s['external_api_scope_json'] = dict(provider='synthetic', service='test', region='test',
            purpose='classification', retention_conditions='synthetic evidence', evidence_ref='fixture')
        scope = dict(provider='synthetic', service='test', region='test', purpose='classification')
        self.assertEqual({'question_text', 'context_text'}, set(export_input(
            d, 'Q1', 'question_classification', operation='external_api', service=scope)))
        scope['region'] = 'wrong'
        with self.assertRaises(ValidationError):
            export_input(d, 'Q1', 'question_classification', operation='external_api', service=scope)

    def test_unfrozen_group_blocked(self):
        d = dataset(); d['groups'][0]['frozen_at'] = None
        with self.assertRaises(ValidationError):
            export_input(d, 'Q1', 'question_classification')

    def test_unknown_task_rejected(self):
        with self.assertRaises(ValidationError):
            export_input(dataset(), 'Q1', 'all_fields')

    def test_ancestor_permissions_and_unknown_field(self):
        d = dataset(); s = dict(d['source_manifest'][0]); s.update(source_id='S2', permission_status='blocked')
        d['source_manifest'].append(s)
        d['questions'][0]['provenance_source_ids'].append('S2')
        d['answers'][0]['provenance_source_ids'].append('S2')
        with self.assertRaises(ValidationError):
            export_input(d, 'A1', 'independent_answer_classification')
        d = dataset(); d['questions'][0]['reference_answer'] = 'DO NOT EXPORT'
        with self.assertRaises(ValidationError):
            export_input(d, 'Q1', 'question_classification')
