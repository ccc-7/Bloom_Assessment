# QMLB4 数据接口 v0.1.1

项目：Automatic classification of written assessments based on the Bloom taxonomy。

日期：2026-12-02（Asia/Shanghai）。状态：接口冻结候选，待学生及项目总控审查。schema_version = 0.1.1；尚无新正式数据版本或实际实验结果。本文件是研究软件接口记录，不是正式提交报告。

根目录 v0.1.0 设计原样保留。本版本规范新数据接口，不覆盖旧来源清单，不迁移旧 12 条校准记录，不新建 CSV 或算法模块。正式范围、研究要求和正式评价时间仍遵守获批 Specification；本轮未重新核验学校原文件、来源网站或许可。

## 1. 版本差异与适用范围

- 将原七表补全为逐字段字典，新增 experiment_runs.csv、predictions.csv、answer_predictions.csv。
- 新增最终标注记录外键、稳定标注顺序、topic 复合键、逐项权限和派生来源血缘约束。
- 明确无证据答案、失败/弃权、非概率分数、纯标签匹配不输出三档匹配的规则。
- 固定模型输入允许字段，冻结分区与比较样本清单后再调参，完整记录版本、配置、耗时、用量和实际指标。
- DSA、COA、OS、CN 为实施提案的四门核心课程，DB 为备用。480 题/270 答案、24 题校准、划分比例及抽查比例均沿用为待确认方案，不是已实现或获批指标。

## 2. 通用格式、枚举与字段解释

UTF-8（新文件不带 BOM）、逗号分隔、RFC 4180 引号、LF 行尾。文本内部换行和代码缩进保留。ID 一律字符串、稳定且不编码类别/来源/分区，删除后不复用。日期 YYYY-MM-DD，时间 ISO 8601 UTC（Z），不得倒填。

R=每行必须为非 null 合法值；O=可为 null，非 null 时仍须满足类型、枚举及关系规则；C=条件为真时必须非 null，条件为假时可空，明确写“必须空”的场景禁止填值。不得把 C 理解为任意可选。类型/合法值列定义非 null 值域，是否可空仅由 R/O/C 与显式条件共同决定，禁止在 R 行另写可为 null。所有列（含 O/C）均必须出现在表头，不接受未知列。

CSV 空单元格（包括被引号包围的空字符串）统一解析为 null；文本全为空白也按缺失处理，但不修剪非空正文的代码缩进。禁止用 None/nan/字符串 null 代替缺失。实际 JSON 使用 null；R 的 JSON 数组/对象可按字段约定为 []/{}，它们不是 null。故意空答案的 answer_text 改为 C，仅 no_evidence 时允许 null，不能对 R 设置例外。

草稿同样遵守 R 及已触发的 C；未裁定记录通过 review_status=pending/needs_resolution 令接受条件尚未触发，不通过暂缺必填值绕过校验。预测表是最终持久化的评价记录：gold 在推理结束后由评价器关联，然后才验证/写入，R 的 gold 不表示推理器可读取 gold。失败记录也保留冻结样本的真实 gold。

### 2.1 条件必填的统一判定

字段表中明确条件及第 5/6 节为契约的一部分；同一字段的多个独立必填触发条件按“任一触发即必填”处理；单个条件内部明确列出的资格限制须同时满足。显式“必须空”与必填条件同时触发时，说明该行状态组合非法，必须阻断校验，不能任选一种。

| 表/场景 | 必须非 null 的 C 字段 | 必须空或可空的边界 |
|---|---|---|
| questions accepted | final_bloom、annotation_evidence、annotation_rationale、guideline_version、final_reviewer、reviewed_at、final_annotation_id | 未裁定时这些最终字段全部空，AI 候选仅入日志；context_text 见第 5 节 |
| questions 来源/派生 | authentic_en/translated/adapted 的 original_text_ref；有改动的 text_edit_notes；派生的 parent_question_id；AI 生成/改编的 generation_id 和 target_bloom；歧义或 context_status!=complete 的 ambiguity_notes | 独立原题 parent_question_id 必须空；人工改编不得伪造 generation_id |
| questions/answers 排除 | review_status=needs_resolution/excluded 时 exclusion_reason | pending/accepted 无当前排除原因时空 |
| answers | evidence_status!=no_evidence 时 answer_text；accepted 时 alignment_status、answer_evidence、alignment_rationale、feedback_suggestion、guideline_version、final_reviewer、reviewed_at、final_annotation_id；present 时 demonstrated_bloom | no_evidence/uncertain 时 demonstrated_bloom 必须空；no_evidence 可以非空但离题，也可以空答案 |
| answers 生成与缺失 | ai_generated 时 generation_id；生成任务明确要求对比匹配档次时 target_alignment；accepted 且 alignment_status!=demonstrates 时 missing_reasoning | 未要求目标档次可空，不从最终标签补填 target；fully demonstrates 无缺失时 missing_reasoning 空 |
| source_manifest | 真实来源且机构已知时 institution；已知权利人时 author_or_rightsholder；用网页获取时 source_url/accessed_on；合法保存文件时 file_sha256；有许可条款 URL 时 licence_url；完成权限门禁时 permission_evidence_ref/permission_checked_on/permission_reviewer；有条件时 permission_conditions；获准外部处理时 external_api_scope_json | 信息未知保持 candidate/blocked，不能用 null 表示已通过对应用途 |
| groups | split!=unassigned 时 split_version；冻结时 frozen_at | 冻结的分配组不得缺任一字段 |
| annotation_log | 最终题目裁定 suggested_bloom；最终答案裁定 evidence_status/suggested_alignment 及 present 时 suggested_bloom；最终裁定 evidence/rationale；用于支持 context_text 为空且 context_status=complete 自足判定的同实体 human_initial 记录，其 rationale 必须非空（见 5.1）；revision 的 prior_annotation_id；ai_candidate 的 generation_id；supervisor_check 的 reviewed_annotation_id | 题目 suggested_alignment/evidence_status 必须空；答案 no_evidence/uncertain 的 suggested_bloom 必须空 |
| generation/experiment 时间 | 已开始时 started_at；终止状态 finished_at；generation success 时 generated_at | planned 未开始 started_at 空，非 success 的 generated_at 空 |
| experiment 配置 | 使用本地产物时 model_artifact_ref/model_artifact_sha256；Qwen 方法 prompt_version/prompt_sha256；已调参 tuning_started_at；test 的 configuration_locked_at；支持且使用随机性的 seed | 不适用时空，不伪造随机支持；基线组件 Prompt/模型信息在 component_versions_json 中分别完整记录 |
| runtime 用量/费用 | 有 API 且该项实际可知时 input_tokens/output_tokens；已实际执行时 latency_ms；cost_basis=actual/estimated 时 cost_amount/currency，estimated 时 pricing_version；failed 时 error_code | 无 API 时 token 空；unknown/not_applicable 的 cost_amount/currency/pricing_version 空；未执行的失败 latency_ms 可空 |
| predictions | success 时 predicted_bloom；abstained 时 abstention_reason | failed/abstained 的 predicted_bloom 空，其余状态 abstention_reason 空 |
| answer_predictions | 独立标签匹配行两项组件引用；基线且题目侧 success 时 question_predicted_bloom；答案侧成功且 present 时 predicted_demonstrated_bloom；答案侧成功时 predicted_evidence_status；条件分析 success 且已判断时 predicted_alignment | 组件/基线/条件方法的精确状态见 6.1；gold_demonstrated_bloom 仅 gold_evidence_status=present 时必填，否则空 |
| 概率/分数 | confidence_kind!=none 时 confidence；score_type!=none 时 scores_json | 互锁与 Qwen 限制见 6.2 |


- BLOOM：Remember、Understand、Apply、Analyse、Evaluate、Create，大小写敏感，固定该顺序。无证据/未知不是第七类。
- ALIGN：demonstrates、partly_demonstrates、does_not_demonstrate，即已体现、部分体现、未体现。
- REVIEW：pending、accepted、needs_resolution、excluded。
- PERMISSION：allowed、conditional、denied、unknown、not_applicable。
- SPLIT：train、dev、test、unassigned。实验运行不允许 unassigned。
- OUTCOME：success、abstained、failed；错误原因独立记录，不以默认 Bloom 标签代替失败。
- str：非空字符串（可空字段除外）；text：保留格式文本；int：整数；float：有限数值；bool：true/false；sha256：64 位十六进制；JSON 中不接受 NaN/Infinity。

下列每张表的“模型输入”指字段值是否进入特征或 Prompt，不是是否可供控制器读取。N=禁止；Q=题目分类及条件答案分析可用；A=独立/条件答案分析可用。ID 仅用于关联，不作为输入。所有模型解释和反馈应输出英文；内部审核理由可用中文。

## 3. 十张表的完整字段字典

### 1. questions.csv

