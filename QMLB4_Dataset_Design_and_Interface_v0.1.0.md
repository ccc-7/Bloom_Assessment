# QMLB4 — Dataset Design & Data Interface v0.1.0

- Student: Taiyu Chen (陈泰宇) | Supervisor: Dr Marie-Luce Bourguet
- Project: Automatic classification of written assessments based on the Bloom taxonomy
- Date: 2026-11-28 | Status: Draft — Pending Project Review
- Schema version: 0.1.0 (proposed); dataset version: not created. No collection, generation, human annotation, repository write or backup has occurred in this round. Old 12 pilot records excluded.

## 1. Requirements and decisions

Approved Specification (Chen Taiyu_2023213400_Spec(5).pdf, pp. 1–3, 5 pages reread): English text-based assessment questions across multiple undergraduate computing/related engineering courses; authentic material prioritised; AI training augmentations and reviewed contrasting answers; no requirement for authentic student answers; six revised Bloom labels; individual annotation and separate supervisor checks; context-sensitive decisions, multipart subquestions, ambiguous/insufficient context advice; group-aware partitions before tuning; generated training variants excluded from test; test prioritises authentic questions; few-shot examples training only. Cognitive demand distinct from difficulty and factual correctness, no automated grading. Record permissions, no confidential/identifiable text to external APIs; redistribution subject to licence. Mid-term (1–5 March 2027): versioned initial data, reviewed answers, guidelines, labels, splits, statistics and supervisor feedback received; final held-out evaluation after mid-term.

Student's account of 2026-11-17 meeting: common undergraduate CS courses, not four International School programmes; authentic + AI materials; AI-assisted annotation with student accountability. Exact course list, counts and review sample not specified by supervisor. All numeric targets, schema identifiers and proposed gates below are implementation proposals, not approved requirements.

## 2. Scope

| course_code | Course | Topics |
|---|---|---|
| DSA | Data Structures and Algorithms | arrays, lists, stacks/queues, trees, graphs, searching, sorting, complexity, algorithm design |
| COA | Computer Organization and Architecture | representation, ISA, CPU, pipeline, cache, memory hierarchy, I/O |
| OS | Operating Systems | processes, threads, scheduling, synchronisation, deadlock, virtual memory, filesystem |
| CN | Computer Networks | layering, reliable transmission, IP, routing, TCP, congestion, DNS, HTTP |
| DB | Database Systems (reserve; not core) | relational model, SQL, normalisation, indexing, transactions |

Accept open-ended written short-answer, explanation, calculation, code/pseudocode tracing, diagnosis, scenario analysis, evaluation and constrained design. Include all required text, tables, formulas and code; keep code indentation, units, notation. Exclude MCQ from core v1 (limited written evidence), unavailable visual context, purely practical tasks needing execution, confidential/active assessments, answer-only items, graduate-level tasks and unresolvable composites. Source-level label does not prove a particular item fits undergraduate scope. Topic codes use course-specific controlled list managed separately; one primary topic, optional additional topics. Avoid overfitting to one university or question template.

## 3. Candidate source inventory (verified landing pages, not item-level permission approval)

Access checked 2026-11-28; all candidates remain pending individual material verification. No questions copied. Permissions are distinct: storage, local research/training, third-party API, adaptation, redistribution, model distribution.

