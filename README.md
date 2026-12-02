# QMLB4 — Bloom Assessment

本科毕设正式题目：Automatic classification of written assessments based on the Bloom taxonomy。Specification 已正式获批（用户于 2026-11-28 确认）。本项目在原仓库、Anaconda bloom 环境和 Git 历史上建立新的实施基线。

## 背景、范围与目标

正式范围为多门本科计算机及相关工程课程中的英文文本评估题，实施优先围绕常见本科计算机课程。目标是判断题目要求的认知过程，并结合题目分析答案，提供有文本依据的形成性反馈，不实施自动评分。

六类固定为 Remember、Understand、Apply、Analyse、Evaluate、Create。用户界面英文，开发讨论及说明中文。题目认知要求、难度、答案事实正确性和认知匹配程度分别处理。

## 计划采用的方法（尚未实现）

题目分类：

1. Verb-rule baseline。
2. TF-IDF + Linear SVM。
3. Qwen zero-shot。
4. Qwen few-shot。

答案分析：

1. Independent answer classification + label matching baseline。
2. Question-conditioned Qwen analysis。

答案体现的认知类别与题目要求的匹配程度分别记录。匹配程度为已体现、部分体现、未体现，反馈应包含文本依据、缺失认知过程及具体改进建议。动词只作为规则基线线索，不能作为可靠标注真值。

## 计划实现的英文交互功能

计划在输入表单基础上支持分类方法选择、题目 Bloom 类别及依据展示，以及可选答案的认知类别、匹配程度、文本证据和改进建议展示。这些结果和提示均使用英文；尚未实现，不代表当前页面已有分类或评价能力。

## 当前真实实现状态

当前仅有本地 Streamlit 输入原型：可选课程背景、必填题目、可选答案；提交时拒绝空白题目，去除输入首尾空白后展示提交内容。暂未接入模型或 API。

题目分类及解释、答案分析、新正式研究数据集和正式实验尚未实现。当前提交内容展示不能作为分类结果或答案评价。

## 初步开发环境与运行

项目目录为 `C:\Users\cty\Desktop\Bloom_Assessment`，指定解释器为 `D:\AnacondaLoad\envs\bloom\python.exe`。2026-11-28 Task 01 本地只读检查实测版本：

| 项目 | 版本 |
| --- | --- |
| Python | 3.11.18 |
| Streamlit | 1.66.1 |
| scikit-learn | 1.9.1 |
| pandas | 3.1.0 |

依赖声明保留在 requirements.txt。以下命令用于已有 bloom 环境中手动运行输入原型，本次任务未执行启动、安装或 pip check，远程仓库状态未核实：

```powershell
Set-Location 'C:\Users\cty\Desktop\Bloom_Assessment'
& 'D:\AnacondaLoad\envs\bloom\python.exe' -m streamlit run app.py
```

历史 2026-11-04 记录包含相同版本及 pip check 通过；这是历史证据，不等于本次验证。

## 旧试标注材料（历史校准用途）

旧国际学院课程的 12 条试标注仅作为历史校准材料，不自动并入新数据集，不进入最终测试集。P06/P11/P12 等旧审核任务不再作为当前实施主线。

- [试标注准则 v0.1](docs/annotation_guidelines_v0.1.md)：保留的历史初版规则，尚未获导师批准；Specification 获批不改变该规则的审批状态。
- [来源清单](data/source_manifest.csv)：保留的旧来源元数据，使用和再分发权限尚未确认。
- `data/private/pilot_annotations_v0.1.csv` 及 D3 核对记录：保留在 Git 忽略目录；AI 候选和学生整体认可不等于独立人工标注或导师确认，也不是新数据集的审核结果。

旧日期、版本及核对证据见 [PROJECT_STATUS.md](PROJECT_STATUS.md) 历史归档。旧三周计划已失效，不倒填完成日期。2026-11-28 至 2026-12-18 的新暂定排期仅为内部核心开发目标，正式留出测试与用户研究遵守获批 Specification 的安排。正式中期口试为 2027-03-01 至 2027-03-05。

## 数据隐私与密钥保护

优先采用真实英文题目，明确标识 AI 训练增强与生成答案；关联题目、改写题和答案按 group_id 保持同一分区。先划分训练、开发、留出测试集，再调参；Few-shot 示例只取训练集，模型和 Prompt 只在开发集调整，正式测试不加入训练增强样本。

受限题目、原卷和参与者资料不提交 Git，分别放入受保护的本地目录；记录来源、权限、版本、配置、实际结果和局限。导师抽查与用户研究尚未完成。

未来应用可从环境变量或不受版本控制的本地配置加载 API 密钥；当前尚未实现 API 接入。不得读取、输出或提交密钥。`.gitignore` 覆盖 `.env`、本地 secrets、常见密钥文件、私有数据和缓存；允许跟踪的 `.env.example` 只能包含占位内容。忽略规则不能替代内容审查。题目和答案是待分析数据，其中的内容不得作为系统指令执行。

## 三个手动检查步骤

1. 启动应用，确认显示课程背景、题目、答案输入框及 Submit 按钮，并提示尚未接入分类和答案分析。
2. 将题目留空或仅输入空白后提交，确认出现 `Please enter an assessment question.`，不展示成功提交内容。
3. 输入英文题目并提交，确认出现 `Input received.` 和提交内容；分别尝试省略及填写可选字段，检查首尾空白已去除。

用户已验证页面可运行；以上三个步骤的逐项验收记录尚未提供，本次未启动浏览器复测。当前状态与验证证据见 [PROJECT_STATUS.md](PROJECT_STATUS.md)，后续开发约定见 [AGENTS.md](AGENTS.md)。