| 字段 | 类型 | 必填 | 键/引用 | 含义与条件 | 合法值 | 数据来源 | 模型输入 |
|---|---|---|---|---|---|---|---|
| question_id | str | R | PK | PK | 非空字符串，满足含义约束 | 人工登记/文本转录 | N |
| group_id | str | R | FK groups.group_id | FK groups.csv | 非空字符串，满足含义约束 | 人工登记/文本转录 | N |
| source_id | str | R | FK source_manifest.source_id | FK source_manifest.csv, generator record for independent AI | 非空字符串，满足含义约束 | 已登记来源或生成来源 | N |
| parent_question_id | str | C | FK questions.question_id | FK questions.csv for adapted/translated/derived generation; same group; empty for independent originals | 存在的引用 ID；空值仅按 2.1 判定 | 人工登记/文本转录 | N |
| source_locator | str | R | — | page/question/subpart or generation batch/item | 非空字符串，满足含义约束 | 人工登记/文本转录 | N |
| assessment_type | enum | R | — | exam, exercise, coursework, textbook_exercise, synthetic | exam/exercise/coursework/textbook_exercise/synthetic | 人工登记/文本转录 | N |
| source_type | enum | R | — | authentic_en, translated, adapted, ai_generated | authentic_en/translated/adapted/ai_generated | 人工登记/文本转录 | N |
| original_language | str | R | — | ISO 639-1 e.g. en | ISO 639-1，例如 en | 人工登记/文本转录 | N |
| course_code | enum | R | — | DSA, COA, OS, CN; DB reserved | DSA/COA/OS/CN，DB 需启用备用决定 | 人工登记/文本转录 | N |
| topic_code | str | R | FK (course_code,topic_code) → topic_registry | controlled by course topic registry | 非空字符串，满足含义约束 | 人工登记/文本转录 | N |
| question_type | enum | R | — | short_answer, explanation, calculation, code_trace, diagnosis, scenario_analysis, evaluation, design, other | short_answer/explanation/calculation/code_trace/diagnosis/scenario_analysis/evaluation/design/other | 人工登记/文本转录 | N |
| context_text | text | O | — | 必要共享英文背景，不含答案；题目完全自足且人工核实无需额外背景时允许空 | 非空保格式背景文本；可空条件见第 5 节 | 人工登记/文本转录 | Q |
| question_text | text | R | — | English unit text, preserved formatting | 非空字符串，满足含义约束 | 人工登记/文本转录 | Q |
| original_text_ref | str | C | — | locator for originals, private source file/page; no restricted text in public release | 非空字符串，满足含义约束 | 人工登记/文本转录 | N |
| text_edit_notes | text | C | — | cleaning/splitting/translation/adaptation history; required if altered | 非空字符串，满足含义约束 | 人工登记/文本转录 | N |
| context_status | enum | R | — | 所需背景是否完整，而非 context_text 是否非空；complete 的判定见第 5 节 | complete/insufficient/uncertain | 人工登记/文本转录 | N |
| multipart_flag | bool | R | — | extracted from shared original multipart task | true/false | 人工登记/文本转录 | N |
| ambiguity_flag | bool | R | — | ambiguity present | true/false | 人工登记/文本转录 | N |
| ambiguity_notes | text | C | — | required if flagged or insufficient | 非空字符串，满足含义约束 | 人工登记/文本转录 | N |
| target_bloom | enum | C | — | intended generated class; never gold; required for AI generation | BLOOM | 生成任务及运行记录，绝非 gold | N |
| final_bloom | enum | C | — | six labels, blank for unresolved; required if accepted | BLOOM | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| secondary_blooms | JSON array | O | — | six labels only | BLOOM 数组，去重 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| annotation_evidence | text | C | — | exact excerpt(s) from question/context, required when accepted | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| annotation_rationale | text | C | — | rationale for human final label | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| difficulty | enum | O | — | easy, medium, hard, uncertain; no automatic Bloom mapping | easy/medium/hard/uncertain | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| review_status | enum | R | — | pending, accepted, needs_resolution, excluded | REVIEW | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| exclusion_reason | text | C | — | if excluded or needs_resolution | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| guideline_version | str | C | — | rubric used for final annotation | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| final_reviewer | str | C | — | actual person ID (e.g. author ID); never AI as final reviewer | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| reviewed_at | datetime | C | — | actual date/time | ISO 8601 UTC | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| generation_id | str | C | FK generation_runs.generation_id | FK generation_runs.csv if AI-generated/adapted by AI | 存在的引用 ID；空值仅按 2.1 判定 | 生成任务及运行记录，绝非 gold | N |
| final_annotation_id | str | C | FK annotation_log.annotation_id | accepted 必填，指向同实体当前生效的人工最终裁定 | stage=human_final/revision、annotator_role=student、decision=confirmed；见第 5 节 | 人工裁定选择 | N |
| provenance_source_ids | JSON array | R | 各元素 FK source_manifest.source_id | 题目及背景全部来源，含派生祖先和生成来源，必须包含 source_id | 非空去重 ID 数组 | 来源血缘核查 | N |

### 2. answers.csv

| 字段 | 类型 | 必填 | 键/引用 | 含义与条件 | 合法值 | 数据来源 | 模型输入 |
|---|---|---|---|---|---|---|---|
| answer_id | str | R | PK | PK | 非空字符串，满足含义约束 | 人工登记/文本转录 | N |
| question_id | str | R | FK questions.question_id | FK questions.csv; group/split inherited via joins | 非空字符串，满足含义约束 | 人工登记/文本转录 | N |
| answer_source_type | enum | R | — | ai_generated, author_written (authentic_student not in v0.1) | ai_generated/author_written | 人工登记/文本转录 | N |
| generation_id | str | C | FK generation_runs.generation_id | FK generation_runs.csv if AI-produced | 存在的引用 ID；空值仅按 2.1 判定 | 生成任务及运行记录，绝非 gold | N |
| answer_text | text | C | — | 实际英文答案；非 no_evidence 必填，故意空答案仅 no_evidence 合法 | 非空保格式文本，null 边界见 2.1 | 人工登记/文本转录 | A |
| target_alignment | enum | C | — | demonstrates, partly_demonstrates, does_not_demonstrate; generation intent only | ALIGN | 生成任务及运行记录，绝非 gold | N |
| target_bloom | enum | O | — | requested generation category, if specified | BLOOM | 生成任务及运行记录，绝非 gold | N |
| demonstrated_bloom | enum | C | — | six labels; blank if no_evidence/uncertain | BLOOM | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| evidence_status | enum | R | — | present, no_evidence, uncertain | present/no_evidence/uncertain | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| alignment_status | enum | C | — | demonstrates, partly_demonstrates, does_not_demonstrate; accepted required | ALIGN | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| answer_evidence | text | C | — | exact excerpt(s) when present; explain absent evidence | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| alignment_rationale | text | C | — | compare demanded and observed process | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| missing_reasoning | text | C | — | required if not fully demonstrates | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| feedback_suggestion | text | C | — | specific actionable English suggestion, required when accepted | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| factual_correctness | enum | O | — | correct, partly_correct, incorrect, not_assessed, uncertain; separate diagnostic, not automatic grade | correct/partly_correct/incorrect/not_assessed/uncertain | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| factual_notes | text | O | — | any factual ambiguity/caution | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| review_status | enum | R | — | same enum as questions.csv | REVIEW | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| exclusion_reason | text | C | — | reason if needs_resolution/excluded | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| guideline_version | str | C | — | used rubric | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| final_reviewer | str | C | — | actual human reviewer | 非空字符串，满足含义约束 | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| reviewed_at | datetime | C | — | actual timestamp | ISO 8601 UTC | 实际人工裁定/审核记录，不由 AI 自动确认 | N |
| final_annotation_id | str | C | FK annotation_log.annotation_id | accepted 必填，指向同实体当前生效的人工最终裁定 | stage=human_final/revision、annotator_role=student、decision=confirmed；见第 5 节 | 人工裁定选择 | N |
| provenance_source_ids | JSON array | R | 各元素 FK source_manifest.source_id | 答案来源与继承的题目/背景来源，不遗漏生成来源 | 非空去重 ID 数组 | 来源血缘核查 | N |

### 3. source_manifest.csv

| 字段 | 类型 | 必填 | 键/引用 | 含义与条件 | 合法值 | 数据来源 | 模型输入 |
|---|---|---|---|---|---|---|---|
| source_id | str | R | PK | PK | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| source_kind | enum | R | — | institutional_assessment, open_textbook, synthetic_generation, other | institutional_assessment/open_textbook/synthetic_generation/other | 人工来源与权限核验 | N |
| institution | str | C | — | institution/publisher if real | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| source_course | str | O | — | original course name/code | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| source_level | enum | R | — | undergraduate, graduate, mixed, unknown, not_applicable | undergraduate/graduate/mixed/unknown/not_applicable | 人工来源与权限核验 | N |
| document_title | str | R | — | source title or generation description | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| author_or_rightsholder | str | C | — | actual identity if known | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| term_year | str | O | — | original course term/year | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| source_url | str | C | — | official direct file URL or durable page; written permissions may use internal reference | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| accessed_on | date | C | — | actual access date | YYYY-MM-DD | 人工来源与权限核验 | N |
| file_sha256 | str | C | — | hash of downloaded source if permitted; blank if no file | sha256，未下载时可空 | 人工来源与权限核验 | N |
| licence | str | R | — | specific licence or unknown/not_applicable | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| licence_url | str | C | — | terms if available | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| permission_evidence_ref | str | C | — | actual licence/permission record and checked date | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| storage_permission | enum | R | — | allowed, conditional, denied, unknown, not_applicable | PERMISSION | 人工来源与权限核验 | N |
| local_research_permission | enum | R | — | same enum, includes local analysis/training | PERMISSION | 人工来源与权限核验 | N |
| external_api_permission | enum | R | — | same enum, check specific service/usage | PERMISSION | 人工来源与权限核验 | N |
| adaptation_permission | enum | R | — | same enum | PERMISSION | 人工来源与权限核验 | N |
| redistribution_permission | enum | R | — | same enum | PERMISSION | 人工来源与权限核验 | N |
| model_distribution_permission | enum | R | — | same enum | PERMISSION | 人工来源与权限核验 | N |
| permission_conditions | text | C | — | attribution, NC/SA, provider conditions etc. | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| permission_checked_on | date | C | — | date of actual item check | YYYY-MM-DD | 人工来源与权限核验 | N |
| permission_status | enum | R | — | candidate, approved_for_defined_use, blocked, rejected | candidate/approved_for_defined_use/blocked/rejected | 人工来源与权限核验 | N |
| permission_reviewer | str | C | — | actual reviewer after gate | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| notes | text | O | — | availability, exclusions, restrictions | 非空字符串，满足含义约束 | 人工来源与权限核验 | N |
| external_api_scope_json | JSON object | C | — | 外部处理获准时必填，具体 provider/service/region/purpose/retention_conditions/evidence_ref | 合法对象，不含密钥，逐服务核准 | 实际权限审查 | N |
| conditions_satisfied | bool | R | — | 针对当前记录定义用途，条件是否有证据证明满足 | true/false，unknown 不得推定 true | 实际权限审查 | N |

### 4. groups.csv

