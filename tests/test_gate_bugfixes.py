"""Regression tests for report cycles, training purpose and historical components.

All files are synthetic fixtures in per-test temporary directories.
"""
import copy
import unittest
from unittest.mock import patch
from pathlib import Path

from test_validation import csv_bytes, temporary_directory
from test_release_gates import (build_package, planned_run, prediction, put,
                               CHECKED, FROZEN, START, FINISH)
from bloom.contracts import DATA_TABLES, columns
from bloom.data import export_experiment_inputs, strict_json
from bloom.release import (actual_counts, binding_artifacts, canonical, canonical_roster,
                           digest, input_text, inspect_package, validation_record)
from bloom.validation import ValidationError
from bloom.experiments import validate_experiments
from test_validation import row


def rebind(root, m):
    """Independent fixture binding, deliberately not using production helper."""
    report_ref = m['validation']['report_ref']
    report = strict_json((Path(root) / report_ref).read_text(encoding='utf-8'))
    refs = {e['path'] for e in m['files'].values()}
    refs.update((m['split']['config_ref'], m['split']['group_roster_ref']))
    for cohort in m['authorized_cohorts']:
        refs.add(cohort['roster_ref'])
        refs.update(cohort['permission_evidence_refs'])
    excluded = {(Path(root) / report_ref).resolve(), (Path(root) / 'dataset_manifest.json').resolve()}
    report['artifact_hashes'] = {ref: digest((Path(root) / ref).read_bytes())
                               for ref in refs if (Path(root) / ref).resolve() not in excluded}
    report['file_hashes'] = {name: e['sha256'] for name, e in m['files'].items()}
    report['checked_at'] = CHECKED
    m['validation']['report_sha256'] = put(root, report_ref, report)
    put(root, 'dataset_manifest.json', m)
    return report


def write_tables(root, m, d):
    for table in DATA_TABLES:
        entry = m['files'][table + '.csv']
        raw = csv_bytes(table, d[table])
        (Path(root) / entry['path']).write_bytes(raw)
        entry.update(sha256=digest(raw), row_count=len(d[table]))
    m['counts'] = actual_counts(d)
    m['split']['group_roster_sha256'] = put(root, m['split']['group_roster_ref'],
        sorted(({k: g[k] for k in ('group_id', 'split', 'split_version')} for g in d['groups']),
               key=lambda g: g['group_id']))


def add_cohort(root, m, d, cid, kind, purpose, eid, split):
    qid = eid if kind == 'question' else next(a['question_id'] for a in d['answers'] if a['answer_id'] == eid)
    roster = [dict(entity_id=eid, question_id=qid,
        input_sha256=digest(canonical(input_text(d, eid, kind, purpose))))]
    raw = canonical_roster(roster)
    ref = cid + '.jsonl'
    (Path(root) / ref).write_bytes(raw)
    c = copy.deepcopy(m['authorized_cohorts'][0])
    c.update(cohort_id=cid, entity_type=kind, purpose=purpose, split=split,
             roster_ref=ref, roster_file_sha256=digest(raw), cohort_sha256=digest(raw), entity_count=1,
             input_policy_version='fixture_' + kind + '_' + purpose)
    m['authorized_cohorts'].append(c)
    return c


def run_for(root, m, cid, task, run_id, method='verb_rule'):
    r = planned_run(root, m, task=task, method=method, run_id=run_id)
    c = next(c for c in m['authorized_cohorts'] if c['cohort_id'] == cid)
    r.update(cohort_id=cid, cohort_ref=c['roster_ref'], cohort_sha256=c['cohort_sha256'],
             input_policy_version=c['input_policy_version'], evaluation_split=c['split'], n_expected=c['entity_count'])
    return r