| Candidate | Material | Initial permission evidence / next check |
|---|---|---|
| [MIT 6.006 Fall 2011](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-fall-2011/resources/exams/) | DSA exams | OCW conditions, verify file and third-party exceptions |
| [MIT 6.004 Spring 2009](https://ocw.mit.edu/courses/6-004-computation-structures-spring-2009/pages/tutorial-problems/) | COA tutorials, quizzes | OCW conditions; exclude nontext-dependent items |
| [MIT 6.033 Spring 2018](https://ocw.mit.edu/courses/6-033-computer-system-engineering-spring-2018/) | Undergrad OS/CN subset, written assignments/design | OCW conditions; avoid external readings/third-party works |
| [MIT 6.02 Fall 2012](https://ocw.mit.edu/courses/6-02-introduction-to-eecs-ii-digital-communication-systems-fall-2012/pages/assignments/) | Undergrad communications/network problem sets | OCW conditions; select packet/routing/transport topics only |
| [Berkeley CS162](https://cs162.org/resources/) | OS past exams | [Course policy](https://cs162.org/policies/) copyright and distribution restrictions for non-public content; public does not imply reuse permission; seek author/institution approval before incorporation |
| [Berkeley CS61C](https://cs61c.org/fa26/resources/exams/) | COA past exams | rights not established; pending permission |
| [Wisconsin OSTEP](https://pages.cs.wisc.edu/~remzi/OSTEP/Homework/homework.html) | OS teaching exercises | freely readable; verify text vs code-specific licence; do not infer permission |
| [UCLouvain CNP3 3rd ed.](https://github.com/cnp3/ebook) | CN authentic textbook exercises, not exams | repo declares CC BY-SA 3.0; check specific edition/file/exceptions and API terms |

[MIT OCW terms](https://www.ocw.mit.edu/pages/privacy-and-terms-of-use/): CC BY-NC-SA 4.0; explicitly allows AI training subject to attribution, noncommercial use, and same/compatible licence for distribution of derivative models/systems incorporating OCW content through training. Verify individual items and source licence compatibility. Do not automatically treat external paid API processing as permitted; obtain clarification and check provider terms/data retention. Do not mix licensed content into public repository or release trained weights without reviewing obligations. [MIT 6.828 Fall 2012](https://ocw.mit.edu/courses/6-828-operating-system-engineering-fall-2012/pages/exams/) explicitly Graduate, excluded core. [MIT 6.829](https://ocw.mit.edu/courses/6-829-computer-networks-fall-2002/) not assumed undergraduate; not core. OER exercises distinct from university assessed exams. Potential source ownership/permission issues escalated to supervisor; default unknown=blocked for operation. For each material record original title, author, URL, location, accessed date, permission evidence/conditions. Do not rely on public availability as a licence. Record rejected items and reasons without storing restricted text.

## 4. Size planning (provisional, not target mandate)

Relevant studies: Mohammed & Omar (2018), *Question Classification Based on Bloom’s Taxonomy Using Enhanced TF-IDF*, [paper](https://ijaseit.insightsociety.org/index.php/ijaseit/article/download/6835/pdf_848), 600 balanced exam questions; EduQG (2022), [paper](https://arxiv.org/abs/2210.06104), 903 Bloom-labelled questions, chiefly MCQ; [Computer Science Course Queries dataset (2024)](https://www.sciencedirect.com/science/article/pii/S2352340924000829), 8,811 student queries (not written assessments). [Ullrich & Geierhos 2021](https://aclanthology.org/2021.icnlsp-1.34/) is a QA proof of concept using SQuAD and keywords, not a direct six-class CS assessment dataset benchmark. These are context, not statistical justification for an exact N. The final N depends on pilot and actual independent groups.

| Label | Authentic English | AI augmentation | Total |
|---|---:|---:|---:|
| Remember | 70 | 20 | 90 |
| Understand | 75 | 15 | 90 |
| Apply | 80 | 10 | 90 |
| Analyse | 65 | 15 | 80 |
| Evaluate | 40 | 30 | 70 |
| Create | 30 | 30 | 60 |
| Total | 360 | 120 | 480 |

Planning scenario: 480 eligible question units (360 authentic, 120 augmentation), around 90 authentic units per course if feasible; 270 answer records (90 selected questions × 3 contrasting responses). Not actual counts. 24 new calibration questions (~6/course, spread labels) not held-out test. Can become train after final review. Recompute class/source/topic/curriculum/format counts, duplicate and exclusion rates, unique groups per class, authentic test feasibility, permission/API coverage, and measured review time. 480×3 min + 270×5 min = 46.5h annotation estimate excluding sourcing, corrections and supervisor review. Pilot determines workload/targets. If authentic Evaluate/Create scarce, expand authentic sources; do not fabricate test cases or label to hit quota. Report realised distribution. Distinguish independent groups, rows, source documents and answer rows; no claim that question count equals effective independent N. A small authentic test gives uncertain per-class results; report support and limitations, optionally group bootstrap CIs if feasible.

## 5. Source and augmentation strategy

`authentic_en`: unchanged English assessment text apart from documented cleaning; `translated`: genuine non-English source translated, permission and translation QA required (not planned for core); `adapted`: derivative/paraphrase (human or AI, record creator); `ai_generated`: independent newly generated question, not derived directly from a particular original. All non-authentic types train only in v0.1 proposal. Only augment after splits; inherit group from parent, independently generated content gets new group only after near-duplicate checks. Generation parameters, model/version/prompt, target class, timestamp, evidence, review status saved. Never use target as gold; discard/relabel flawed or unrealistic cases. Do not access test for prompt development. Compare authentic-only training vs augmented training on identical authentic dev/test; report source/class/length/style effects. Answers are a separate task: selected train/dev/test authentic questions have synthetic contrasted answers; generation planned after group split; test answer generation settings/rubric locked before use and not calibrated on test. No genuine student answers required. Do not force an answer to match a target status; record actual status. Avoid label-revealing wording or artificial uniform lengths, use plausible responses including incomplete reasoning and fact errors independently. Keep answer text and question context both available for contextual analysis.

## 6. Annotation rubric v0.1 (proposed)

Reference: Krathwohl, D.R. (2002), *A Revision of Bloom’s Taxonomy: An Overview*, doi:10.1207/s15430421tip4104_2. Use revised cognitive process dimension, not difficulty/knowledge dimension.

| Label | Required cognitive process | Boundary |
|---|---|---|
| Remember | retrieve/recognise known facts or definitions | listing by recall, not explanation |
| Understand | interpret, exemplify, classify, summarise, infer, compare, explain meaning | routine concept comparison without evidence-based judgment |
| Apply | execute/implement a known procedure in given conditions | tracing a specified algorithm or computing a result; not automatically Analyse because complex |
| Analyse | differentiate/organise/attribute parts, diagnose relationships or causes | requires decomposing evidence, not just explaining known process |
| Evaluate | check/critique or justify judgment against criteria and evidence | selecting with justified trade-offs, not enumerating differences |
| Create | generate/plan/produce coherent original solution for constraints | following fixed template/routine recipe remains Apply, even if verb is design |

Questions: review task object, mandatory deliverable, context, assumed prior instruction, expected minimal sufficient reasoning. Choose principal required process, not highest verb, not longest answer. If subquestions separable, split into independently answerable units; preserve original shared context, source locators and same group; exclude an indivisible ambiguous unit from core pending review, never force class. Secondary required labels optional; they are not multi-label gold. Use evidence exact excerpt and rationale in Chinese or English; flags for ambiguity/multipart/insufficient context, rationale and adjudication record. Unknown label is blank, not seventh class. Answer: judge actual written process (no inference from eloquence, target or grade); label dominant evidenced cognitive process independently. If no evidence (blank/off-topic) allow null demonstrated_bloom with explicit no-evidence state, exclude from six-class answer-label evaluation, retain for alignment if appropriate. Alignment is question-conditioned: demonstrates = all essential demanded cognitive operations evidenced; partly_demonstrates = meaningful portion of demanded operation but missing essential reasoning; does_not_demonstrate = none of required operation, including unrelated answers. Simply using same or higher Bloom label does not prove alignment; factually wrong answer may still exhibit process; correctness separate optional diagnostic, not grading. Record supporting exact spans, missing reasoning and actionable next step grounded in question. Difficulty not inferred from Bloom; optional separate annotation. For illustrative rubric examples, no dataset records: applying a prescribed sorting algorithm = Apply, diagnosing why it fails in scenario = Analyse, justifying one algorithm against memory/time criteria = Evaluate, creating a new constrained solution = Create. Mere recall of a solution can have no alignment with design requirement. Do not claim these are collected or generated samples.

Workflow: source permission gate → text QA → dedup/group → student independently records initial judgment before viewing AI suggestion (AI suggestions may be generated later or hidden) → compare and resolve each discrepancy → student final label + rationale + date/version → supervisor sample check separate, any revisions logged. AI is not independent human annotator; do not report AI-human agreement as inter-rater reliability. Suggested supervisor sample stratified by course/class/source + uncertainty, 10–15% subject to availability; separate initial sample from targeted disputes; if genuine independent supervisor pre-adjudication labels available, report agreement with sample size, selection and limitations. Student must explicitly confirm each included row; no approval inferred. Batch 6–12 questions; track elapsed time, uncertainty, label revisions, exclusion reasons. Pilot and guideline changes versioned; audit all affected labels after changes, ensure test not used for tuning.

## 7. CSV interface contract (schema v0.1.0, proposed)

UTF-8, RFC 4180 quoting, header row, comma delimiter, LF line endings; preserve newline in quoted code/text; IDs strings; timestamps ISO 8601 UTC, date YYYY-MM-DD. Blank = null, not literal `None`, `nan`, `unknown` (except controlled enum `unknown`). Bool `true`/`false`. JSON arrays only for list-valued fields, e.g. `[]`; CSV writer escapes quotes. No production rows supplied. Required refers to accepted/exported rows; pending records may omit final labels/assessments, but cannot enter experiment. Use stable opaque IDs Q000001/A000001/G000001/S000001/AR000001; no label/source/split encoded in IDs. IDs unique and never reused; no P06/P11/P12 legacy import. Keep raw files private; source locators are not secret paths in public release. Canonical question input = question_text plus context_text (if provided), course only if explicitly part of shared model input. Every model sees identical configured inputs. Never feed label/target/author/review metadata into classifiers. No answer_text in question classification. Use fixed label order Remember, Understand, Apply, Analyse, Evaluate, Create. Case-sensitive.

Legend: R = required, O = optional, C = conditional; str = string, enum = controlled string; text = multiline string; date/time = ISO date/datetime. All example codes are schema tokens, not actual data.

### 7.1 questions.csv (one row per independently answerable unit)

| Field | Type | Required | Meaning / constraints |
|---|---|---|---|
| question_id | str | R | PK |
| group_id | str | R | FK groups.csv |
| source_id | str | R | FK source_manifest.csv, generator record for independent AI |
| parent_question_id | str | C | FK questions.csv for adapted/translated/derived generation; same group; empty for independent originals |
| source_locator | str | R | page/question/subpart or generation batch/item |
| assessment_type | enum | R | exam, exercise, coursework, textbook_exercise, synthetic |
| source_type | enum | R | authentic_en, translated, adapted, ai_generated |
| original_language | str | R | ISO 639-1 e.g. en |
| course_code | enum | R | DSA, COA, OS, CN; DB reserved |
| topic_code | str | R | controlled by course topic registry |
| question_type | enum | R | short_answer, explanation, calculation, code_trace, diagnosis, scenario_analysis, evaluation, design, other |
| context_text | text | O | shared required English context, no answers |
| question_text | text | R | English unit text, preserved formatting |
| original_text_ref | str | C | locator for originals, private source file/page; no restricted text in public release |
| text_edit_notes | text | C | cleaning/splitting/translation/adaptation history; required if altered |
| context_status | enum | R | complete, insufficient, uncertain |
| multipart_flag | bool | R | extracted from shared original multipart task |
| ambiguity_flag | bool | R | ambiguity present |
| ambiguity_notes | text | C | required if flagged or insufficient |
| target_bloom | enum | C | intended generated class; never gold; required for AI generation |
| final_bloom | enum | C | six labels, blank for unresolved; required if accepted |
| secondary_blooms | JSON array | O | six labels only |
| annotation_evidence | text | C | exact excerpt(s) from question/context, required when accepted |
| annotation_rationale | text | C | rationale for human final label |
| difficulty | enum | O | easy, medium, hard, uncertain; no automatic Bloom mapping |
| review_status | enum | R | pending, accepted, needs_resolution, excluded |
| exclusion_reason | text | C | if excluded or needs_resolution |
| guideline_version | str | C | rubric used for final annotation |
| final_reviewer | str | C | actual person ID (e.g. author ID); never AI as final reviewer |
| reviewed_at | datetime | C | actual date/time |
| generation_id | str | C | FK generation_runs.csv if AI-generated/adapted by AI |

### 7.2 answers.csv (one row per response to a question)

| Field | Type | Required | Meaning / constraints |
|---|---|---|---|
| answer_id | str | R | PK |
| question_id | str | R | FK questions.csv; group/split inherited via joins |
| answer_source_type | enum | R | ai_generated, author_written (authentic_student not in v0.1) |
| generation_id | str | C | FK generation_runs.csv if AI-produced |
| answer_text | text | R | English answer; intentional blank only paired with no_evidence flag |
| target_alignment | enum | C | demonstrates, partly_demonstrates, does_not_demonstrate; generation intent only |
| target_bloom | enum | O | requested generation category, if specified |
| demonstrated_bloom | enum | C | six labels; blank if no_evidence/uncertain |
| evidence_status | enum | R | present, no_evidence, uncertain |
| alignment_status | enum | C | demonstrates, partly_demonstrates, does_not_demonstrate; accepted required |
| answer_evidence | text | C | exact excerpt(s) when present; explain absent evidence |
| alignment_rationale | text | C | compare demanded and observed process |
| missing_reasoning | text | C | required if not fully demonstrates |
| feedback_suggestion | text | C | specific actionable English suggestion, required when accepted |
| factual_correctness | enum | O | correct, partly_correct, incorrect, not_assessed, uncertain; separate diagnostic, not automatic grade |
| factual_notes | text | O | any factual ambiguity/caution |
| review_status | enum | R | same enum as questions.csv |
| exclusion_reason | text | C | reason if needs_resolution/excluded |
| guideline_version | str | C | used rubric |
| final_reviewer | str | C | actual human reviewer |
| reviewed_at | datetime | C | actual timestamp |

### 7.3 source_manifest.csv (one row per identifiable document, licensed exercise set, or synthetic generation provenance)

| Field | Type | Required | Meaning / constraints |
|---|---|---|---|
| source_id | str | R | PK |
| source_kind | enum | R | institutional_assessment, open_textbook, synthetic_generation, other |
| institution | str | C | institution/publisher if real |
| source_course | str | O | original course name/code |
| source_level | enum | R | undergraduate, graduate, mixed, unknown, not_applicable |
| document_title | str | R | source title or generation description |
| author_or_rightsholder | str | C | actual identity if known |
| term_year | str | O | original course term/year |
| source_url | str | C | official direct file URL or durable page; written permissions may use internal reference |
| accessed_on | date | C | actual access date |
| file_sha256 | str | C | hash of downloaded source if permitted; blank if no file |
| licence | str | R | specific licence or unknown/not_applicable |
| licence_url | str | C | terms if available |
| permission_evidence_ref | str | C | actual licence/permission record and checked date |
| storage_permission | enum | R | allowed, conditional, denied, unknown, not_applicable |
| local_research_permission | enum | R | same enum, includes local analysis/training |
| external_api_permission | enum | R | same enum, check specific service/usage |
| adaptation_permission | enum | R | same enum |
| redistribution_permission | enum | R | same enum |
| model_distribution_permission | enum | R | same enum |
| permission_conditions | text | C | attribution, NC/SA, provider conditions etc. |
| permission_checked_on | date | C | date of actual item check |
| permission_status | enum | R | candidate, approved_for_defined_use, blocked, rejected |
| permission_reviewer | str | C | actual reviewer after gate |
| notes | text | O | availability, exclusions, restrictions |

Conditional permissions must have recorded conditions satisfied for intended operation; unknown/denied cannot pass that operation's export gate. An API evaluation cohort is eligible only if both question/source and answer rights allow that provider; keep local-only data outside API cohort and log excluded counts. All compared models use identical common eligible test cohort; optional local-only metrics reported separately, not directly compared. No silent transmission or public release.

### 7.4 Additional lightweight control tables (required for traceability)

`groups.csv`: group_id (PK), root_source_id (FK), root_locator (str), grouping_reason (text), calibration_flag (bool), split (enum train/dev/test/unassigned), split_version (str), frozen_at (datetime nullable). Root source/locator identify first observed item, not sole provenance; merged groups retain per-question source. Group membership authoritative here via questions.csv; answer partition obtained by join. No redundant editable split in question/answer master tables. Derived model exports may materialise it, must equal join.

`annotation_log.csv`: annotation_id (PK), entity_type (question/answer), entity_id (FK conditional), stage (ai_candidate/human_initial/human_final/supervisor_check/revision), annotator_id, annotator_role (ai/student/supervisor), annotation_at (datetime), rubric_version, suggested_bloom (six/null), suggested_alignment (three/null, answer only), evidence, rationale, uncertainty_notes, prior_annotation_id (nullable FK), generation_id (nullable FK for AI), decision (proposed/confirmed/disputed/revised), notes. Append only. Final master labels must match latest actual human_final/revision record, not AI or presumed supervisor approval. Supervisor checks separate from student gold; corrections require student revision record. No supervisor row until actual check happens.

`generation_runs.csv`: generation_id (PK), purpose (question_generation/question_adaptation/answer_generation/ai_annotation), model_provider, model_name_version, prompt_version, prompt_ref (private safe reference), settings_json, generated_at (datetime), input_refs_json, output_refs_json, notes. No API keys or restricted text in logs. Prompt text and configuration stored only where permitted. `dataset_manifest.json` (later): dataset_version, schema_version, guideline_version, split_version, seed, file hashes, created_at, counts and authorized export cohort. `topic_registry.csv`: course_code, topic_code, topic_name, version.

## 8. Partition plan

Plan based on 360 authentic rows prior to augmentation: train 216 (60%), dev 72 (20%), test 72 (20%); add 120 reviewed training-only augmentations → train 336, dev 72, test 72 (70/15/15% of final rows). These are targets, not exact counts under group constraints. Prefer 12 authentic test rows/class with adequate independent groups, if realistically available; dev each class represented, aim >=6 independent groups where feasible. If rare class insufficient, add authentic materials, adjust quota or report reduced support with supervisor; never use synthetic test filler. Balanced test is curated, not representative of natural course distribution. Course/source variety checked; do not split shared stem/parent/subparts/near duplicates (including across courses/years); when feasible hold out complete assessment document or source edition to reduce source/template leakage; if not feasible record limitations. All answers, translations, paraphrases and derived variants inherit group; transitive grouping through shared context, templates/duplicates, not mere broad topic. Use normalized fingerprint preserving numerics/negation plus semantic similarity as candidate flags and manual inspection; group before allocation. Seed proposed 42, deterministic group-level stratification optimising label/course/source counts, not random row split. Use single group split persisted (mixed-label groups count all labels); no group crossover, no orphan FK. Calibration groups train or unassigned only. Split after authentic review, before model or prompt tuning; generate variants only from train or independently for train. New items near test groups cannot be train. Freeze final test group roster and hashes before tuning, isolate from prompt exemplars and development. Annotator necessarily sees test content for gold labels but no tuning from it; test annotation done under frozen rubric; document public source potential pretraining contamination, no absolute claim unseen by LLM. If fundamental schema/rubric change before final test, version and document independent reserve/redo split before results; never silently adjust after examining predictions. Few-shot examples train only. Answer subset planning: 36 train/24 dev/30 test questions × 3 answers=108/72/90; select diverse classes, aim 5 test questions each class, actual group feasibility governs. Evaluate factual diagnostic separately, report answer-label support including excluded no-evidence cases. Answer alignment evaluated on common pairs; correlation within question/group noted.

## 9. Validation and release gates

- No accepted item without source provenance and permission relevant to planned experiment, complete context, final label and actual reviewer/date/rubric; accepted answers require accepted parent and final alignment, evidence/rationale; documented no-evidence exceptions allowed for alignment only.
- PK uniqueness, FK integrity and no parent cycles; group split one-to-one, parent and child same group, answers derive split; no non-authentic question in dev/test, no calibration group in test; generated target not automatically gold.
- Validate enum, JSON, booleans, UTF-8, exact evidence against input (allow explicitly documented absence), nonblank text except documented blank answer, duplicate/near-duplicate audit, no answer keys/label leakage in question input. Check ACLs separately for raw files, API exports, public exports, trained models; default deny where unresolved. Export stable IDs, dataset hashes, seed, counts by course/topic/type/label/source/group/partition, missing/excluded flags; record AI/human/supervisor counts separately. Verify model inputs don't include gold metadata, shared comparable cohort. Train TF-IDF fit on train only.
- Version design/rubric/schema separately from data releases; no repeated calibration used as final test. Change log includes what/why/actual actor, counts and impact, permission changes. Freeze test and keep independent from development; use final test only after configuration locked. Keep restricted data out of public repository and use .gitignore/private storage subject to permission; no repository changes in current round.

## 10. Supervisor confirmations

1. Are four core courses appropriate, especially authentic OS/CN from undergraduate systems or open textbook exercises? If permissions insufficient, is DB reserve acceptable?
2. Are 480 question and 270 answer scenario and initial 24-question pilot workable? Confirm after real material inventory and measured review time rather than binding count now.
3. Is pure authentic English held-out test with train-only synthetic augmentation acceptable, and what to do if authentic Evaluate/Create are scarce?
4. Agree source use/permissions and institution guidance, including OCW AI training/model distribution conditions, public/private storage, and Qwen external API processing; confirm permission-specific common comparison cohort.
5. Agree annotation unit/splitting, handling indivisible ambiguity, no-evidence answer exceptions, process-vs-correctness separation; agree supervisor sample size and review approach.
6. Confirm synthetic contrast answer evaluation role, no real student answers required, and no claims of grading/learning gains; ensure final testing occurs after mid-term.

## 11. Handoff / next steps

Completed: actual Specification reread, source landing and policy survey, proposed scope, scale scenario, rubrics, interface, split plan and quality gates. Decisions proposed (not approved): four courses, 480/270 scenario, 24 calibration questions, pure authentic test, train-only augmentation, group split + logs, permissions operation-specific. Data version: no dataset yet; design/schema v0.1.0 draft; no repository modifications, source extraction, sample generation, backups or actual student/supervisor approvals. Pending: project control review, source item-specific permissions, inventory counts, cross-source variety, timing/label pilot, supervisor confirmations. Next: after review, limited permission/source inventory (metadata only), then 24 newly sourced calibration units, refine guidelines and schema, decide N/split viability, then production. No mass generation now.

Suggested bounded VS Code Codex prompt (only after project control approves this draft):
> Read AGENTS.md, PROJECT_STATUS.md and README.md first. Review QMLB4_Dataset_Design_and_Interface_v0.1.0.md as a proposed interface, not a final dataset. Report mismatches with the restart management documents; propose exact file paths and validation requirements. Do not import old 12 records; do not generate questions or answers, download source material, send API requests, install packages, modify files, start services, or perform Git writes. Return a concise read-only audit and list decisions requiring confirmation. Stop after report.