| 字段 | 类型 | 必填 | 键/引用 | 含义与条件 | 合法值 | 数据来源 | 模型输入 |
|---|---|---|---|---|---|---|---|
| group_id | str | R | PK | 泄漏关联组稳定标识 | 非空 ID | 分组审核 | N |
| root_source_id | str | R | FK source_manifest.source_id | 最初发现来源，不替代完整血缘 | 有效来源 ID | 来源登记 | N |
| root_locator | str | R | — | 最初来源定位，不含私密绝对路径 | 非空定位 | 来源登记 | N |
| grouping_reason | text | R | — | 共享题干/父子/近重复等分组依据 | 非空说明，不能只因宽泛 topic 合并 | 人工查重裁定 | N |
| calibration_flag | bool | R | — | 是否校准组 | true/false | 校准记录 | N |
| split | enum | R | — | 全组唯一权威分区 | SPLIT | 冻结划分 | N |
| split_version | str | C | — | 分配后必填，绑定整个数据集的一次划分 | 版本标识 | 划分运行 | N |
| frozen_at | datetime | C | — | 冻结分区时必填 | ISO 8601 UTC | 实际冻结动作 | N |

### 5. annotation_log.csv

| 字段 | 类型 | 必填 | 键/引用 | 含义与条件 | 合法值 | 数据来源 | 模型输入 |
|---|---|---|---|---|---|---|---|
| annotation_id | str | R | PK | 不可复用审核记录 ID | 非空 ID | 记录创建 | N |
| entity_type | enum | R | — | 被标注实体类型 | question/answer | 审核任务 | N |
| entity_id | str | R | 条件 FK questions.question_id 或 answers.answer_id | 按 entity_type 二选一 | 有效实体 ID | 审核任务 | N |
| sequence_no | int | R | UNIQUE(entity_type,entity_id,sequence_no) | 同实体递增顺序，时间戳不能替代 | 正整数 | 追加日志 | N |
| stage | enum | R | — | 记录阶段 | ai_candidate/human_initial/human_final/supervisor_check/revision | 实际动作 | N |
| annotator_id | str | R | — | 匿名角色 ID，身份映射只保留本地 | 非空 ID，非姓名/学号 | 实际操作者 | N |
| annotator_role | enum | R | — | 角色必须与阶段匹配 | ai/student/supervisor | 实际操作者 | N |
| annotation_at | datetime | R | — | 实际操作时间 | ISO 8601 UTC | 记录器 | N |
| rubric_version | str | R | — | 本次使用准则版本 | 非空版本 | 审核配置 | N |
| suggested_bloom | enum | C | — | 本次提出或最终裁定的认知标签 | BLOOM 或有理由的 null | AI 候选/人工判断 | N |
| suggested_alignment | enum | C | — | 仅答案，最终接受时必填 | ALIGN，题目必须空 | AI 候选/人工判断 | N |
| evidence_status | enum | C | — | 答案最终裁定必填 | present/no_evidence/uncertain | 实际判断 | N |
| evidence | text | C | — | 裁定的原文证据，无证据时写明确缺失说明 | 非空说明，引用需校验 | 人工/AI 候选 | N |
| rationale | text | C | — | 人工最终和修订必填；human_initial 用于支持同实体 context_text 为空且 context_status=complete 的自足判定时也必填（见 5.1） | 非空判断理由 | 实际判断 | N |
| uncertainty_notes | text | O | — | 不确定性说明 | 文本或 null | 实际判断 | N |
| prior_annotation_id | str | C | FK annotation_log.annotation_id | revision 必填，指向同实体更早有效记录 | 无环且 sequence_no 更小 | 修订链 | N |
| generation_id | str | C | FK generation_runs.generation_id | AI 候选必填 | purpose=ai_annotation | AI 运行 | N |
| reviewed_annotation_id | str | C | FK annotation_log.annotation_id | supervisor_check 必填，指定抽查对象 | 同实体更早记录 | 实际导师抽查 | N |
| decision | enum | R | — | 本记录结论；只有 confirmed 的人工最终/修订可生效，revised 仅表示尚未确认修订 | proposed/confirmed/disputed/revised | 实际审核 | N |
| notes | text | O | — | 修订原因/抽查范围，不能虚构批准 | 文本或 null | 实际操作者 | N |

### 6. generation_runs.csv

| 字段 | 类型 | 必填 | 键/引用 | 含义与条件 | 合法值 | 数据来源 | 模型输入 |
|---|---|---|---|---|---|---|---|
| generation_id | str | R | PK | 一次内容生成/AI 标注任务，多次尝试属于同任务 | 非空 ID | 任务创建 | N |
| purpose | enum | R | — | 生成目的，不混用实验结果表 | question_generation/question_adaptation/answer_generation/ai_annotation | 任务配置 | N |
| model_provider | str | R | — | 具体服务提供者 | 非空安全名称 | 服务配置 | N |
| model_name_version | str | R | — | 请求的具体模型标识/版本 | 非空，无法锁定快照需说明 | 服务配置 | N |
| resolved_model_version | str | O | — | 响应实际模型标识，未知留空 | 字符串或 null | 服务响应 | N |
| prompt_version | str | R | — | 生成模板版本 | 非空版本 | Prompt 配置 | N |
| prompt_ref | str | R | — | 权限允许的私有安全相对引用 | 不含密钥/受限原文/个人目录 | 模板存储 | N |
| prompt_sha256 | sha256 | R | — | 模板哈希，不把插入的受限样本写日志 | sha256 | 模板计算 | N |
| config_version | str | R | — | 配置版本 | 非空版本 | 配置 | N |
| settings_json | JSON object | R | — | 温度、输出限制、超时等脱敏参数 | 合法对象，无密钥 | 配置快照 | N |
| generated_at | datetime | C | — | 成功输出实际时间 | ISO 8601 UTC，未成功空 | 实际执行 | N |
| started_at | datetime | C | — | 实际执行开始时必填，planned 且未开始时空 | ISO 8601 UTC | 记录器 | N |
| finished_at | datetime | C | — | 终止状态必填 | ISO 8601 UTC | 记录器 | N |
| status | enum | R | — | 任务状态 | planned/running/success/failed/cancelled | 执行器 | N |
| input_refs_json | JSON array | R | 类型化引用实体/版本 | 输入实体引用，生成前可能为空 | 对象含 entity_type/entity_id/dataset_version | 任务输入 | N |
| output_refs_json | JSON array | R | 类型化输出引用 | 输出实体或受保护产物引用 | 成功非空，失败可 [] | 任务输出 | N |
| permission_check_ref | str | C | — | 任何外部请求前必须有用途匹配的权限核查记录 | 有效证据引用，无未知权限 | 权限门禁 | N |
| notes | text | O | — | 局限及失败说明 | 脱敏文本或 null | 实际记录 | N |
| request_ids_json | JSON array | R | — | 各尝试服务请求 ID，本地方法为 [] | 字符串数组，不含凭据 | 服务响应 | N |
| attempts_json | JSON array | R | — | 逐尝试 attempt_no/status/error_code/latency_ms/input_tokens/output_tokens/cost，失败尝试也保留 | 合法对象数组，本地为 [] | 调用适配器 | N |
| input_tokens | int | C | — | 实际可知的全部尝试输入 token 合计，未知可空 | 非负整数，非使用 API 时空 | 服务 usage | N |
| output_tokens | int | C | — | 实际可知的全部尝试输出 token 合计，未知可空 | 非负整数 | 服务 usage | N |
| usage_complete | bool | R | — | API 用量是否完整可核实，本地为 false | true/false | 调用汇总 | N |
| latency_ms | float | C | — | 开始后至最终结果的总耗时，含重试 | 非负，未开始可空 | 本地单调时钟 | N |
| cost_amount | float | C | — | 已知实际或估算费用，未知不写 0 | 非负有限数 | 计费/usage 估算 | N |
| currency | str | C | — | 有成本时必填 | ISO 4217，例如 CNY/USD | 计费配置 | N |
| cost_basis | enum | R | — | 成本含义 | actual/estimated/unknown/not_applicable | 计费记录 | N |
| pricing_version | str | C | — | 估算时必填，记录单价日期/依据 | 安全配置引用 | 计价配置 | N |
| error_code | str | C | — | failed 必填，不能含原文或凭据 | 脱敏错误枚举/代码 | 错误处理 | N |
| error_message_safe | text | O | — | 可公开级别错误摘要，不保存原请求 | 脱敏文本或 null | 错误处理 | N |

### 7. topic_registry.csv

| 字段 | 类型 | 必填 | 键/引用 | 含义与条件 | 合法值 | 数据来源 | 模型输入 |
|---|---|---|---|---|---|---|---|
| course_code | enum | R | 复合 PK 第 1 列 | 课程代码 | DSA/COA/OS/CN，DB 仅备用启用后 | 人工课程设计 | N |
| topic_code | str | R | 复合 PK 第 2 列 | 课程内稳定 topic 代码 | 受控非空字符串 | 人工 topic 登记 | N |
| topic_name | str | R | — | 英文 topic 名称 | 非空字符串 | 人工 topic 登记 | N |
| version | str | R | — | 本数据快照 topic 注册表版本，表内一致 | 非空版本 | 注册表发布 | N |

### 8. experiment_runs.csv

