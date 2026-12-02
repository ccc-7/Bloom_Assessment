"""Synthetic release artifacts only; no legacy/production data access."""
import copy
import unittest
from pathlib import Path

from test_validation import dataset, row, manifest_fixture, temporary_directory, TIME, csv_bytes
from bloom.contracts import DATA_TABLES
from bloom.data import export_experiment_inputs, strict_json
from bloom.release import (actual_counts, canonical, canonical_roster, digest,
                           input_text, inspect_package, validation_record)
from bloom.experiments import validate_experiments, validate_generation
from bloom.validation import ValidationError


FROZEN = '2026-12-02T01:00:00Z'
CHECKED = '2026-12-02T00:30:00Z'
LOCKED = '2026-12-02T02:00:00Z'
START = '2026-12-02T03:00:00Z'
FINISH = '2026-12-02T04:00:00Z'


def put(root, path, value):
    raw = canonical(value) + b'\n'
    (Path(root) / path).write_bytes(raw)
    return digest(raw)


def build_package(root, split='dev', purpose=None, entity_type='question'):
    d = dataset()
    d['groups'][0].update(split=split, frozen_at=FROZEN)
    d['source_manifest'][0]['permission_evidence_ref'] = 'permission.txt'
    (Path(root) / 'permission.txt').write_text('Synthetic permission evidence, not an actual licence.', encoding='utf-8')
    m = manifest_fixture(root, d)
    m.update(status='frozen', counts=actual_counts(d))
    split_config = dict(algorithm='synthetic_group_split', seed=42)
    config_hash = put(root, 'split_config.json', split_config)
    group_rows = [{k: d['groups'][0][k] for k in ('group_id', 'split', 'split_version')}]
    roster_hash = put(root, 'group_roster.json', group_rows)
    m['split'].update(version='fixture_split', seed=42, algorithm=split_config['algorithm'],
        config_ref='split_config.json', config_sha256=config_hash, frozen_at=FROZEN,
        group_roster_ref='group_roster.json', group_roster_sha256=roster_hash)
    purpose = purpose or ('training' if split == 'train' else 'question_classification')
    eid = 'Q1' if entity_type == 'question' else 'A1'
    inputs = input_text(d, eid, entity_type, purpose)
    roster = [dict(entity_id=eid, question_id='Q1', input_sha256=digest(canonical(inputs)))]
    raw = canonical_roster(roster)
    (Path(root) / 'cohort.jsonl').write_bytes(raw)
    c = dict(cohort_id='C1', entity_type=entity_type, split=split, purpose=purpose,
        input_policy_version='synthetic_policy_v1', roster_ref='cohort.jsonl',
        roster_file_sha256=digest(raw), cohort_sha256=digest(raw), entity_count=1,
        allowed_operations=['local_research'], external_services=[],
        permission_evidence_refs=['permission.txt'], permission_checked_at=CHECKED,
        permission_reviewer_id='fixture', frozen_at=FROZEN)
    m['authorized_cohorts'] = [c]
    report = dict(dataset_version='fixture', schema_version='0.1.1',
        validator_version='synthetic_validator', checked_at=CHECKED, status='passed',
        file_hashes={name: entry['sha256'] for name, entry in m['files'].items()}, errors=[],
        artifact_hashes={name: digest((Path(root) / name).read_bytes()) for name in
            [*(t + '.csv' for t in DATA_TABLES), 'split_config.json', 'group_roster.json',
             'cohort.jsonl', 'permission.txt']})
    rh = put(root, 'validation_report.json', report)
    m['validation'].update(status='passed', checked_at=CHECKED,
        validator_version='synthetic_validator', report_ref='validation_report.json', report_sha256=rh)
    put(root, 'dataset_manifest.json', m)
    return m, d


def planned_run(root, m, task='question_classification', method='verb_rule', run_id='R1'):
    ch = put(root, 'run_config.json', {'synthetic': True})
    (Path(root) / 'environment.txt').write_text('Synthetic environment fixture.', encoding='utf-8')
    c = m['authorized_cohorts'][0]
    return row('experiment_runs', run_id=run_id, comparison_id='CMP1', task=task, method=method,
        model_provider='local', code_commit='b' * 40, code_snapshot_sha256='d' * 64,
        config_ref='run_config.json', config_sha256=ch, environment_ref='environment.txt',
        dataset_version=m['dataset_version'], schema_version='0.1.1',
        guideline_version=m['guideline_version'], split_version=m['split']['version'],
        dataset_manifest_ref='dataset_manifest.json',
        dataset_manifest_sha256=digest((Path(root) / 'dataset_manifest.json').read_bytes()),
        evaluation_split=c['split'], split_frozen_at=FROZEN, configuration_locked_at=LOCKED,
        input_policy_version=c['input_policy_version'], cohort_id=c['cohort_id'],
        cohort_ref=c['roster_ref'], cohort_sha256=c['cohort_sha256'],
        status='planned', n_expected=1, n_success=0, n_failed=0, n_abstained=0,
        cost_basis='not_applicable')