class ReportCycleTests(unittest.TestCase):
    def test_report_changed_during_inspection_is_rejected(self):
        with temporary_directory() as root:
            build_package(root)
            def change_after_binding(*args, **kwargs):
                result = binding_artifacts(*args, **kwargs)
                with (Path(root) / 'validation_report.json').open('ab') as f:
                    f.write(b' ')
                return result
            with patch('bloom.release.binding_artifacts', side_effect=change_after_binding):
                result = inspect_package(root)
            self.assertFalse(result.frozen)
            self.assertIn('artifact.changed_during_validation', result.errors['manifest'])

    def test_report_exclusion_identical_but_hash_retained(self):
        with temporary_directory() as root:
            build_package(root)
            package = inspect_package(root)
            self.assertTrue(package.frozen, package.errors)
            record = validation_record(root)
            expected = binding_artifacts(package.artifact_hashes, root, 'dataset_manifest.json', 'validation_report.json')
            self.assertEqual(expected, record['artifact_hashes'])
            actual = strict_json((Path(root) / 'validation_report.json').read_text(encoding='utf-8'))
            self.assertEqual(expected, actual['artifact_hashes'])
            self.assertIn('validation_report.json', package.artifact_hashes)
            for ref, checksum in expected.items():
                self.assertEqual(digest((Path(root) / ref).read_bytes()), checksum)

    def test_report_referenced_earlier_by_alias_is_not_self_bound(self):
        with temporary_directory() as root:
            m, d = build_package(root)
            alias = './validation_report.json'
            d['source_manifest'][0]['permission_evidence_ref'] = alias
            m['authorized_cohorts'][0]['permission_evidence_refs'] = [alias]
            write_tables(root, m, d)
            rebind(root, m)
            package = inspect_package(root)
            self.assertTrue(package.frozen, package.errors)
            self.assertIn(alias, package.artifact_hashes)
            self.assertNotIn(alias, validation_record(root)['artifact_hashes'])

    def test_report_tampering_rejected(self):
        with temporary_directory() as root:
            build_package(root)
            with (Path(root) / 'validation_report.json').open('ab') as f:
                f.write(b' ')
            self.assertFalse(inspect_package(root).frozen)

    def test_wrong_artifact_map_rejected_even_when_report_hash_updated(self):
        with temporary_directory() as root:
            m, _ = build_package(root)
            r = strict_json((Path(root) / 'validation_report.json').read_text(encoding='utf-8'))
            r['artifact_hashes']['permission.txt'] = '0' * 64
            m['validation']['report_sha256'] = put(root, 'validation_report.json', r)
            put(root, 'dataset_manifest.json', m)
            self.assertFalse(inspect_package(root).frozen)


class TrainingMappingTests(unittest.TestCase):
    def test_training_tasks_positive_and_negative(self):
        for kind, task in [('question', 'question_classification'), ('answer', 'independent_answer_classification')]:
            with self.subTest(kind=kind), temporary_directory() as root:
                m, _ = build_package(root, split='train', entity_type=kind)
                values = export_experiment_inputs(root, 'C1', usage='training', task=task)
                self.assertEqual({'answer_text'} if kind == 'answer' else {'question_text', 'context_text'}, set(values[0]))
                wrong = 'independent_answer_classification' if kind == 'question' else 'question_classification'
                for forbidden in (wrong, 'answer_analysis', 'training', 'undefined_task'):
                    with self.subTest(task=forbidden), self.assertRaises(ValidationError):
                        export_experiment_inputs(root, 'C1', usage='training', task=forbidden)

    def test_classifier_run_training_dependency_keeps_evaluation_split(self):
        with temporary_directory() as root:
            m, d = build_package(root)
            g = copy.deepcopy(d['groups'][0]); g.update(group_id='G2', split='train')
            d['groups'].append(g)
            q = copy.deepcopy(d['questions'][0]); q.update(question_id='Q2', group_id='G2',
                question_text='Synthetic training fixture: recall a term.', final_annotation_id='L3')
            d['questions'].append(q)
            a = copy.deepcopy(d['answers'][0]); a.update(answer_id='A2', question_id='Q2', final_annotation_id='L4')
            d['answers'].append(a)
            for source, eid, lid in [(d['annotation_log'][0], 'Q2', 'L3'), (d['annotation_log'][1], 'A2', 'L4')]:
                log = copy.deepcopy(source); log.update(entity_id=eid, annotation_id=lid)
                d['annotation_log'].append(log)
            write_tables(root, m, d)
            add_cohort(root, m, d, 'QT', 'question', 'training', 'Q2', 'train')
            add_cohort(root, m, d, 'AT', 'answer', 'training', 'A2', 'train')
            add_cohort(root, m, d, 'AE', 'answer', 'independent_answer_classification', 'A1', 'dev')
            rebind(root, m)
            for task, train_cid, eval_cid, wrong_cid in [
                ('question_classification', 'QT', 'C1', 'AT'),
                ('independent_answer_classification', 'AT', 'AE', 'QT')]:
                with self.subTest(task=task):
                    r = run_for(root, m, eval_cid, task, 'R1')
                    r['config_sha256'] = put(root, r['config_ref'], {'training_cohort_id': train_cid})
                    self.assertEqual('dev', r['evaluation_split'])
                    self.assertEqual(1, len(export_experiment_inputs(root, train_cid, usage='training', task=task, run=r)))
                    r['config_sha256'] = put(root, r['config_ref'], {'training_cohort_id': wrong_cid})
                    with self.assertRaises(ValidationError):
                        export_experiment_inputs(root, train_cid, usage='training', task=task, run=r)