| 字段 | 类型 | 必填 | 键/引用 | 含义与条件 | 合法值 | 数据来源 | 模型输入 |
|---|---|---|---|---|---|---|---|
| run_id | str | R | PK | 一个 task/method/config/cohort 的运行，重跑使用新 ID | 非空 ID | 运行创建 | N |
| comparison_id | str | R | — | 同一次横向比较的共同 ID | 非空 ID | 实验计划 | N |
| task | enum | R | — | 主实验或独立答案分类组件任务，见 6.1 | question_classification/independent_answer_classification/answer_analysis | 实验计划 | N |
| method | enum | R | — | 四分类或两答案方法 | verb_rule/tfidf_svm/qwen_zero_shot/qwen_few_shot/independent_label_match/question_conditioned_qwen | 实验配置 | N |
| model_provider | str | R | — | 本地执行或实际 API 服务提供者 | local 或具体 provider 标识 | 运行配置 | N |
| model_name | str | R | — | 规则集或实际模型名称 | 非空标识 | 模型配置 | N |
| model_version | str | R | — | 规则版本、训练产物版本或请求模型版本 | 非空版本 | 模型配置 | N |
| resolved_model_version | str | O | — | 实际返回模型版本，未知明确空 | 字符串或 null | 响应 | N |
| model_artifact_ref | str | C | — | 本地模型相对路径 | 安全受保护引用 | 训练产物 | N |
| model_artifact_sha256 | sha256 | C | — | 使用本地模型产物时必填 | sha256 | 产物计算 | N |
| component_versions_json | JSON object | R | — | 基线必含 question_classifier、answer_classifier 两组件的 run_id/method/model_version/config_sha256/input_policy_version/training_task；其余 {} | 合法对象，无组件时 {} | 实际组件 | N |
| prompt_version | str | C | — | Qwen 方法必填 | 非空版本，本地规则/SVM 空 | Prompt 配置 | N |
| prompt_sha256 | sha256 | C | — | Qwen 模板哈希 | sha256 | 模板计算 | N |
| config_version | str | R | — | 实验参数版本 | 非空版本 | 配置 | N |
| config_ref | str | R | — | 脱敏配置快照引用 | 安全相对引用 | 配置保存 | N |
| config_sha256 | sha256 | R | — | 完整脱敏配置哈希 | sha256 | 配置计算 | N |
| code_commit | str | R | — | 实际运行代码 HEAD | 40/64 位 Git hash | 本地 Git 读取 | N |
| working_tree_dirty | bool | R | — | 有未提交代码/配置变化 | true/false | 本地状态 | N |
| code_snapshot_sha256 | sha256 | R | — | 实际源码与配置快照哈希，dirty 时亦可复现 | sha256 | 运行快照 | N |
| environment_ref | str | R | — | 实际 Python/包版本快照引用 | 安全相对引用 | 环境核查 | N |
| dataset_version | str | R | — | 冻结数据版本 | 非空版本 | 数据 manifest | N |
| schema_version | str | R | — | 接口版本 | 0.1.1 | 本接口 | N |
| guideline_version | str | R | — | 评价金标签准则版本 | 非空版本 | 数据 manifest | N |
| split_version | str | R | — | 冻结划分版本 | 非空版本 | groups/manifest | N |
| dataset_manifest_ref | str | R | — | 文件哈希及 lineage 的版本清单 | 安全相对引用 | 数据发布 | N |
| dataset_manifest_sha256 | sha256 | R | — | 数据 manifest 哈希 | sha256 | manifest 计算 | N |
| evaluation_split | enum | R | — | 本次评价分区 | dev/test | 运行计划 | N |
| split_frozen_at | datetime | R | — | 分区冻结实际时间 | 早于本版本调参开始 | 划分记录 | N |
| tuning_started_at | datetime | C | — | 有调参时必填，未调参可空 | ISO 8601 UTC | 开发记录 | N |
| configuration_locked_at | datetime | C | — | test 必填，早于 test 预测 | ISO 8601 UTC | 实际锁定 | N |
| seed | int | C | — | 随机方法必填，不支持随机种子时空并说明 | 整数 | 配置 | N |
| input_policy_version | str | R | — | 各任务固定输入允许字段的版本 | 非空版本 | 输入导出 | N |
| cohort_id | str | R | — | 本次评价的固定样本集合 | 非空 ID | 共同权限导出 | N |
| cohort_ref | str | R | — | 完整实体 ID 清单和输入指纹文件引用 | 安全受保护引用 | 样本冻结 | N |
| cohort_sha256 | sha256 | R | — | 排序 ID 及规范输入指纹哈希 | sha256 | 冻结计算 | N |
| few_shot_question_ids | JSON array | R | 元素 FK questions.question_id | 仅训练集、已审核且用途获准的示例 | few-shot 可非空，其余 [] | 实际选择 | N |
| started_at | datetime | C | — | 实际执行开始时必填，planned 且未开始时空 | ISO 8601 UTC | 执行器 | N |
| finished_at | datetime | C | — | 终止状态必填 | ISO 8601 UTC | 执行器 | N |
| status | enum | R | — | 批次状态 | planned/running/completed/partial/failed/cancelled | 执行器 | N |
| n_expected | int | R | — | 冻结样本数 | 非负整数 | cohort 清单 | N |
| n_success | int | R | — | 成功记录数 | 非负整数 | 逐项汇总 | N |
| n_abstained | int | R | — | 弃权记录数 | 非负整数 | 逐项汇总 | N |
| n_failed | int | R | — | 失败记录数，含未完成任务 | 非负整数 | 逐项汇总 | N |
| metrics_json | JSON object | R | — | 真实计算的指标及分母，不伪造未运行指标 | 运行前 {}，完整格式见第 7 节 | 评价模块 | N |
| metrics_ref | str | O | — | 完整指标文件引用，与 metrics_json 一致 | 安全相对引用或 null | 评价保存 | N |
| notes | text | O | — | 选择偏差、版本漂移及其他局限 | 脱敏文本或 null | 实际记录 | N |
| request_ids_json | JSON array | R | — | 各尝试服务请求 ID，本地方法为 [] | 字符串数组，不含凭据 | 服务响应 | N |
| attempts_json | JSON array | R | — | 逐尝试 attempt_no/status/error_code/latency_ms/input_tokens/output_tokens/cost，失败尝试也保留 | 合法对象数组，本地为 [] | 调用适配器 | N |
| input_tokens | int | C | — | 实际可知的全部尝试输入 token 合计，未知可空 | 非负整数，非使用 API 时空 | 服务 usage | N |
| output_tokens | int | C | — | 实际可知的全部尝试输出 token 合计，未知可空 | 非负整数 | 服务 usage | N |
| usage_complete | bool | R | — | API 用量是否完整可核实，本地为 false | true/false | 调用汇总 | N |
| latency_ms | float | C | — | 开始后至最终结果的总耗时，含重试 | 非负，未开始可空 | 本地单调时钟 | N |
| cost_amount | float | C | — | 已知实际或估算费用，未知不写 0 | 非负有限数 | 计费/usage 估算 | N |
| currency | str | C | — | 有成本时必填 | ISO 4217，例如 CNY/USD | 计费配置 | N |
| cost_basis | enum | R | — | 成本含义 | actual/estimated/unknown/not_applicable | 计费记录 | N |
| pricing_version | str | C | — | 估算时必填，记录单价日期/依据 | 安全配置引用 | 计价配置 | N |
| error_code | str | C | — | failed 必填，不能含原文或凭据 | 脱敏错误枚举/代码 | 错误处理 | N |
| error_message_safe | text | O | — | 可公开级别错误摘要，不保存原请求 | 脱敏文本或 null | 错误处理 | N |

### 9. predictions.csv

| 字段 | 类型 | 必填 | 键/引用 | 含义与条件 | 合法值 | 数据来源 | 模型输入 |
|---|---|---|---|---|---|---|---|
| run_id | str | R | 复合 PK/FK experiment_runs.run_id | 归属运行 | 有效运行 ID | 实验执行 | N |
| input_sha256 | sha256 | R | — | 实际规范输入指纹，必须匹配 cohort | sha256 | 模型输入导出 | N |
| status | enum | R | — | 逐项结果 | OUTCOME | 实际预测 | N |
| abstention_reason | str | C | — | abstained 必填 | no_rule_match/insufficient_context/no_evidence/uncertain/other | 实际预测 | N |
| confidence | float | C | — | 本行预测认知类的概率摘要，不是匹配概率；条件见 6.2 | 有限数 [0,1]；与 confidence_kind 互锁 | 方法输出 | N |
| confidence_kind | enum | R | — | 概率来源；Qwen 自报数字不得作为此来源 | none/calibrated_probability/model_probability | 方法配置 | N |
| scores_json | JSON object | C | — | 本行认知类别得分向量，类型与 score_type 一致；见 6.2 | 六个 BLOOM 键的有限数对象，条件为空时 null | 方法输出 | N |
| score_type | enum | R | — | 得分语义，不可跨类型/方法直接比较 | none/rule_score/svm_margin/probability | 方法配置 | N |
| evidence_json | JSON array | R | — | 证据对象含 field/start/end/quote，Unicode 码点左闭右开 | 合法数组，无证据为 [] | 模型输出并校验 | N |
| explanation | text | O | — | 英文分类理由，不等于忠实性保证 | 文本或 null | 方法输出 | N |
| explanation_type | enum | R | — | 解释性质 | none/rule_match/feature_contribution/generated | 方法输出 | N |
| question_id | str | R | 复合 PK/FK questions.question_id | 每运行每题恰一行 | cohort 内有效题 ID | 冻结清单 | N |
| group_id | str | R | FK groups.group_id | 物化关联组，只读，必须等于题目 join | 有效组 ID | 关联计算 | N |
| predicted_bloom | enum | C | — | success 必填，abstained/failed 必须空 | BLOOM | 模型预测 | N |
| gold_bloom | enum | R | — | 预测完成后评价器关联的人工金标签 | BLOOM，禁止进入模型 | 人工标签快照 | N |
| predicted_at | datetime | R | — | 逐题结果/失败落盘时间 | ISO 8601 UTC | 执行器 | N |
| request_ids_json | JSON array | R | — | 各尝试服务请求 ID，本地方法为 [] | 字符串数组，不含凭据 | 服务响应 | N |
| attempts_json | JSON array | R | — | 逐尝试 attempt_no/status/error_code/latency_ms/input_tokens/output_tokens/cost，失败尝试也保留 | 合法对象数组，本地为 [] | 调用适配器 | N |
| input_tokens | int | C | — | 实际可知的全部尝试输入 token 合计，未知可空 | 非负整数，非使用 API 时空 | 服务 usage | N |
| output_tokens | int | C | — | 实际可知的全部尝试输出 token 合计，未知可空 | 非负整数 | 服务 usage | N |
| usage_complete | bool | R | — | API 用量是否完整可核实，本地为 false | true/false | 调用汇总 | N |
| latency_ms | float | C | — | 开始后至最终结果的总耗时，含重试 | 非负，未开始可空 | 本地单调时钟 | N |
| cost_amount | float | C | — | 已知实际或估算费用，未知不写 0 | 非负有限数 | 计费/usage 估算 | N |
| currency | str | C | — | 有成本时必填 | ISO 4217，例如 CNY/USD | 计费配置 | N |
| cost_basis | enum | R | — | 成本含义 | actual/estimated/unknown/not_applicable | 计费记录 | N |
| pricing_version | str | C | — | 估算时必填，记录单价日期/依据 | 安全配置引用 | 计价配置 | N |
| error_code | str | C | — | failed 必填，不能含原文或凭据 | 脱敏错误枚举/代码 | 错误处理 | N |
| error_message_safe | text | O | — | 可公开级别错误摘要，不保存原请求 | 脱敏文本或 null | 错误处理 | N |