def prediction(run, **changes):
    return row('predictions', run_id=run['run_id'], question_id='Q1', group_id='G1',
        predicted_bloom='Remember', gold_bloom='Remember', status='success',
        predicted_at=START, confidence_kind='none', score_type='none',
        cost_basis='not_applicable', **changes)


class ReleaseTests(unittest.TestCase):
    def test_validation_record_binds_actual_files(self):
        with temporary_directory() as root:
            build_package(root)
            report = validation_record(root)
            self.assertEqual('passed', report['status'])
            self.assertEqual([], report['errors'])
            self.assertNotIn('dataset_manifest.json', report['artifact_hashes'])
            self.assertNotIn('validation_report.json', report['artifact_hashes'])
            self.assertEqual(digest((Path(root) / 'questions.csv').read_bytes()),
                             report['file_hashes']['questions.csv'])
            with (Path(root) / 'questions.csv').open('ab') as f:
                f.write(b'\n')
            self.assertEqual('failed', validation_record(root)['status'])

    def test_valid_draft_has_distinct_gate_status(self):
        with temporary_directory() as root:
            m, d = build_package(root)
            m['status'] = 'draft'
            m['split']['frozen_at'] = None
            m['authorized_cohorts'][0]['frozen_at'] = None
            m['validation'] = dict(status='not_run', checked_at=None, validator_version=None,
                                   report_ref=None, report_sha256=None)
            d['groups'][0]['frozen_at'] = None
            raw = csv_bytes('groups', d['groups'])
            (Path(root) / 'groups.csv').write_bytes(raw)
            m['files']['groups.csv']['sha256'] = digest(raw)
            put(root, 'dataset_manifest.json', m)
            report = inspect_package(root)
            self.assertTrue(report.csv_valid, report.errors)
            self.assertTrue(report.core_valid, report.errors)
            self.assertTrue(report.manifest_valid, report.errors)
            self.assertFalse(report.frozen)

    def test_in_memory_helper_cannot_claim_formal_usage(self):
        from bloom.data import export_input
        with self.assertRaises(ValidationError):
            export_input(dataset(), 'Q1', 'question_classification', usage='training')

    def test_frozen_positive(self):
        with temporary_directory() as root:
            build_package(root)
            r = inspect_package(root)
            self.assertTrue(r.csv_valid)
            self.assertTrue(r.core_valid)
            self.assertTrue(r.manifest_valid, r.errors)
            self.assertTrue(r.frozen, r.errors)
            values = export_experiment_inputs(root, 'C1', usage='development')
            self.assertEqual({'question_text', 'context_text'}, set(values[0]))

    def test_manifest_counts_mismatch(self):
        with temporary_directory() as root:
            m, _ = build_package(root)
            m['counts']['questions_by_label']['Remember'] = 7
            put(root, 'dataset_manifest.json', m)
            r = inspect_package(root)
            self.assertTrue(r.core_valid)
            self.assertFalse(r.manifest_valid)

    def test_cohort_mismatch(self):
        with temporary_directory() as root:
            m, _ = build_package(root)
            m['authorized_cohorts'][0]['split'] = 'test'
            put(root, 'dataset_manifest.json', m)
            self.assertFalse(inspect_package(root).frozen)

    def test_group_roster_hash_error(self):
        with temporary_directory() as root:
            m, _ = build_package(root)
            m['split']['group_roster_sha256'] = '0' * 64
            put(root, 'dataset_manifest.json', m)
            self.assertFalse(inspect_package(root).frozen)

    def test_group_roster_content_error_even_with_new_hash(self):
        with temporary_directory() as root:
            m, _ = build_package(root)
            m['split']['group_roster_sha256'] = put(root, 'group_roster.json', [])
            put(root, 'dataset_manifest.json', m)
            self.assertFalse(inspect_package(root).frozen)

    def test_unfrozen_export(self):
        with temporary_directory() as root:
            m, _ = build_package(root)
            m['status'] = 'draft'
            put(root, 'dataset_manifest.json', m)
            with self.assertRaises(ValidationError):
                export_experiment_inputs(root, 'C1', usage='development')

    def test_permission_evidence_missing(self):
        with temporary_directory() as root:
            build_package(root)
            (Path(root) / 'permission.txt').unlink()
            self.assertFalse(inspect_package(root).frozen)

    def test_permission_coverage(self):
        with temporary_directory() as root:
            m, _ = build_package(root)
            (Path(root) / 'other.txt').write_text('Synthetic other evidence.', encoding='utf-8')
            m['authorized_cohorts'][0]['permission_evidence_refs'] = ['other.txt']
            put(root, 'dataset_manifest.json', m)
            self.assertFalse(inspect_package(root).frozen)

    def test_csv_tampering_blocks_export(self):
        with temporary_directory() as root:
            build_package(root)
            with (Path(root) / 'questions.csv').open('ab') as f:
                f.write(b'\n')
            with self.assertRaises(ValidationError):
                export_experiment_inputs(root, 'C1', usage='development')

    def test_report_wrong_dataset_even_with_valid_hash(self):
        with temporary_directory() as root:
            m, _ = build_package(root)
            report = strict_json((Path(root) / 'validation_report.json').read_text(encoding='utf-8'))
            report['dataset_version'] = 'wrong'
            m['validation']['report_sha256'] = put(root, 'validation_report.json', report)
            put(root, 'dataset_manifest.json', m)
            self.assertFalse(inspect_package(root).frozen)

    def test_test_cannot_train_or_tune(self):
        with temporary_directory() as root:
            build_package(root, split='test')
            for usage in ('training', 'development'):
                with self.subTest(usage=usage), self.assertRaises(ValidationError):
                    export_experiment_inputs(root, 'C1', usage=usage)

    def test_train_positive(self):
        with temporary_directory() as root:
            build_package(root, split='train')
            self.assertEqual(1, len(export_experiment_inputs(root, 'C1', usage='training')))

    def test_test_needs_locked_run(self):
        with temporary_directory() as root:
            m, _ = build_package(root, split='test')
            with self.assertRaises(ValidationError):
                export_experiment_inputs(root, 'C1', usage='heldout_evaluation')
            r = planned_run(root, m)
            self.assertEqual(1, len(export_experiment_inputs(root, 'C1', usage='heldout_evaluation', run=r)))
            r['configuration_locked_at'] = None
            with self.assertRaises(ValidationError):
                export_experiment_inputs(root, 'C1', usage='heldout_evaluation', run=r)

    def test_nested_schema_and_duplicate_cohort(self):
        with temporary_directory() as root:
            m, _ = build_package(root)
            m['authorized_cohorts'].append(copy.deepcopy(m['authorized_cohorts'][0]))
            put(root, 'dataset_manifest.json', m)
            self.assertFalse(inspect_package(root).frozen)


