# 试标注准则 v0.1

日期：2026-11-05（Asia/Shanghai）。这是用于准则校准的初版项目规则，尚未获导师批准，不构成正式金标准或标注准确率证据。中文解释实现，英文题目及界面保留英文。

## 单位与判断依据

标注单位为可独立作答的英文子题，保留必要共享背景。判断完成题目必须展示的主要认知过程，不按动词、难度、分值、答案长度或事实正确性贴标签。

| 类别 | 操作定义 |
| --- | --- |
| Remember | 识别或回忆已学事实、名称、定义和步骤。 |
| Understand | 解释意义、举例、概括、按概念特征分类、一般比较。 |
| Apply | 在给定情境执行或实施已有方法、算法、公式或程序。 |
| Analyse | 分解具体材料，识别组成、结构、关系或原因。 |
| Evaluate | 依据标准检查、权衡并作出有依据的判断。 |
| Create | 组织要素形成满足要求的方案、计划或成果。 |

比较不自动等于 Analyse；优缺点不自动等于 Evaluate；写代码不自动等于 Create；方案建议也可能只是 Understand 或 Apply。动词仅是规则基线线索，不能视为可靠标注真值。

## 判断与拆分流程

1. 确定交付物：题目要求作答者交出什么。
2. 确定必要认知过程：完成交付物必须展示什么过程。
3. 区分主要与辅助过程：不机械选择最高类别。
4. 检查背景是否充分：共享题干、图表、附录及课程预期缺失时保留依赖提示。

可独立回答的复合要求可拆分，但须保留原文映射、共享背景和关联组；需要重新编题才能拆分的，先标记待审核。本轮不拆出新增题目，不自动生成答案。

不确定时主标签留空，保留候选类别和原因。`ambiguous`、`insufficient_context` 是审核状态，不是 Bloom 类别。缺少英文原文的记录不能通过中文摘要或翻译生成所谓英文原题。

## 记录与审核

AI 候选、学生审核、最终标签、导师抽查分开记录；修订须保留修订前后值、原因、日期和准则版本，不覆盖历史判断。本轮文件是初始校准快照，后续修订另留版本或变更记录。

私有试标注 CSV 使用 UTF-8 BOM（utf-8-sig）；列表字段统一为 JSON 数组字符串，空列表为 `[]`，缺失标量使用空单元格。

| 字段 | 含义及本轮约定 |
| --- | --- |
| item_id、source_id、source_page、source_question_id | 唯一记录号、来源号、PDF 页码（从 1 起，不等同于印刷页号）、原题号；来源号关联来源清单。 |
| group_id | 暂按课程、年度、卷别、大题保守分组，后续发现跨题背景依赖时须复核。 |
| question_summary_zh | 用户提供的中文题意摘要，不是英文原文。 |
| question_text、context_text | 本轮均为空；`context_status=original_text_pending`。 |
| context_dependencies | JSON 数组，记录尚待核实的背景依赖，不补写背景内容。 |
| ai_suggested_label、alternative_labels | AI 主候选（可空）及其他候选 JSON 数组；只允许六类名称。 |
| annotation_rationale | 中文候选理由及歧义，不增加原题事实或导师意见。 |
| student_review_status | 本轮均为 `overall_reviewed`，仅代表学生整体认可候选判断及歧义说明，不代表逐题独立标注。 |
| final_label | 本轮均为空，候选意见不得当作最终金标准。 |
| resolution_status | `provisional` 暂定；`ambiguous` 类别歧义；`insufficient_context` 判断依赖缺失背景；`pending_review` 其他待审核；`split_review_pending` 待拆分审核。均不是 Bloom 类别。 |
| context_status、supervisor_review_status | 本轮分别为 `original_text_pending`、`not_checked`。 |
| guideline_version、record_origin | 分别为 `v0.1`、`chatgpt_preannotation`；具体模型版本未知，ai_model_version 留空。 |
| intended_use、dataset_split | `calibration_not_test`，尚未分配 train/dev/test，dataset_split 留空。 |

当前 12 条来自 ChatGPT 预标注；学生整体认可，不是独立人工标注或导师抽查。AI 辅助标注与原 Specification“独立标注”的表述差异尚需向导师说明，未获批准。

## 分组、答案与数据保护

原题、改写题、拆分子题及关联答案按 group_id 分组划分，训练增强不进入留出测试集。少样本示例只用训练集，模型和提示词仅在开发集调整，留出测试集不调参。本批为准则校准材料，不进入最终测试集，也尚未分配训练／开发／测试集。

答案自身的 Bloom 类别与“已体现／部分体现／未体现题目要求”三档认知匹配分别记录；匹配不等于事实正确。空白或无法判断的答案不强行赋 Bloom 类别，形成性反馈须有文本依据。本批尚无答案标注记录。

来源清单 `data/source_manifest.csv` 仅含元数据，可纳入 Git。题目相关记录位于被忽略的 `data/private/pilot_annotations_v0.1.csv`，本轮不纳入 Git。PDF、题目完整文本及本批记录不得写入公开示例。学校网站获取渠道不代表已获项目使用或再分发许可；URL、获取日期、登录限制及权限待确认。

## 理论来源与操作规则边界

Krathwohl (2002), *A Revision of Bloom's Taxonomy: An Overview*. https://doi.org/10.1207/s15430421tip4104_2

类别定义依据该文献的修订版分类框架；拆分、审核状态、记录字段和分组等是本项目操作规则，并非文献直接规定。本轮 DOI 页面访问未成功，未声称读取原文；学生已表示读懂中文文献导读，不能记为精读五篇原文。