### 10. answer_predictions.csv

| 字段 | 类型 | 必填 | 键/引用 | 含义与条件 | 合法值 | 数据来源 | 模型输入 |
|---|---|---|---|---|---|---|---|
| run_id | str | R | 复合 PK/FK experiment_runs.run_id | 归属运行 | 有效运行 ID | 实验执行 | N |
| input_sha256 | sha256 | R | — | 实际规范输入指纹，必须匹配 cohort | sha256 | 模型输入导出 | N |
| status | enum | R | — | 逐项结果 | OUTCOME | 实际预测 | N |
| abstention_reason | str | C | — | abstained 必填 | no_rule_match/insufficient_context/no_evidence/uncertain/other | 实际预测 | N |
| confidence | float | C | — | 本行预测认知类的概率摘要，不是匹配概率；条件见 6.2 | 有限数 [0,1]；与 confidence_kind 互锁 | 方法输出 | N |
| confidence_kind | enum | R | — | 概率来源；Qwen 自报数字不得作为此来源 | none/calibrated_probability/model_probability | 方法配置 | N |
| scores_json | JSON object | C | — | 本行认知类别得分向量，类型与 score_type 一致；见 6.2 | 六个 BLOOM 键的有限数对象，条件为空时 null | 方法输出 | N |
| score_type | enum | R | — | 得分语义，不可跨类型/方法直接比较 | none/rule_score/svm_margin/probability | 方法配置 | N |
| evidence_json | JSON array | R | — | 证据对象含 field/start/end/quote，Unicode 码点左闭右开 | 合法数组，无证据为 [] | 模型输出并校验 | N |
| explanation | text | O | — | 英文分类理由，不等于忠实性保证 | 文本或 null | 方法输出 | N |
| explanation_type | enum | R | — | 解释性质 | none/rule_match/feature_contribution/generated | 方法输出 | N |
| answer_id | str | R | 复合 PK/FK answers.answer_id | 每运行每答案恰一行 | cohort 内有效答案 ID | 冻结清单 | N |
| question_id | str | R | FK questions.question_id | 必须等于 answers.question_id | 有效题 ID | 关联计算 | N |
| group_id | str | R | FK groups.group_id | 由 parent question 关联，不得手工指定 | 有效组 ID | 关联计算 | N |
| predicted_demonstrated_bloom | enum | C | — | 独立答案侧成功且 present 时填；基线逐值复制，不从题目类推断；见 6.1 | BLOOM；空值仅按 2.1/6.1 判定 | 答案分析 | N |
| predicted_evidence_status | enum | C | — | 独立答案组件或条件分析成功时填；基线复制成功答案侧，即使题目侧失败也可保留；见 6.1 | present/no_evidence/uncertain | 答案分析 | N |
| alignment_supported | bool | R | — | 独立答案组件和标签基线 false，条件 Qwen true | true/false | 方法契约 | N |
| predicted_alignment | enum | C | — | 仅条件分析 success 且 alignment_decision_status=evaluated 时填 | ALIGN，基线/failed/abstained 必须空 | 条件答案分析 | N |
| alignment_decision_status | enum | R | — | 区分不支持、无法判断与已判断 | evaluated/not_supported/abstained/failed | 方法结果 | N |
| label_match | enum | C | — | 仅 independent_label_match 必填，单侧弃权/失败为 undetermined | equal/different/undetermined；组件及条件方法必须空 | 独立分类标签比较 | N |
| question_predicted_bloom | enum | C | — | 仅基线且题目侧 success 时复制；组件/条件行必须空 | BLOOM 或分类弃权时 null | 运行时题目分类 | N |
| question_prediction_ref | JSON object | C | FK predictions.(run_id,question_id) | 仅 independent_label_match 必填，指向题目侧最终预测行 | 对象仅含 run_id、question_id；数据/分区/输入须一致，见 6.1 | 组件运行 | N |
| independent_answer_prediction_ref | JSON object | C | FK answer_predictions.(run_id,answer_id) | 仅 independent_label_match 必填，指向独立答案分类组件行；禁止自引用或引用其他基线行 | 对象仅含 run_id、answer_id；引用 run.task=independent_answer_classification | 组件运行 | N |
| gold_demonstrated_bloom | enum | C | — | 人工答案类，no_evidence/uncertain 可空 | BLOOM；空值仅按 2.1/6.1 判定 | 预测后 gold join | N |
| gold_evidence_status | enum | R | — | 人工证据状态 | present/no_evidence/uncertain | 人工标签快照 | N |
| gold_alignment | enum | R | — | 人工三档匹配金标签 | ALIGN | 预测后 gold join | N |
| missing_reasoning_json | JSON array | R | — | 英文缺失认知过程，纯基线为 [] | 字符串数组，无缺失为 [] | 条件分析 | N |
| feedback_suggestion | text | O | — | 有依据的英文改进建议，纯标签基线留空 | 文本或 null，不能自动评分 | 条件分析 | N |
| predicted_at | datetime | R | — | 逐项结果落盘时间 | ISO 8601 UTC | 执行器 | N |
| request_ids_json | JSON array | R | — | 各尝试服务请求 ID，本地方法为 [] | 字符串数组，不含凭据 | 服务响应 | N |
| attempts_json | JSON array | R | — | 逐尝试 attempt_no/status/error_code/latency_ms/input_tokens/output_tokens/cost，失败尝试也保留 | 合法对象数组，本地为 [] | 调用适配器 | N |
| input_tokens | int | C | — | 实际可知的全部尝试输入 token 合计，未知可空 | 非负整数，非使用 API 时空 | 服务 usage | N |
| output_tokens | int | C | — | 实际可知的全部尝试输出 token 合计，未知可空 | 非负整数 | 服务 usage | N |
| usage_complete | bool | R | — | API 用量是否完整可核实，本地为 false | true/false | 调用汇总 | N |
| latency_ms | float | C | — | 开始后至最终结果的总耗时，含重试 | 非负，未开始可空 | 本地单调时钟 | N |
| cost_amount | float | C | — | 已知实际或估算费用，未知不写 0 | 非负有限数 | 计费/usage 估算 | N |
| currency | str | C | — | 有成本时必填 | ISO 4217，例如 CNY/USD | 计费配置 | N |
| cost_basis | enum | R | — | 成本含义 | actual/estimated/unknown/not_applicable | 计费记录 | N |
| pricing_version | str | C | — | 估算时必填，记录单价日期/依据 | 安全配置引用 | 计价配置 | N |
| error_code | str | C | — | failed 必填，不能含原文或凭据 | 脱敏错误枚举/代码 | 错误处理 | N |
| error_message_safe | text | O | — | 可公开级别错误摘要，不保存原请求 | 脱敏文本或 null | 错误处理 | N |

## 4. 关系与模型输入边界

source_manifest → questions → answers；groups → questions（答案经题目继承组与分区）；topic_registry 的 (course_code,topic_code) → questions。generation_runs → 生成题目/答案/AI 标注。annotation_log 按 entity_type 指向题或答案，主表 final_annotation_id 回指实际人工裁定。experiment_runs → predictions/answer_predictions，预测表回指本版本题目/答案。跨运行题目预测引用必须解析为明确的 run_id + question_id。

这些 FK 均在同一个不可变 dataset_version 内解析；实验记录通过运行的 dataset_version 解析。annotation_log 与主表的互相引用采用批次整体校验，不要求按 CSV 文件导入顺序存在。generation 的 input/output_refs 是类型化引用，不得悬空或形成自我依赖。

模型输入允许字段仅为：

| 任务 | 允许文本 | 明确禁止 |
|---|---|---|
| 四种题目分类 | questions.question_text + 必要 context_text | answer_text、gold/target、审核理由、来源、topic、难度等所有其他字段 |
| 独立答案分类 | answers.answer_text | question/context、题目标签、gold/target、审核元数据 |
| 条件 Qwen 答案分析 | question_text + context_text + answer_text | 人工题目/答案标签、人工匹配、标准答案、人工证据与建议 |
| 标签匹配控制器 | 运行时题目预测和独立答案预测 | 人工 gold 不作为比较输入，不向分类器追加预测标签特征 |

course_code 在 v0.1.1 默认不输入。如后续开展课程背景消融，必须新 input_policy_version、统一四种方法及 cohort，不可只给 Qwen 增加背景。标识、分区和权限字段供控制器使用，永不进入 Prompt/特征。训练监督器可读取 train 的 final_bloom 作为训练 y；这不是推理输入，也不允许进入训练 X。Few-shot 是唯一有意提供标签的提示示例例外：题目分类仅 train 已审核题目的文本与 final_bloom，独立答案分类仅 train 已审核答案的 answer_text 与 demonstrated_bloom，不含当前 dev/test gold。目标样本和示例必须分开构造，记录示例 ID。

## 5. 数据质量与接受状态的强制规则