class ExperimentTests(unittest.TestCase):
    def test_baseline_components_positive_and_result_tampering(self):
        with temporary_directory() as root:
            m, d = build_package(root)
            qrun = planned_run(root, m, run_id='RQ')
            arun = planned_run(root, m, task='independent_answer_classification', run_id='RA')
            parent = planned_run(root, m, task='answer_analysis', method='independent_label_match', run_id='RP')
            for run in (qrun, arun, parent):
                run.update(status='completed', started_at=START, finished_at=FINISH, n_success=1)
            parent['component_versions_json'] = {}
            for key, component in [('question_classifier', qrun), ('answer_classifier', arun)]:
                metadata = {k: component[k] for k in ('run_id', 'method', 'model_version', 'config_sha256', 'input_policy_version')}
                metadata['training_task'] = 'not_applicable'
                parent['component_versions_json'][key] = metadata
            qp = prediction(qrun)
            ap = row('answer_predictions', run_id='RA', answer_id='A1', question_id='Q1', group_id='G1',
                status='success', predicted_at=START, gold_alignment='demonstrates',
                gold_demonstrated_bloom='Remember', gold_evidence_status='present',
                predicted_demonstrated_bloom='Remember', predicted_evidence_status='present',
                alignment_supported=False, alignment_decision_status='not_supported',
                confidence_kind='none', score_type='none', cost_basis='not_applicable')
            pp = copy.deepcopy(ap)
            pp.update(run_id='RP', label_match='equal', question_predicted_bloom='Remember',
                question_prediction_ref={'run_id': 'RQ', 'question_id': 'Q1'},
                independent_answer_prediction_ref={'run_id': 'RA', 'answer_id': 'A1'})
            runs = [qrun, arun, parent]
            report = validate_experiments(d, runs, [qp], [ap, pp])
            self.assertTrue(report.valid, report.errors)
            pp['label_match'] = 'different'
            self.assertFalse(validate_experiments(d, runs, [qp], [ap, pp]).valid)

    def test_generation_positive_then_orphan(self):
        d = dataset()
        d['answers'][0].update(answer_source_type='ai_generated', generation_id='GEN')
        g = row('generation_runs', generation_id='GEN', purpose='answer_generation',
                model_provider='local', status='success', started_at=START, generated_at=START,
                finished_at=FINISH, cost_basis='not_applicable',
                input_refs_json=[dict(entity_type='question', entity_id='Q1', dataset_version='fixture')],
                output_refs_json=[dict(entity_type='answer', entity_id='A1', dataset_version='fixture')])
        d['generation_runs'] = [g]
        self.assertTrue(validate_generation(d, 'fixture').valid)
        g['output_refs_json'][0]['entity_id'] = 'missing'
        self.assertFalse(validate_generation(d, 'fixture').valid)

    def test_qwen_self_reported_probability_forbidden(self):
        with temporary_directory() as root:
            m, d = build_package(root)
            run = planned_run(root, m, method='qwen_zero_shot')
            run.update(status='completed', n_success=1, started_at=START, finished_at=FINISH)
            p = prediction(run)
            p.update(confidence=1.0, confidence_kind='model_probability', score_type='probability',
                     scores_json={label: float(label == 'Remember') for label in ('Remember', 'Understand', 'Apply', 'Analyse', 'Evaluate', 'Create')})
            self.assertIn('experiment.forbidden_probability', validate_experiments(d, [run], [p], []).errors)

    def test_planned_and_completed_positive(self):
        with temporary_directory() as root:
            m, d = build_package(root)
            r = planned_run(root, m)
            package = inspect_package(root)
            self.assertTrue(validate_experiments(d, [r], [], [], package, root).valid)
            p = prediction(r, input_sha256=package.cohorts['C1'][1][0]['input_sha256'])
            r.update(status='completed', started_at=START, finished_at=FINISH, n_success=1)
            report = validate_experiments(d, [r], [p], [], package, root)
            self.assertTrue(report.valid, report.errors)

    def test_orphan_run_and_component(self):
        with temporary_directory() as root:
            m, d = build_package(root)
            r = planned_run(root, m)
            self.assertFalse(validate_experiments(d, [], [prediction(r)], []).valid)
            r.update(task='answer_analysis', method='independent_label_match', status='completed',
                     n_success=1, started_at=START, finished_at=FINISH)
            p = row('answer_predictions', run_id='R1', answer_id='A1', question_id='Q1', group_id='G1',
                status='success', predicted_at=START, gold_alignment='demonstrates',
                gold_demonstrated_bloom='Remember', gold_evidence_status='present',
                alignment_supported=False, alignment_decision_status='not_supported', label_match='equal',
                confidence_kind='none', score_type='none', cost_basis='not_applicable',
                question_prediction_ref={'run_id': 'missing', 'question_id': 'Q1'},
                independent_answer_prediction_ref={'run_id': 'missing', 'answer_id': 'A1'})
            self.assertIn('experiment.orphan_or_invalid_component_reference',
                          validate_experiments(d, [r], [], [p]).errors)

    def test_run_counts_and_state(self):
        with temporary_directory() as root:
            m, d = build_package(root)
            r = planned_run(root, m)
            r.update(status='completed', started_at=START, finished_at=FINISH)
            self.assertFalse(validate_experiments(d, [r], [prediction(r)], []).valid)
            r.update(status='planned', n_success=1)
            self.assertFalse(validate_experiments(d, [r], [prediction(r)], []).valid)

    def test_bad_time_and_gold(self):
        with temporary_directory() as root:
            m, d = build_package(root)
            r = planned_run(root, m)
            r.update(status='completed', started_at=FINISH, finished_at=START, n_success=1)
            p = prediction(r); p['gold_bloom'] = 'Create'
            report = validate_experiments(d, [r], [p], [])
            self.assertIn('experiment.gold_mismatch', report.errors)
            self.assertIn('experiment.run_time_order', report.errors)

    def test_generation_orphan_reference(self):
        d = dataset()
        d['questions'][0]['generation_id'] = 'missing'
        self.assertFalse(validate_generation(d, 'fixture').valid)
