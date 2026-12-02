"""SVM provenance gates using synthetic packages; no fitting or API calls."""
import copy
import unittest
from pathlib import Path

from test_validation import temporary_directory
from test_release_gates import build_package, put
from test_gate_bugfixes import add_cohort, write_tables, rebind, run_for
from bloom.data import export_experiment_inputs
from bloom.experiments import validate_experiments
from bloom.release import digest, inspect_package
from bloom.validation import ValidationError


def mixed_package(root):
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
    return m, d


CASES = [('question_classification', 'C1', 'QT', 'AT'),
         ('independent_answer_classification', 'AE', 'AT', 'QT')]


class SvmTrainingGateTests(unittest.TestCase):
    def test_svm_requires_training_id(self):
        with temporary_directory() as root:
            m, d = mixed_package(root)
            for task, evaluation, _, _ in CASES:
                with self.subTest(task=task):
                    run = run_for(root, m, evaluation, task, 'R1', 'tfidf_svm')
                    report = validate_experiments(d, [run], [], [], inspect_package(root), root)
                    self.assertIn('experiment.svm_training_cohort_required', report.errors)
                    with self.assertRaises(ValidationError):
                        export_experiment_inputs(root, evaluation, usage='development', run=run)

    def test_svm_rejects_wrong_training_entity(self):
        with temporary_directory() as root:
            m, _ = mixed_package(root)
            for task, evaluation, _, wrong in CASES:
                with self.subTest(task=task):
                    run = run_for(root, m, evaluation, task, 'R1', 'tfidf_svm')
                    run['config_sha256'] = put(root, run['config_ref'], {'training_cohort_id': wrong})
                    with self.assertRaises(ValidationError):
                        export_experiment_inputs(root, evaluation, usage='development', run=run)

    def test_svm_correct_binding_passes_evaluation_and_training(self):
        with temporary_directory() as root:
            m, _ = mixed_package(root)
            for task, evaluation, train, _ in CASES:
                with self.subTest(task=task):
                    run = run_for(root, m, evaluation, task, 'R1', 'tfidf_svm')
                    run['config_sha256'] = put(root, run['config_ref'], {'training_cohort_id': train})
                    self.assertEqual(1, len(export_experiment_inputs(root, evaluation, usage='development', run=run)))
                    values = export_experiment_inputs(root, train, usage='training', run=run, task=task)
                    self.assertEqual({'question_text', 'context_text'} if task == 'question_classification'
                                     else {'answer_text'}, set(values[0]))

    def test_svm_rejects_missing_nonstring_empty_and_eval_cohort(self):
        with temporary_directory() as root:
            m, _ = mixed_package(root)
            run = run_for(root, m, 'C1', 'question_classification', 'R1', 'tfidf_svm')
            for value in (None, '', ' ', [], 1, 'missing', 'C1'):
                with self.subTest(value=value):
                    run['config_sha256'] = put(root, run['config_ref'], {'training_cohort_id': value})
                    with self.assertRaises(ValidationError):
                        export_experiment_inputs(root, 'C1', usage='development', run=run)

    def test_svm_requires_package_and_config_context(self):
        with temporary_directory() as root:
            m, d = mixed_package(root)
            run = run_for(root, m, 'C1', 'question_classification', 'R1', 'tfidf_svm')
            self.assertIn('experiment.svm_training_context_required',
                          validate_experiments(d, [run], [], []).errors)

    def test_svm_version_freeze_and_registration_binding(self):
        with temporary_directory() as root:
            m, d = mixed_package(root)
            run = run_for(root, m, 'C1', 'question_classification', 'R1', 'tfidf_svm')
            run['config_sha256'] = put(root, run['config_ref'], {'training_cohort_id': 'QT'})
            for mutation in ('version', 'freeze', 'registration', 'unfrozen_package'):
                with self.subTest(mutation=mutation):
                    package = inspect_package(root)
                    r = copy.deepcopy(run)
                    if mutation == 'version':
                        r['dataset_version'] = 'other_dataset'
                    elif mutation == 'freeze':
                        package.cohorts['QT'][0]['frozen_at'] = None
                    elif mutation == 'registration':
                        package.manifest['authorized_cohorts'] = [c for c in package.manifest['authorized_cohorts'] if c['cohort_id'] != 'QT']
                    else:
                        package.errors['freeze'].append('synthetic_unfrozen')
                    self.assertFalse(validate_experiments(d, [r], [], [], package, root).valid)

    def test_verb_rule_without_training_binding_passes(self):
        with temporary_directory() as root:
            m, _ = mixed_package(root)
            for task, evaluation, _, _ in CASES:
                with self.subTest(task=task):
                    run = run_for(root, m, evaluation, task, 'R1', 'verb_rule')
                    self.assertEqual(1, len(export_experiment_inputs(root, evaluation, usage='development', run=run)))

    def test_qwen_zero_shot_without_training_binding_passes_offline(self):
        # Only permission metadata and prompt bytes are exercised; no transport exists.
        with temporary_directory() as root:
            m, d = mixed_package(root)
            service = dict(provider='synthetic_provider', service='offline_fixture', region='fixture', purpose='classification')
            d['source_manifest'][0].update(external_api_permission='allowed',
                external_api_scope_json=dict(**service, retention_conditions='Synthetic fixture only.', evidence_ref='permission.txt'))
            for cohort in m['authorized_cohorts']:
                if cohort['cohort_id'] in ('C1', 'AE'):
                    cohort['allowed_operations'].append('external_api')
                    cohort['external_services'] = [service]
            write_tables(root, m, d)
            rebind(root, m)
            (Path(root) / 'prompt.txt').write_text('Synthetic offline template.', encoding='utf-8')
            for task, evaluation, _, _ in CASES:
                with self.subTest(task=task):
                    run = run_for(root, m, evaluation, task, 'R1', 'qwen_zero_shot')
                    run.update(model_provider=service['provider'], prompt_version='fixture_v1',
                               prompt_sha256=digest((Path(root) / 'prompt.txt').read_bytes()))
                    run['config_sha256'] = put(root, run['config_ref'],
                        {'external_service': service, 'prompt_ref': 'prompt.txt'})
                    self.assertEqual(1, len(export_experiment_inputs(root, evaluation, usage='development',
                        operation='external_api', service=service, run=run)))

    def test_answer_analysis_is_not_independent_answer_classification(self):
        with temporary_directory() as root:
            m, d = mixed_package(root)
            run = run_for(root, m, 'AE', 'answer_analysis', 'R1', 'tfidf_svm')
            run['config_sha256'] = put(root, run['config_ref'], {'training_cohort_id': 'AT'})
            report = validate_experiments(d, [run], [], [], inspect_package(root), root)
            self.assertFalse(report.valid)
            self.assertIn('experiment.training_cohort_task', report.errors)
