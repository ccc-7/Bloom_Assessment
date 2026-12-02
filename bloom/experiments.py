"""Generation provenance and experiment cross-table gates. No model execution."""
from collections import Counter
from .contracts import BLOOM
from .validation import Report, validate_table, validate_dataset


def validate_generation(tables, dataset_version):
    report = Report()
    generations = {g['generation_id']: g for g in tables['generation_runs']}
    entities = {kind: {r[key]: r for r in tables[table]} for kind, table, key in (
        ('question', 'questions', 'question_id'), ('answer', 'answers', 'answer_id'),
        ('annotation', 'annotation_log', 'annotation_id'))}
    def error(code):
        report.errors.append('generation.' + code)
    for kind, indexed in entities.items():
        for eid, row in indexed.items():
            gid = row.get('generation_id')
            if not gid:
                continue
            g = generations.get(gid)
            expected = ('ai_annotation',) if kind == 'annotation' else (
                ('answer_generation',) if kind == 'answer' else ('question_generation', 'question_adaptation'))
            if not g or g['purpose'] not in expected or g['status'] != 'success':
                error('record_link')
                continue
            if not any(isinstance(ref, dict) and ref.get('entity_type') == kind
                       and ref.get('entity_id') == eid and ref.get('dataset_version') == dataset_version
                       for ref in g['output_refs_json']):
                error('missing_output_reference')
    dependencies = {}
    for g in generations.values():
        dependencies[g['generation_id']] = set()
        for field in ('input_refs_json', 'output_refs_json'):
            for ref in g[field]:
                if not isinstance(ref, dict) or not all(isinstance(ref.get(k), str) and ref[k]
                    for k in ('entity_type', 'entity_id', 'dataset_version')):
                    error('reference_structure')
                    continue
                if ref['dataset_version'] != dataset_version:
                    error('unresolved_reference_version')
                    continue
                kind = ref['entity_type']
                row = entities.get(kind, {}).get(ref['entity_id'])
                if row is None:
                    error('orphan_reference')
                    continue
                if field == 'output_refs_json' and row.get('generation_id') != g['generation_id']:
                    error('output_backlink')
                if field == 'input_refs_json' and row.get('generation_id'):
                    dependencies[g['generation_id']].add(row['generation_id'])
        try:
            from .release import time_value
            start, finish = g['started_at'], g['finished_at']
            if start and finish and time_value(start) > time_value(finish):
                error('time_order')
            if g['generated_at'] and (not start or not finish or not
                time_value(start) <= time_value(g['generated_at']) <= time_value(finish)):
                error('generated_time')
        except (ValueError, TypeError):
            error('time')
    def visit(gid, active, done):
        if gid in active:
            error('dependency_cycle')
            return
        if gid in done:
            return
        for dependency in dependencies.get(gid, ()):
            visit(dependency, active | {gid}, done)
        done.add(gid)
    done = set()
    for gid in dependencies:
        visit(gid, set(), done)
    return report