def baseline_history(root):
    m, d = build_package(root, split='test')
    add_cohort(root, m, d, 'AC', 'answer', 'independent_answer_classification', 'A1', 'test')
    add_cohort(root, m, d, 'PA', 'answer', 'answer_analysis', 'A1', 'test')
    rebind(root, m)
    qrun = run_for(root, m, 'C1', 'question_classification', 'RQ')
    arun = run_for(root, m, 'AC', 'independent_answer_classification', 'RA')
    parent = run_for(root, m, 'PA', 'answer_analysis', 'RP', 'independent_label_match')
    for r in (qrun, arun):
        r.update(status='completed', started_at=START, finished_at=FINISH, n_success=1)
    parent['component_versions_json'] = {}
    for key, r in [('question_classifier', qrun), ('answer_classifier', arun)]:
        metadata = {k: r[k] for k in ('run_id', 'method', 'model_version', 'config_sha256', 'input_policy_version')}
        metadata['training_task'] = 'not_applicable'
        parent['component_versions_json'][key] = metadata
    qp = prediction(qrun)
    qp['input_sha256'] = strict_json((Path(root) / qrun['cohort_ref']).read_text(encoding='utf-8'))['input_sha256']
    ap = row('answer_predictions', run_id='RA', answer_id='A1', question_id='Q1', group_id='G1',
        status='success', predicted_at=START, gold_alignment='demonstrates',
        gold_demonstrated_bloom='Remember', gold_evidence_status='present',
        predicted_demonstrated_bloom='Remember', predicted_evidence_status='present',
        alignment_supported=False, alignment_decision_status='not_supported',
        confidence_kind='none', score_type='none', cost_basis='not_applicable')
    ap['input_sha256'] = strict_json((Path(root) / arun['cohort_ref']).read_text(encoding='utf-8'))['input_sha256']
    return m, d, parent, [qrun, arun], [qp], [ap]


class HistoricalComponentTests(unittest.TestCase):
    def test_formal_baseline_export_with_complete_history(self):
        with temporary_directory() as root:
            _, _, parent, runs, qp, ap = baseline_history(root)
            values = export_experiment_inputs(root, 'PA', usage='heldout_evaluation', run=parent,
                related_runs=runs, related_predictions=qp, related_answer_predictions=ap)
            self.assertEqual({'question_text', 'context_text', 'answer_text'}, set(values[0]))

    def test_missing_historical_predictions_rejected(self):
        with temporary_directory() as root:
            _, _, parent, runs, qp, ap = baseline_history(root)
            for qrows, arows in [([], []), (qp, []), ([], ap)]:
                with self.subTest(q=len(qrows), a=len(arows)), self.assertRaises(ValidationError):
                    export_experiment_inputs(root, 'PA', usage='heldout_evaluation', run=parent,
                        related_runs=runs, related_predictions=qrows, related_answer_predictions=arows)

    def test_component_state_config_version_cohort_and_prediction(self):
        with temporary_directory() as root:
            _, _, parent, runs, qp, ap = baseline_history(root)
            for mutate in ('state', 'config', 'version', 'cohort', 'prediction'):
                rs, qs, aps = copy.deepcopy(runs), copy.deepcopy(qp), copy.deepcopy(ap)
                if mutate == 'state':
                    rs[0].update(status='planned', started_at=None, finished_at=None, n_success=0)
                    qs = []
                elif mutate == 'config':
                    rs[0]['config_sha256'] = '0' * 64
                elif mutate == 'version':
                    rs[0]['dataset_version'] = 'wrong'
                elif mutate == 'cohort':
                    rs[1]['cohort_id'] = 'PA'
                else:
                    aps[0]['input_sha256'] = '0' * 64
                with self.subTest(mutation=mutate), self.assertRaises(ValidationError):
                    export_experiment_inputs(root, 'PA', usage='heldout_evaluation', run=parent,
                        related_runs=rs, related_predictions=qs, related_answer_predictions=aps)

    def test_validator_rejects_completed_component_without_rows(self):
        with temporary_directory() as root:
            _, d, parent, runs, _, _ = baseline_history(root)
            result = validate_experiments(d, [parent, *runs], [], [])
            self.assertFalse(result.valid)
            self.assertIn('experiment.component_run_binding', result.errors)