1. 主键非空唯一，复合主键整体唯一，所有 FK 存在。topic_registry 每个数据快照只含一个 registry version；不同版本由 dataset manifest 区分。ID 不携带学号、姓名或个人路径。
2. 同实体 annotation sequence_no 严格递增；revision 指向前序同实体记录且无环。final_annotation_id 必须与本行 entity_type/entity_id 相同，指向当前生效且 decision=confirmed 的 human_final/revision，annotator_role 必须为 student。当前生效定义为该实体所有已确认人工最终/修订中 sequence_no 最大者；其后 AI 候选、人工初判、未确认修订、导师抽查均不能直接替换该指针。如后续 disputed 表示 gold 已有未解决争议，主表须转 needs_resolution 并清空最终字段和指针，保留日志供追溯。未确认的普通 proposed 修订不自动撤销既有 gold；只有实际争议事件阻断接受。争议之后只有更晚的同实体 stage=revision、decision=confirmed 且 rationale 明确解决该争议的记录才可恢复 accepted；旧 confirmed 记录不能自动重新生效。若并行最终修订分叉或有未解决冲突，拒绝仅按最大序号恢复指针，先人工消解并追加确认记录。最终主表的标签、guideline_version、final_reviewer、reviewed_at 必须分别匹配所指记录的标签、rubric_version、annotator_id、annotation_at。新修订确认时追加 stage=revision、decision=confirmed，更新指针；decision=revised 本身不使修订生效。human_final/revision 仅 student，supervisor_check 仅真实 supervisor，ai_candidate 仅 ai。导师发现问题后由学生追加 revision，不自动变更 gold。
3. questions accepted 要求 context_status=complete、非空题目文本、可裁定 final_bloom、证据、理由、准则、实际 reviewer/time 和 final_annotation_id。needs_resolution/excluded 必须有 exclusion_reason；pending 不可进入实验。ambiguity_flag 或不足背景须有 ambiguity_notes，未解决认知歧义不得 accepted。secondary_blooms 不能用作多标签 gold。
4. 派生/翻译题必须有 parent_question_id、编辑说明和完整 lineage，同组且父链无环。独立真实原题不填 parent。独立生成必须有 generation_id 和 target_bloom，但目标从不等于人工最终标签。AI 改编必须可追溯生成记录，人工改编记录操作者但不伪造生成任务。所有改动保留原文定位。
5. answers accepted 只允许关联 accepted 题目，人工 ALIGN、理由、准则、reviewer/time、final_annotation_id 和证据说明必填。present 必须有 demonstrated_bloom 及可验证原文证据；no_evidence 必须空认知标签并明确原因；uncertain 不强行填类，保留不确定说明。空 answer_text 只允许 no_evidence。三档匹配无法裁定时保持 needs_resolution，不作金标签导出。非完全体现必须有 missing_reasoning；完全体现允许空。accepted 的英文建议需有依据，完全体现可写维持/巩固该认知过程的建议，不虚构缺失。
6. annotation_log 最终答案证据状态和认知/匹配标签须与主表相符，纯基线预测绝不回写人工主表。事实正确性为独立可选诊断，不从 Bloom 或 ALIGN 推断，不自动评分。
7. 原文精确重复先标准化排版空白检查，保留数字、否定、代码结构。近重复通过候选检测加人工复核，不因 topic 相同强行合并。跨源、跨年、共享题干、父子和答案关联形成传递闭包后再划分。
8. groups.split 是唯一可编辑分区，questions/answers 不冗余保存 split。所有子题、改写题及答案继承同组。校准组只能 train/unassigned。所有非 authentic_en 题只能 train；dev/test 题须 authentic_en。测试答案可按锁定方案为合成对比答案，必须明确来源，不冒充真实学生答案，不能与“训练题增强禁止进入 test”混为一谈。
9. 先完成审核、查重、组分区及 roster/hash 冻结，再拟合/调参。冻结前不得先看实验表现选测试题。新发现跨分区关联阻断导出，记录影响并正式升版，不能静默换测试集。TF-IDF 及任何学习型预处理只 fit train；few-shot 只用 train。test 在配置锁定后按正式研究安排评价，不能用于 Prompt/模型选择。
10. 权限按具体操作检查：存储、本地训练、外部处理、改编、发布、模型分发分别判断。unknown/denied 阻断对应操作；conditional 必须满足有证据的具体条件。not_applicable 不能用来绕过实际会执行的外部处理/改编。approved_for_defined_use 不是全用途许可。
11. 外部 Qwen 请求检查题目、背景、答案及所有祖先来源的 provenance_source_ids；external_api_scope_json 必须覆盖当前 provider/service/region/purpose/处理条款。权限门禁读取值但不发送这些元数据，不将审核通过推断为再分发许可。
12. 四种题目分类使用完全相同的共同获准样本集合、输入策略和规范文本。API 不获准材料不向 Qwen 发送，也不能混入横向比较的某一个方法；另设 local-only cohort 单独报告。答案方法同样使用相同 pair roster，但 unsupported 输出不能伪装为可比 ALIGN 预测。

### 5.1 context_status=complete 与空背景

complete 仅表示完成本题所需的全部信息已包含在 question_text 与可选 context_text 中，不表示一定有额外背景。允许 context_text=null 且 complete 的充分条件是：人工按对应准则核对了来源上下文，确认题目本身可独立作答，question_text 已包含所有必要文本、代码、单位、表格或公式；不存在未提供的共享题干、图表、附录或影响判断的课程前提依赖。该判断及“无需额外背景”的依据记录在 annotation_rationale 和所指人工最终日志 rationale 中。

如果只是尚未提取背景或不知道是否需要背景，必须 insufficient/uncertain，不得因字段为空直接写 complete。背景非空也不能自动认定 complete。包含无法文本化的必需视觉信息、缺失共享情境时不得 accepted；保留 needs_resolution 或 excluded。本规则不授权补写原题事实。尚未 accepted 时如人工已核实题目自足，可记录 complete，但必须已有同实体 human_initial 日志的 rationale 说明无需额外背景；没有实际核查依据时保持 uncertain。只有通用课程常识不等于缺少必须提供的题干信息，是否自足须按同版准则核实，不从预测类别反推。

## 6. 预测状态、记录与费用

每个冻结 roster 样本必须产生恰一条最终预测行；重试只记录在 attempts_json，不追加重复样本行。运行中计数可未齐，完成后 n_success+n_abstained+n_failed=n_expected；取消/中断后将未完成样本以 failed/cancelled 或 not_attempted 错误代码补齐，保留事实。completed 表示全部 success；含弃权/失败为 partial；整批无法运行为 failed。

题目 success 才能填 predicted_bloom。输入缺失或网络/解析错误归 failed，不是认知类。规则无命中可 abstained。confidence/score 的空值与方法边界见 6.2；禁止将 Qwen 自报置信度当作概率。

答案纯标签基线 alignment_supported=false，predicted_alignment=null，alignment_decision_status=not_supported。题目侧使用记录过的题目预测，答案侧仅看答案文本独立分类；两者有类才输出 equal/different，否则 undetermined。认知类按固定类别顺序排列不意味着可用高低关系推断 ALIGN。基线 missing_reasoning_json=[]、feedback_suggestion=null；不得自动编造文本证据或缺失过程。

条件 Qwen 无证据时可以成功识别 no_evidence、认知标签为空并按证据判断 ALIGN；确实无法裁定则 abstained，不能强制三档。方法支持 ALIGN 但弃权时 alignment_decision_status=abstained。API 的 invalid JSON/非法枚举/无效证据不得当成功输出。原始响应如确需保留，仅存于获准私有产物，不写公开 CSV。

evidence_json 每个引用必须在对应规范输入的指定字段/区间逐字匹配，不能引用隐藏 gold 理由；允许无证据数组为空但须有 explanation 说明。对于纯基线的 independent 答案解释不得声称看到了题目条件。

token/cost 未知留空，并设 usage_complete=false；非 API 方法 token/cost 空、cost_basis=not_applicable，不伪造零费用。总用量是全部尝试的可知合计，未知尝试使总量不完整。费用单位/单价版本/估算与实际分开。组件 run 仅汇总自己的调用及失败尝试；父标签匹配 run 按 6.1 不重复填组件用量，comparison 汇总通过引用按服务请求去重，引用的既有题目预测不再次计费；单次任务延迟包含退避，总运行延迟不能简单假定等于并行样本延迟之和。错误仅记录安全代码和摘要，不记录密钥、完整请求、个人信息。

### 6.1 independent_label_match 的完整执行契约