def validate_experiments(tables, runs, predictions, answer_predictions, package=None, directory=None):
    """Accept planned runs without outputs; completed/partial require full roster."""
    report = Report()
    report.errors.extend(validate_dataset(tables).errors)
    if package is not None and not package.frozen:
        report.errors.append('experiment.package_not_frozen')
    for table, rows in [('experiment_runs', runs), ('predictions', predictions),
                        ('answer_predictions', answer_predictions)]:
        report.errors.extend(validate_table(table, rows).errors)
    if report.errors:
        return report
    run_index = {r['run_id']: r for r in runs}
    questions = {q['question_id']: q for q in tables['questions']}
    answers = {a['answer_id']: a for a in tables['answers']}
    groups = {g['group_id']: g for g in tables['groups']}
    qpred = {(p['run_id'], p['question_id']): p for p in predictions}
    apred = {(p['run_id'], p['answer_id']): p for p in answer_predictions}
    engines = {'verb_rule', 'tfidf_svm', 'qwen_zero_shot', 'qwen_few_shot'}
    def error(code):
        report.errors.append('experiment.' + code)
    def same_versions(a, b):
        return all(a[k] == b[k] for k in ('dataset_version', 'schema_version', 'guideline_version',
                                        'split_version', 'evaluation_split'))
    for p in predictions + answer_predictions:
        run = run_index.get(p['run_id'])
        is_answer = 'answer_id' in p
        if run is None:
            error('orphan_run')
            continue
        if (run['task'] == 'question_classification') == is_answer:
            error('prediction_table_task')
        q = questions.get(p['question_id'])
        a = answers.get(p.get('answer_id')) if is_answer else None
        if q is None or (is_answer and (a is None or a['question_id'] != p['question_id'])):
            error('entity_fk')
            continue
        if p['group_id'] != q['group_id'] or groups[q['group_id']]['split'] != run['evaluation_split']:
            error('group_or_split')
        if q['review_status'] != 'accepted' or (a and a['review_status'] != 'accepted'):
            error('unreviewed')
        if not is_answer and p['gold_bloom'] != q['final_bloom']:
            error('gold_mismatch')
        if is_answer and any(p[pk] != a[ak] for pk, ak in (
            ('gold_demonstrated_bloom', 'demonstrated_bloom'), ('gold_evidence_status', 'evidence_status'),
            ('gold_alignment', 'alignment_status'))):
            error('gold_mismatch')
        if is_answer:
            if p['gold_evidence_status'] != 'present' and p['gold_demonstrated_bloom'] is not None:
                error('gold_nullability')
            if p['predicted_evidence_status'] in ('no_evidence', 'uncertain') and p['predicted_demonstrated_bloom']:
                error('no_evidence_label')
            if p['predicted_evidence_status'] == 'present' and not p['predicted_demonstrated_bloom']:
                error('present_label_required')
        if run['method'] in ('qwen_zero_shot', 'qwen_few_shot', 'question_conditioned_qwen', 'independent_label_match'):
            if any(p[k] is not None for k in ('confidence', 'scores_json')) or any(p[k] != 'none' for k in ('confidence_kind', 'score_type')):
                error('forbidden_probability')
        try:
            from .release import time_value
            if not run['started_at'] or time_value(p['predicted_at']) < time_value(run['started_at']):
                error('prediction_time')
            if run['finished_at'] and time_value(p['predicted_at']) > time_value(run['finished_at']):
                error('prediction_after_finish')
        except (TypeError, ValueError):
            error('timestamp')
        if package is not None:
            cohort = package.cohorts.get(run['cohort_id'])
            if cohort is None or not any(r['entity_id'] == (p['answer_id'] if is_answer else p['question_id'])
                 and r['input_sha256'] == p['input_sha256'] for r in cohort[1]):
                error('prediction_cohort')
    for run in runs:
        # SVM training provenance cannot be inferred from an evaluation cohort or
        # a model name. Config bytes and a verified package are both mandatory.
        if run['method'] == 'tfidf_svm' and (directory is None or package is None):
            error('svm_training_context_required')
        rows = [p for p in predictions + answer_predictions if p['run_id'] == run['run_id']]
        counts = Counter(p['status'] for p in rows)
        if any(run[field] != counts[state] for field, state in (
            ('n_success', 'success'), ('n_abstained', 'abstained'), ('n_failed', 'failed'))):
            error('run_counts')
        status = run['status']
        if len(rows) > run['n_expected'] or (status not in ('planned', 'running') and len(rows) != run['n_expected']):
            error('expected_count')
        if status == 'planned' and (rows or run['started_at'] or run['finished_at']):
            error('planned_state')
        if status == 'running' and (not run['started_at'] or run['finished_at']):
            error('running_state')
        if status == 'completed' and (counts['success'] != run['n_expected'] or counts['failed'] or counts['abstained']):
            error('completed_state')
        if status == 'partial' and (not counts['failed'] and not counts['abstained']):
            error('partial_state')
        if status == 'failed' and counts['success']:
            error('failed_state')
        if run['task'] in ('question_classification', 'independent_answer_classification'):
            if run['method'] not in engines:
                error('method_task')
        elif run['method'] not in ('independent_label_match', 'question_conditioned_qwen'):
            error('method_task')
        try:
            from .release import time_value
            if run['started_at'] and run['finished_at'] and time_value(run['started_at']) > time_value(run['finished_at']):
                error('run_time_order')
            if run['tuning_started_at'] and time_value(run['split_frozen_at']) >= time_value(run['tuning_started_at']):
                error('tuning_before_split')
            if run['evaluation_split'] == 'test':
                lock = run['configuration_locked_at']
                if lock is None or time_value(lock) < time_value(run['split_frozen_at']):
                    error('test_configuration_unlocked')
                if lock and run['started_at'] and time_value(lock) >= time_value(run['started_at']):
                    error('test_lock_after_start')
        except (TypeError, ValueError):
            error('run_timestamp')
        if package is not None:
            m = package.manifest
            c = package.cohorts.get(run['cohort_id'])
            if c is None:
                error('run_cohort')
            else:
                spec, roster = c
                from .release import cohort_supports_task
                if (not cohort_supports_task(spec, run['task']) or spec['split'] != run['evaluation_split']
                    or spec['input_policy_version'] != run['input_policy_version']
                    or spec['cohort_sha256'] != run['cohort_sha256'] or len(roster) != run['n_expected']
                    or spec['roster_ref'] != run['cohort_ref']):
                    error('run_cohort_binding')
            if any(run[k] != m[k] for k in ('dataset_version', 'schema_version', 'guideline_version')) or run['split_version'] != m['split']['version'] or run['split_frozen_at'] != m['split']['frozen_at']:
                error('run_manifest_version')
            if run['dataset_manifest_sha256'] != package.artifact_hashes.get(run['dataset_manifest_ref']):
                error('run_manifest_hash')
        if directory is not None:
            try:
                from .release import safe_path, digest
                from .data import strict_json
                for ref, checksum in [('config_ref', 'config_sha256'), ('model_artifact_ref', 'model_artifact_sha256'),
                                      ('dataset_manifest_ref', 'dataset_manifest_sha256')]:
                    if run[ref] is not None and digest(safe_path(directory, run[ref]).read_bytes()) != run[checksum]:
                        error('run_artifact_hash')
                if not safe_path(directory, run['environment_ref']).read_bytes():
                    error('run_environment')
                config = strict_json(safe_path(directory, run['config_ref']).read_text(encoding='utf-8'))
                if not isinstance(config, dict):
                    raise ValueError('configuration object')
                training_id = config.get('training_cohort_id')
                if run['method'] == 'tfidf_svm' and (not isinstance(training_id, str) or not training_id.strip()):
                    error('svm_training_cohort_required')
                if config.get('training_cohort_id') is not None:
                    from .release import cohort_supports_task
                    if not isinstance(training_id, str) or not training_id.strip():
                        raise ValueError('invalid training cohort ID')
                    training = package.cohorts.get(training_id) if package else None
                    if not training or not cohort_supports_task(training[0], run['task'], training=True):
                        error('training_cohort_task')
                    elif run['method'] == 'tfidf_svm':
                        manifest = package.manifest
                        registered = [c for c in manifest['authorized_cohorts'] if c['cohort_id'] == training_id]
                        if (not package.frozen or manifest['status'] != 'frozen'
                            or len(registered) != 1 or training[0] != registered[0]
                            or training[0]['frozen_at'] != manifest['split']['frozen_at']
                            or not training[0]['frozen_at']
                            or any(run[k] != manifest[k] for k in ('dataset_version', 'schema_version', 'guideline_version'))
                            or run['split_version'] != manifest['split']['version']):
                            error('svm_training_snapshot_binding')
                if run['method'] in ('qwen_zero_shot', 'qwen_few_shot', 'question_conditioned_qwen'):
                    if not run['prompt_version'] or not run['prompt_sha256'] or digest(safe_path(directory, config['prompt_ref']).read_bytes()) != run['prompt_sha256']:
                        error('prompt_artifact')
                    if package is not None:
                        c = package.cohorts.get(run['cohort_id'])
                        service = config.get('external_service')
                        if not c or 'external_api' not in c[0]['allowed_operations'] or service not in c[0]['external_services'] or service.get('provider') != run['model_provider']:
                            error('qwen_service_permission')
                if run['task'] == 'independent_answer_classification' and run['method'] == 'qwen_few_shot':
                    ids = config.get('few_shot_answer_ids')
                    if not isinstance(ids, list) or not ids or len(ids) != len(set(ids)) or run['few_shot_question_ids']:
                        error('answer_few_shot_configuration')
                    else:
                        for aid in ids:
                            a = answers.get(aid)
                            if a is None or a['review_status'] != 'accepted' or a['evidence_status'] != 'present' or groups[questions[a['question_id']]['group_id']]['split'] != 'train':
                                error('answer_few_shot_leakage')
                if package is not None and run['method'] == 'qwen_few_shot':
                    from .validation import check_permission
                    sources = {s['source_id']: s for s in tables['source_manifest']}
                    examples = ([answers[aid] for aid in config.get('few_shot_answer_ids', [])]
                        if run['task'] == 'independent_answer_classification' else
                        [questions[qid] for qid in run['few_shot_question_ids']])
                    for example in examples:
                        for sid in example['provenance_source_ids']:
                            check_permission(sources[sid], 'external_api', config.get('external_service'))
            except (OSError, ValueError, TypeError, KeyError):
                error('run_artifact')
        for qid in run['few_shot_question_ids']:
            q = questions.get(qid)
            if q is None or q['review_status'] != 'accepted' or groups[q['group_id']]['split'] != 'train':
                error('few_shot_leakage')
        if run['method'] != 'qwen_few_shot' and run['few_shot_question_ids']:
            error('few_shot_method')
        if run['method'] == 'qwen_few_shot' and run['task'] == 'question_classification' and not run['few_shot_question_ids']:
            error('question_few_shot_empty')
        if run['method'] == 'independent_label_match':
            try:
                components = run['component_versions_json']
                if set(components) != {'question_classifier', 'answer_classifier'}:
                    raise ValueError('components')
                for key, task in [('question_classifier', 'question_classification'),
                                  ('answer_classifier', 'independent_answer_classification')]:
                    metadata = components[key]
                    component = run_index[metadata['run_id']]
                    if component['task'] != task or not same_versions(run, component) or any(
                        metadata[k] != component[k] for k in ('method', 'model_version', 'config_sha256', 'input_policy_version')) or not metadata.get('training_task'):
                        raise ValueError('component')
                    if component['status'] not in ('completed', 'partial', 'failed', 'cancelled'):
                        raise ValueError('historical component must be terminal')
                    recorded = [p for p in (predictions if task == 'question_classification' else answer_predictions)
                                if p['run_id'] == component['run_id']]
                    if len(recorded) != component['n_expected']:
                        raise ValueError('component predictions missing')
                if package is not None:
                    pairs = package.cohorts[run['cohort_id']][1]
                    qc = run_index[components['question_classifier']['run_id']]
                    ac = run_index[components['answer_classifier']['run_id']]
                    qids = {r['entity_id'] for r in package.cohorts[qc['cohort_id']][1]}
                    aids = {r['entity_id'] for r in package.cohorts[ac['cohort_id']][1]}
                    if qids != {r['question_id'] for r in pairs} or aids != {r['entity_id'] for r in pairs}:
                        raise ValueError('component roster')
            except (KeyError, TypeError, ValueError):
                error('component_run_binding')
    # Cross-run component references are resolved only after all runs are indexed.
    for p in answer_predictions:
        parent = run_index.get(p['run_id'])
        if parent is None:
            continue
        baseline = parent['method'] == 'independent_label_match'
        if not baseline:
            if any(p[k] is not None for k in ('question_prediction_ref', 'independent_answer_prediction_ref', 'label_match', 'question_predicted_bloom')):
                error('nonbaseline_component_fields')
            if parent['task'] == 'independent_answer_classification':
                if p['alignment_supported'] or p['alignment_decision_status'] != 'not_supported' or p['predicted_alignment'] is not None or p['missing_reasoning_json'] or p['feedback_suggestion']:
                    error('independent_alignment')
            else:
                decision = 'evaluated' if p['status'] == 'success' else 'abstained' if p['status'] == 'abstained' else 'failed'
                if not p['alignment_supported'] or p['alignment_decision_status'] != decision or (p['status'] == 'success') != (p['predicted_alignment'] is not None):
                    error('conditioned_alignment')
            continue
        try:
            qr, ar = p['question_prediction_ref'], p['independent_answer_prediction_ref']
            if not isinstance(qr, dict) or set(qr) != {'run_id', 'question_id'} or not isinstance(ar, dict) or set(ar) != {'run_id', 'answer_id'}:
                raise ValueError('ref shape')
            q = qpred[(qr['run_id'], qr['question_id'])]
            a = apred[(ar['run_id'], ar['answer_id'])]
            qrun, arun = run_index[qr['run_id']], run_index[ar['run_id']]
            if qrun['task'] != 'question_classification' or arun['task'] != 'independent_answer_classification' or qr['question_id'] != p['question_id'] or ar['answer_id'] != p['answer_id'] or not same_versions(parent, qrun) or not same_versions(parent, arun):
                raise ValueError('ref task/entity/version')
            components = parent['component_versions_json']
            for key, component in [('question_classifier', qrun), ('answer_classifier', arun)]:
                metadata = components[key]
                if any(metadata[k] != component[k] for k in ('run_id', 'method', 'model_version', 'config_sha256', 'input_policy_version')) or not metadata.get('training_task'):
                    raise ValueError('component binding')
            expected_status = ('failed' if 'failed' in (q['status'], a['status']) else
                'abstained' if 'abstained' in (q['status'], a['status']) or a['predicted_demonstrated_bloom'] is None else 'success')
            match = ('equal' if q['predicted_bloom'] == a['predicted_demonstrated_bloom'] else 'different') if expected_status == 'success' else 'undetermined'
            if (p['status'] != expected_status or p['label_match'] != match
                or p['predicted_demonstrated_bloom'] != a['predicted_demonstrated_bloom']
                or p['predicted_evidence_status'] != a['predicted_evidence_status']
                or p['question_predicted_bloom'] != q['predicted_bloom']):
                error('component_result_copy')
            if p['alignment_supported'] or p['alignment_decision_status'] != 'not_supported' or p['predicted_alignment'] is not None or p['missing_reasoning_json'] or p['feedback_suggestion'] or p['evidence_json']:
                error('baseline_alignment')
            from .release import time_value
            if time_value(p['predicted_at']) < max(time_value(q['predicted_at']), time_value(a['predicted_at'])):
                error('baseline_before_components')
            if p['attempts_json'] or p['request_ids_json'] or p['input_tokens'] is not None or p['output_tokens'] is not None or p['cost_amount'] is not None:
                error('baseline_double_charge')
        except (KeyError, ValueError, TypeError):
            error('orphan_or_invalid_component_reference')
    # All compared question methods must share their complete input cohort.
    comparisons = {}
    for r in runs:
        if r['task'] == 'question_classification':
            binding = (r['dataset_version'], r['split_version'], r['cohort_sha256'], r['input_policy_version'])
            previous = comparisons.setdefault(r['comparison_id'], binding)
            if previous != binding:
                error('comparison_cohort_mismatch')
    if package is not None:
        answer_comparisons = {}
        for r in runs:
            if r['task'] == 'answer_analysis' and r['cohort_id'] in package.cohorts:
                roster = package.cohorts[r['cohort_id']][1]
                pairs = frozenset((p['entity_id'], p['question_id']) for p in roster)
                binding = (r['dataset_version'], r['split_version'], r['evaluation_split'], pairs)
                if answer_comparisons.setdefault(r['comparison_id'], binding) != binding:
                    error('answer_comparison_pair_mismatch')
    return report