1. 冻结一个共同答案 pair cohort，答案均通过 question_id 关联题目。题目侧 roster 是该 pair cohort 的去重 question_id 集合；独立答案侧 roster 是全部 answer_id。两组件和父运行共享 dataset_version、split_version、evaluation_split 及父 pair roster，分别保留各自实际输入策略和输入指纹。不要强求不同任务的 input_sha256 相等，须与各自白名单规范输入一致。
2. 学生在开发集选定并锁定题目分类器、独立答案分类器；方法可从已有分类引擎选取，具体选择本轮不替学生确定。题目分类器只接收 question_text/context_text；答案分类器只接收 answer_text，不接收题目、题目预测或任何 gold。两组件版本可以不同，但必须在父运行 component_versions_json 明确记录。使用题目训练的模型直接分类答案时记录 training_task=question_classification 和任务迁移局限；使用答案训练模型时仅允许 train 答案的人工 demonstrated_bloom 作 y，预处理只 fit train。Few-shot 答案示例也只能来自 train 已审核答案，白名单仅为答案文本与认知标签；配置中的示例 answer_id 清单写入 config_ref 快照，不误写 few_shot_question_ids。
3. 题目组件以 experiment_runs.task=question_classification 创建运行并写 predictions；答案组件以 task=independent_answer_classification、method=所选分类引擎创建运行并写 answer_predictions。组件 task 的 run.method 仅允许 verb_rule/tfidf_svm/qwen_zero_shot/qwen_few_shot；顶层 answer_analysis 的 method 仅允许 independent_label_match/question_conditioned_qwen。独立答案组件 alignment_supported=false、alignment_decision_status=not_supported、label_match/predicted_alignment/question_prediction_ref/independent_answer_prediction_ref/question_predicted_bloom 全为空，missing_reasoning_json=[]、feedback_suggestion=null；绝不递归调用基线。复用题目组件预测要求实际输入、版本、配置、题目集合匹配，并记录具体 run_id，禁止临时取另一运行的有利结果。component_versions_json 两项中的 run_id 必须解析为本记录引用的实际组件运行：question_classifier.task=question_classification，answer_classifier.task=independent_answer_classification。method/model_version/config_sha256/input_policy_version 必须逐值匹配所引用 experiment_runs 行；training_task 在配置快照有对应真实训练记录，纯规则可为 not_applicable。父运行应记录组合器名称和版本，不能以某一组件版本冒充整体版本。
4. 父运行 task=answer_analysis、method=independent_label_match。每个 answer_id 写一行：question_prediction_ref={run_id,question_id}、independent_answer_prediction_ref={run_id,answer_id} 均必填，逐字段对应本行 question_id/answer_id；两引用指向组件最终落盘行，不允许自引用、错实体、跨版本或环。若组件未执行也要为 roster 产生 failed/not_attempted 记录，然后才形成父行，不以空引用掩盖失败。
5. 父行 question_predicted_bloom 只在题目侧 success 时复制；predicted_demonstrated_bloom/predicted_evidence_status 从答案侧实际结果逐值复制，允许题目侧失败时仍保留已成功的答案侧类别。任一侧 failed（优先级最高）→ 父 status=failed、label_match=undetermined、error_code=component_failed；否则任一侧 abstained 或答案侧 no_evidence/uncertain 没有类别 → 父 status=abstained、label_match=undetermined、abstention_reason=other/no_evidence/uncertain 等真实原因；两侧均 success 且都有 BLOOM → 父 status=success，类相同为 equal，否则 different。对子组件的部分成功保留引用，不能篡改子组件状态；复制的答案类别仍可纳入独立答案类评价，但须报告父任务失败与组件类预测成功的不同分母。
6. 所有父基线行 alignment_supported=false、alignment_decision_status=not_supported、predicted_alignment=null，不因高低类别或 equal/different 推导 ALIGN。missing_reasoning_json=[]、feedback_suggestion=null。答案组件空/离题时：可识别 no_evidence 则组件 success、类空；不能判断则组件 abstained、类空。普通分类器不能只靠已预测到某类推定答案必有认知证据，需明确并锁定证据状态策略，规则/模型能力不足允许弃权。独立答案组件 metrics 仅评价答案认知类，不评价 ALIGN。
7. 父行 confidence/scores_json 必须空、confidence_kind/score_type=none，不聚合两个类别分数冒充“匹配概率”。父行 evidence_json=[]、explanation 可写安全比较摘要，但不生成条件化认知反馈。组件的概率、证据、延迟和用量通过引用查询；父本身无新 API 调用则 attempts/request_ids=[]、token/cost 空，组件计费保留在组件运行。comparison 汇总按请求去重，不将组件和父运行重复相加。

### 6.2 confidence 与 scores 的互锁

下列规则适用于 predictions 及独立答案组件/条件答案输出的认知类别，绝不表示 ALIGN 或“答案正确概率”。父标签匹配行统一按 6.1 置空。

| 场景 | confidence / confidence_kind | scores_json / score_type |
|---|---|---|
| 没有可用概率或得分 | null / none | null / none |
| 规则原始得分 | null / none | 六类有限命中分数对象 / rule_score |
| 未校准 Linear SVM | null / none | 六类原始 decision margin 对象 / svm_margin |
| 有明确概率语义的分类模型 | 已预测类对应概率 / model_probability | 六类概率对象 / probability |
| 训练内部校准的分类模型 | 已预测类对应概率 / calibrated_probability | 六类校准概率对象 / probability |
| Qwen zero/few-shot 或条件答案分析（本版） | null / none | null / none |

confidence_kind=none 当且仅当 confidence=null。score_type=none 当且仅当 scores_json=null；不允许用 {} 代替该空值。非 none 得分对象必须恰有固定六类键、数值有限；rule_score 非负、margin 可负。probability 各项在 [0,1]，总和在 1±1e-6 内，confidence 与实际预测类的值在 1e-6 内相等。probability 必须伴随 model_probability/calibrated_probability，反之也成立；rule_score/svm_margin 必须 confidence_kind=none。禁止用 margin softmax、规则分数归一化冒充概率。

scores_json 的概率向量仅能来自上述受记录约束的分类接口；原生/校准概率不宣称跨模型已可比，不作为认知匹配程度。模型原生类别概率须为实际分类概率接口并有记录的语义/模型版本，不是模型在文本中声称的数字。校准模型还须在配置记录 calibration_method、训练内部划分或交叉验证、fit_data_version/ref、产物哈希，不能拿 dev/test 拟合校准器。Qwen 自报置信度、token logprob 或解释长度都不等于六类概率，不得写入 confidence 或 scores_json；如出于诊断保留自报值，只能在获准的私有原始响应中标为非概率，不能参与阈值或比较指标。

题目非 success 行与答案没有成功认知类别的行，上述四列强制为 null/none/null/none；证据不足不以高分强行分类。不同类型得分即使同为数值也不能直接比较。

## 7. 实际评价指标的保存契约

metrics_json 是评价器实际输出，不由模型填写。未计算写 {}，不填演示数字。计算失败用 null 指标并在 evaluation_errors 说明，不用 0 冒充结果。

题目分类对象包含 task、label_order（固定 BLOOM 数组）、n_expected、n_success、n_abstained、n_failed、accuracy、macro_f1、per_class（每类 precision/recall/f1/support）、confusion_matrix（6 个真实类行 × 6 个预测类列及第 7 列 no_prediction）、coverage、failure_rate、zero_division_policy、evaluation_errors。accuracy 分母为全部冻结样本；弃权/失败按未正确预测处理，并进入相应真实类 FN，不是第七金标签。macro_f1 固定六类平均，零分母置 0 并报告 support，不静默丢类或丢失败行。成功样本指标如另报，必须命名为 success_only，不与总体指标混用。

答案评价对象分开保存：

- demonstrated_bloom：只在 gold_evidence_status=present 且人工类存在的固定子集评价认知类，保留失败/弃权分母，报告排除 no_evidence/uncertain 的数量及原因。
- alignment：仅 alignment_supported=true 的方法，按独立人工 ALIGN 保存 accuracy、macro_f1、per_class、3×4（含 no_prediction 列）矩阵及覆盖率。纯基线记录 supported=false、指标=null、reason=label_match_only，不伪造三档指标。
- label_match_baseline：记录 equal/different/undetermined 分布、题目侧/答案侧分类覆盖率和局限，不将标签一致当作人工匹配准确率。
- feedback_review：人工评分维度为证据忠实性、缺失认知过程判断、建议可执行性、无依据断言；保存 rubric_version、匿名 reviewer IDs、reviewed_pair_ids、n_reviewed、各维度评分合法范围/汇总及私有逐项评价引用。没有实际审核则 completed=false，不填分数；不称为自动评分或学习效果。
- 按来源/课程/类别记录支持量，答案的同题同组相关性单独说明。任何区间估计按组重采样并记录配置；数据不足不作显著性或泛化夸大。

## 8. 存储、版本与公开边界

新数据建议放在受保护的 data/private/restart/<dataset_version>/，绝不覆盖旧 data/source_manifest.csv。七张数据/追溯表构成不可变数据快照，三张实验表是随后产生的独立运行产物；dataset_manifest.json 的正式结构见 8.1，不把将来实验结果哈希纳入数据 manifest，避免循环依赖。此处仅定义后续产物，不创建文件或数据。实验输出与模型放在被忽略的本地产物目录，是否发布需另审权限。

人名/学号/参与者身份映射、学校原始 Specification、受限题目和答案、私有审核证据、密钥、带凭据 URL、绝对用户目录均不得进入公开接口文档或公开产物。作者/rights holder 的合法归属记录可私有保存，公开引用按许可核准。当前文档只有 schema，不包含实际题目、答案或实验数据。

v0.1.0 → v0.1.1 不是原 CSV 自动兼容升级：新增必填字段、枚举/空值规则和实验表须在正式使用前通过校验。旧设计与证据不覆盖；今后变更升版并记录原因/影响，不能为了匹配结果修改留出集。

### 8.1 dataset_manifest.json 正式结构

这是数据快照的机器可读契约说明，不是本轮创建的 JSON 文件。所有 JSON 字段（包括 O/C）必须存在：O 和未触发的 C 使用显式 null，允许 []/{} 的字段按各自约束填写，不能遗漏键。嵌套对象与数组元素逐层校验，禁止重复 JSON 键。所有路径相对受保护的数据版本根目录，使用 /，拒绝绝对路径、..、符号链接逃逸和带凭据 URL。manifest 所有内容均为控制/审计元数据，禁止进入模型特征或 Prompt。对象只接受下列已声明键；R/O/C 沿用第 2 节，JSON 缺失可空字段统一显式写 null，未知必填信息不能填占位字符串冒充完成。

#### 根对象

| 字段 | 类型 | 必填 | 含义、合法值及来源 |
|---|---|---|---|
| manifest_version | str | R | 本 manifest 结构版本，固定 0.1.1，由接口定义 |
| dataset_version | str | R | 唯一、不可变数据发布 ID，由真实发布记录产生，不复用 |
| schema_version | str | R | 固定 0.1.1 |
| guideline_version | str | R | 数据裁定所用准则版本，来自实际人工记录 |
| topic_registry_version | str | R | 等于 topic_registry 所有行 version |
| status | enum | R | draft/frozen，实际冻结后方可 frozen |
| created_at | datetime | R | manifest 实际创建时间，ISO 8601 UTC |
| created_by | str | R | 匿名实际操作者 ID，不是人名/学号 |
| files | object | R | 恰含七个文件名键及对应 FileEntry，见下文 |
| split | object | R | SplitSpec，实际划分与冻结元数据 |
| authorized_cohorts | array | R | CohortSpec 对象列表，可 []；冻结实验导出需有对应获准 cohort |
| counts | object | R | CountsSpec，从本版实际表重算，不写规划数量 |
| validation | object | R | ValidationSpec，实际检查记录，不伪造通过 |
| lineage | object | R | LineageSpec，保留与前版关系，不导入旧校准材料 |
| notes | text | O | 实际局限说明，不含原题/身份/密钥 |

#### files 与 FileEntry

files 的键恰为 questions.csv、answers.csv、source_manifest.csv、groups.csv、annotation_log.csv、generation_runs.csv、topic_registry.csv。空表只在实际创建数据版本时按必要性处理，仍须有正确表头；本次不创建空表。experiment_runs/predictions/answer_predictions 是以 dataset_version 为外键的运行产物，不能混入此七表哈希集合。生成/审核的新记录会改变数据快照，应发布新 dataset_version，不向冻结快照追加日志。

| FileEntry 字段 | 类型 | 必填 | 含义、合法值及来源 |
|---|---|---|---|
| path | str | R | 对应表的安全相对路径，必须实际存在，七表路径不能相同 |
| sha256 | sha256 | R | 实际文件完整字节哈希，非重新序列化后的近似哈希 |
| row_count | int | R | 实际数据行数，不含表头，非负 |
| columns | array[str] | R | 实际表头有序列表，必须与本版字段字典完全一致且不重复 |
| encoding | str | R | 固定 UTF-8，无 BOM，实际读取验证 |
| newline | str | R | 固定 LF，实际字节验证；引用文本内部换行仍保留 |

#### SplitSpec

| 字段 | 类型 | 必填 | 含义、合法值及来源 |
|---|---|---|---|
| version | str | C | 存在已分配组时必填，与全部已分配 groups.split_version 相同 |
| seed | int | C | 划分使用随机算法时必填，确定性无随机时空并说明 |
| algorithm | str | C | 存在已分配组时必填，实际划分算法/人工规则版本；无已分配组的 draft 必须 null |
| config_ref | str | C | 存在已分配组时必填，划分参数及实际人工例外的安全相对引用；否则 null |
| config_sha256 | sha256 | C | config_ref 非 null 时必填且匹配实际字节，否则必须 null |
| frozen_at | datetime | C | status=frozen 时必填，与全部已分配组 frozen_at 一致，未冻结必须空 |
| group_roster_ref | str | C | 存在已分配组时必填，安全相对引用，内容为按 group_id 排序的 group_id/split/split_version 清单 |
| group_roster_sha256 | sha256 | C | 有 roster 时必填，实际文件字节哈希 |

unassigned 草稿组可保留在冻结数据包中，但不得进入训练/评价导出；已分配组的冻结时间必须存在且统一。status=frozen 要求 split.version、冻结配置与 roster 可验证，且至少一个可用实验 cohort；不根据计划比例强制补数据。

#### CohortSpec（每个 authorized_cohorts 元素）

| 字段 | 类型 | 必填 | 含义、合法值及来源 |
|---|---|---|---|
| cohort_id | str | R | manifest 内唯一 ID，来自实际样本选择 |
| entity_type | enum | R | question/answer，答案 roster 同时包含 question_id |
| split | enum | R | train/dev/test，同一 cohort 只对应一个分区 |
| purpose | enum | R | training/question_classification/independent_answer_classification/answer_analysis，声明实际用途 |
| input_policy_version | str | R | 实际导出白名单和规范化规则版本 |
| roster_ref | str | R | 安全相对引用：有序实体 ID、对应规范输入的 SHA-256，不包含标签或原文 |
| roster_file_sha256 | sha256 | R | roster 文件实际字节哈希 |
| cohort_sha256 | sha256 | R | 排序规范 roster 的内容哈希，规则见下文 |
| entity_count | int | R | roster 实体数，非负，不允许重复 ID |
| allowed_operations | array[str] | R | 非空、去重，local_research/external_api；不是再分发许可 |
| external_services | array[object] | R | 无外部许可时 []；每对象恰有 provider/service/region/purpose，均非空字符串 |
| permission_evidence_refs | array[str] | R | 非空实际权限审核记录安全引用，覆盖所有 lineage 和当前用途 |
| permission_checked_at | datetime | R | 实际审核时间，不能从创建日期推断 |
| permission_reviewer_id | str | R | 实际匿名审核者 ID |
| frozen_at | datetime | C | 根 status=frozen 时必填，等于 split.frozen_at |

roster 的每一行对象恰有 entity_id、question_id、input_sha256；题目 entity_id=question_id，答案 entity_id=answer_id。UTF-8 ID 按 Unicode 字典顺序排序，每行紧凑 JSON、键按字典顺序排列、禁 ASCII 转义、禁 NaN，行末 LF（包括最后一行），对串接字节计算 cohort_sha256。文件格式可直接采用该规范，届时两种哈希相同；若采用其他受控存储形式，必须同时核验文件哈希及规范内容哈希。正文输入指纹按 input_policy_version：固定字段对象的紧凑、键排序、UTF-8 JSON，无首尾正文裁剪，null 与空字符串不混同；答案组件对象仅 answer_text，题目对象仅 question_text/context_text，条件分析对象三字段。不得对不同任务的输入指纹假设相等。

比较两种答案分析的 pair roster/分区必须完全相同；各任务的规范输入不同，cohort_sha256 可不同，比较时验证实体 ID 集合、dataset/split 版本相同并按 comparison_id 关联。题目四方法的输入策略与样本 roster 则必须完全相同，哈希一致。训练/few-shot 的样本权限与其 actual provider/purpose 一并校验，不能只查目标测试样本。

#### CountsSpec

| 字段 | 类型 | 必填 | 含义、合法值及来源 |
|---|---|---|---|
| table_rows | object | R | 恰含七表文件名键，值为非负整数，等于 FileEntry.row_count |
| questions_by_split | object | R | train/dev/test/unassigned 四键，值为非负整数，join groups 后重算 |
| answers_by_split | object | R | 同四键，按 answers→questions→groups 重算 |
| questions_by_label | object | R | 六类键加 unresolved，按实际 final_bloom 统计，unresolved 不是第七 Bloom 类 |
| questions_by_review_status | object | R | REVIEW 四键，值为实际行数 |
| answers_by_review_status | object | R | REVIEW 四键，值为实际行数 |
| questions_by_source_type | object | R | 四个 source_type 键，实际行数 |
| groups_by_split | object | R | 四个分区键，统计实际组数而不是题目数 |

每个计数对象键集固定，零支持也保留键；各组计数之和应等于相应主表行数，所有结果只来自实际数据。

#### ValidationSpec 与 LineageSpec

| 对象.字段 | 类型 | 必填 | 含义、合法值及来源 |
|---|---|---|---|
| validation.status | enum | R | not_run/passed/failed，实际校验结果 |
| validation.checked_at | datetime | C | status!=not_run 时必填，否则空 |
| validation.validator_version | str | C | 实际校验时必填，未实现校验器不得伪造版本 |
| validation.report_ref | str | C | 实际校验时必填，安全相对引用 |
| validation.report_sha256 | sha256 | C | 有报告时必填，实际字节哈希 |
| lineage.previous_dataset_version | str | O | 第一版可空，升级时填写真实前版 |
| lineage.previous_manifest_sha256 | sha256 | C | 有 previous_dataset_version 时必填，否则空 |
| lineage.change_reason | text | R | 实际变更说明，第一版说明初次发布，不能声称尚未完成的工作 |

每个 experiment_runs.cohort_id 必须唯一匹配该 manifest 的 authorized_cohorts 元素，实体类型、用途、split、input_policy_version、cohort_sha256 和实际 roster 必须一致；同一 comparison_id 的组件用途可不同，但 pair/题目映射必须满足 6.1。manifest 的 draft 不授予训练或评价资格，frozen 后任何数据字节或权限配置变动必须重新校验并升版。根 status=frozen 必须 validation.status=passed；重新读取七表、所有引用产物及冻结配置，重算表头/行数/字节哈希/计数/组分区/最终标注指针/权限及模型输入白名单，失败不得冻结。运行的 dataset/schema/guideline/split 版本必须与 manifest 一致，dataset_manifest_sha256 由运行记录对实际 manifest 文件计算，manifest 本身不保存自己的哈希。

防循环：验证报告只引用七表/roster/配置的哈希，不嵌入最终 manifest 哈希；manifest 可引用报告哈希，最后运行再引用 manifest 哈希。历史前版哈希只指向已有快照，不允许循环 lineage。实验三表及其指标由实验运行单独存储，不能修改此 manifest 追补实验结果。权限变更后旧快照保留为历史，操作前还须检查许可是否撤回/过期，不能凭旧授权时间继续外发。

## 9. 本轮实际工作、审查边界和待确认事项

本轮仅建立此文档，未建立数据集、CSV、算法、生成记录或实验结果；未调用 API、安装依赖、启动服务、commit 或 push。遵守本次仅修改接口文档的范围，未修改 PROJECT_STATUS.md，状态说明记录于本节。

待人工确认：课程与 DB 启用条件、真实数据可获得规模和分区比例、标注/导师抽查流程及反馈人工评价量表、来源及逐服务 API 权限、Qwen 模型与预算、实际数据和实验产物存放位置。接口字段可作为冻结候选审查，具体数量、实际批准和数据就绪程度不能从本文件推断。

### 第二轮修订记录（2026-12-02）

本轮仅处理 R/O/C 与 null 一致性、独立标签匹配执行与引用、dataset_manifest 结构、概率/得分边界、当前已确认最终标注指针及空背景 complete 六项。新增独立答案组件 task 和结果引用是解释既有基线所需，不增加第三种答案分析方法。六类、正式范围、课程/规模/比例的待确认性质保持不变。仅更新本接口文档，不生成 CSV/JSON 数据文件，不修改代码、管理文件或 v0.1.0 历史设计；未 commit/push/创建标签。文档级结构检查不代表已有数据校验器或真实数据通过验收。

第二轮复核补充：本次在已有六项修订基础上进一步收紧条件触发逻辑、组件运行逐值引用、草稿 manifest 划分字段空值、JSON 键完整性、争议解除与自足题目人工核查依据。未扩展课程、数据规模或实验方法。
