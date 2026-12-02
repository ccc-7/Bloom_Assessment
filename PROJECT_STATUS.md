# QMLB4 项目重启基线

重启及记录日期：2026-11-28（Asia/Shanghai）。正式题目：Automatic classification of written assessments based on the Bloom taxonomy。

## 当前基线与实际进展

- Specification 已正式获批，由用户在 Task 02 确认；正式范围为多门本科计算机及相关工程课程中的英文文本评估题，实施优先围绕常见本科计算机课程。界面英文，开发讨论及说明中文；六类固定为 Remember、Understand、Apply、Analyse、Evaluate、Create。
- 复用原仓库、Anaconda bloom 环境和 Git 历史。项目路径为 `C:\Users\cty\Desktop\Bloom_Assessment`；Task 02 修改前分支为 `main`，HEAD 为 `4855aa5e23dc497a8cc5ea5923e01444ab04cef2`，工作区干净。
- Task 01 本地只读检查已完成；确认指定解释器 `D:\AnacondaLoad\envs\bloom\python.exe` 存在，实际版本为 Python 3.11.18、Streamlit 1.66.1、scikit-learn 1.9.1、pandas 3.1.0。Task 02 沿用这次实测版本，不将其记为再次运行验证。
- Task 01 与 Task 02 均未验证应用运行及 pip check，远程仓库状态未核实。历史页面运行反馈和历史 pip check 通过记录不构成本次验收证据。
- 当前仅实现 Streamlit 输入原型：可选课程背景、必填题目、可选答案、空白检查及提交内容展示。分类、解释、答案分析、新正式数据集和正式实验尚未实现。
- 本地唯一旧标签为附注标签 `v0.0.1`，指向 `bb123a8d75ff398a1f6da5a43afda58959a2d3cb`。旧标签、提交、代码和数据保留，不移动、不覆盖。





## Final Experiment Gate Audit：TF-IDF + SVM 训练绑定（2026-12-02）

- 本轮仅处理 tfidf_svm 训练依赖：修改 bloom/experiments.py 的门禁及 bloom/data.py 的接口说明，新增 tests/test_svm_training_gate.py。未改变冻结接口、CSV 字段、其他方法分支或已有数据。
- 原问题：只有配置主动提供 training_cohort_id 才校验映射，SVM 可在缺少训练依赖时通过。现 tfidf_svm 必须提供可读取配置和已验证的数据包上下文，配置必须有非空字符串 training_cohort_id；缺失、空值、非法类型、未知 ID 均 fail closed。
- question_classification 只能关联 question/train/training cohort；independent_answer_classification 只能关联 answer/train/training cohort，answer_analysis 不作为独立答案分类。引用必须来自当前 manifest 唯一登记的 cohort，包已通过冻结门禁，cohort 冻结时间与 manifest 相同；运行 dataset/schema/guideline/split 版本与该包一致。正式导出原有路径继续重新校验文件、配置哈希、权限和 cohort。
- 其他方法保持原行为：verb_rule、qwen_zero_shot 不强制 training_cohort_id；qwen_few_shot 保留原 few-shot 训练样本及权限检查。如果这些方法主动提供训练依赖，仍执行原有任务映射校验。
- 实际执行 D:\AnacondaLoad\envs\bloom\python.exe -B -m unittest discover -s tests -q：71 项全部通过（5.322 秒），保留原 62 项，新增 9 项测试方法及多组子测试。包含两类 SVM 正确绑定的训练/评价导出、缺失依赖、双向错配、非法 ID、缺上下文、版本/冻结/包内注册异常、answer_analysis 拒绝，以及 Verb Rule 与 Qwen Zero-shot 无训练依赖正例。
- 所有新增数据均为临时合成测试夹具；Qwen Zero-shot 正例只验证本地模板/权限元数据，不调用 API。本轮不执行训练，不证明模型产物实际使用了所声明训练数据；仍需后续训练执行器记录真实训练和产物血缘。未安装依赖、修改正式数据、commit 或 push，等待总控审查。

## Release Gate Bug Fixes（2026-12-02）

- 本轮只修复报告自引用、training cohort/实验任务映射、历史组件运行验证。修改 bloom/release.py、bloom/experiments.py、bloom/data.py，新增 tests/test_gate_bugfixes.py；保留全部已有测试，冻结规范和 CSV 字段不变。
- 根因一：生成报告与检查报告采用的 artifact_hashes 排除规则不统一，报告在较早的证据读取阶段或前版引用阶段进入已检查产物时可能造成自引用/顺序不一致。现统一使用 binding_artifacts，按实际解析路径排除 manifest 和 report（包含路径别名），在全部依赖读取后核对绑定。report 自身仍受 manifest 中 report_sha256 和 snapshots/最终文件变更检查保护。已覆盖正常包、报告别名、预先篡改、检查中篡改及仅重算报告文件哈希却不匹配实际 artifact map 的拒绝测试。
- 根因二：原先将 cohort.purpose 与 run.task 直接比较，并要求所有导出与 run.cohort_id 相同，把训练用途误当成评价任务。现显式映射 training+question→question_classification、training+answer→independent_answer_classification，拒绝错配和 answer_analysis/未定义训练任务。分类运行的 cohort_id/evaluation_split 仍指向 dev/test 评价 cohort；训练输入是独立依赖，由既有 config_ref 配置中的 training_cohort_id 绑定，不把 train 加入冻结的 evaluation_split 枚举。Python 导出接口的 task 参数可显式选择分类任务；未提供时按实体类型推导，仍仅限两种分类任务。
- 根因三：正式导出之前只传 related_runs，无法同时验证已完成历史运行与其逐项预测；仅有 run_id 也不足以证明历史组件完整。现增加 Python 参数 related_predictions、related_answer_predictions，连同 related_runs 一并验证；不增加 CSV 字段。基线依赖须为终止状态，必须带足冻结 roster 的真实逐项状态记录，并通过原有数量、配置字节哈希、版本、cohort、输入指纹、gold join 和组件元数据检查。缺记录/仍 planned 的组件明确拒绝，不把缺失历史当成功。partial/failed/cancelled 只有完整失败/弃权记录才可作为历史证据，其失败不会升级为分类成功。
- 实际执行 D:\AnacondaLoad\envs\bloom\python.exe -B -m unittest discover -s tests -q：62 项通过（3.240 秒），原 51 项加本轮 11 项测试方法（含多组参数化子测试）。新增正式独立标签匹配导出正例、缺历史预测及组件状态/配置/版本/cohort/预测篡改反例；训练映射同时覆盖无 run 的导出及分类运行绑定的训练依赖。
- 能力边界：新参数验证调用者提供的历史运行/预测记录及本地配置、快照的一致性，不从运行 ID 自动查找、重建或补造缺失记录，不证明模型实际执行或记录来源真实性；仍无 API 调用器、训练执行器或自动评分。许可证和人工标注事实仍需真实审核。
- 未改 app.py、requirements.txt、接口文档或旧数据，未安装依赖、调用 API、创建正式数据、commit 或 push。状态记录按实际修复更新，等待总控审查。

## Day 2 Task 01：数据包发布及实验门禁（2026-12-02）

- 增量扩展 bloom/data.py，新增 bloom/release.py、bloom/experiments.py、tests/test_release_gates.py；保留第一版 contracts.py、validation.py 及原 26 项测试。没有更改冻结 v0.1.1 文档、十表字段或旧数据。
- inspect_package 只读检查磁盘数据包，分别返回 csv_valid、core_valid、manifest_valid、frozen。完整流程为安全路径及严格 JSON/CSV 读取 → 十表契约的单表检查（数据包为七张主表）→ 核心外键/人工裁定/分组及生成血缘 → counts/划分配置/group roster/cohort/输入指纹/权限证据 → validation report 绑定 → 冻结条件。实验三表由 validate_experiments 独立关联当前数据包，不加入 manifest 的七表哈希集合。
- 新 manifest 校验严格核对嵌套键/类型、实际七表 counts、文件字节哈希/表头/行数、组名单与划分参数、逐样本输入指纹、cohort 用途/分区/权限范围、证据文件存在且非空、报告数据版本和全部已检查产物哈希。复查验证期间文件变化；frozen 字符串不能单独通过门禁。
- validation_record 返回本地内存审计记录，不写 JSON，也不自动修改 frozen 状态。报告文件的序列化绑定（dataset/schema/validator/time/status/file_hashes/artifact_hashes/errors）是实现产物约定，不增加 CSV 字段，不把报告或 manifest 自身哈希纳入循环依赖。需要前版 lineage 时由调用者提供安全本地引用映射，无法解析或循环则阻断，不推测历史存储路径。
- validate_experiments 校验预测与题目/答案/运行/组/cohort 的对应、实际三类数量与批次状态、时间顺序、版本/配置哈希、few-shot 训练分区、Qwen 权限和禁止自报概率、独立标签基线双组件引用/复制结果/弃权失败传播/不输出 ALIGN/不重复计费，以及共同比较样本。validate_generation 处理本包实体引用、输出反向关联、目的/状态/时间及生成依赖环，未解析的引用拒绝通过。
- 旧 export_input 明确仅供 development_fixture 兼容测试，传正式用途会拒绝。正式使用 export_experiment_inputs：每次重读并验证冻结包，training 只取 train，development 只取 dev；heldout_evaluation 只取 test 且必须提供合法 planned run、锁定配置及其文件哈希。任何返回前再比对产物哈希，拒绝被修改的包。相关组件可通过 related_runs 一并提供，不能绕过其各自 cohort 和权限检查。
- 指定解释器实际执行：D:\AnacondaLoad\envs\bloom\python.exe -B -m unittest discover -s tests -q。最终 51 项测试全部通过（1.197 秒）：原 26 项加新增 25 项。新增覆盖计数错误、cohort 错配、group roster 哈希/内容错误、报告错版本、缺权限证据、CSV 篡改、跨运行孤立引用、运行计数/状态/时间、test 训练/调参拒绝、未冻结导出拒绝，以及正常训练/开发/锁定测试和双组件基线。全部为项目临时目录内程序构造的合成夹具，成功轮次自动清理，不读取旧 12 条试标注。
- 已实现的是机器可核验的结构、关系、文件完整性和用途门禁；尚不能自动确认许可证真实性/是否撤回、人工裁定语义正确、近重复关系是否漏标、真实模型是否按所记配置执行。时间和角色身份仍须实际操作者负责。系统不签署或证明导师批准，不自动选择来源/规模/课程/比例，不替代正式测试和用户研究安排。
- 尚无模型调用器、实验执行器、训练或自动评分；门禁不负责执行/发布实验，也不会自动冻结或写出数据包。正式流程必须走新入口，不能把低层开发辅助函数的结果当发布证明。下一步建议总控审查新入口与本地报告序列化约定，再按授权接入离线基线。
- 未安装依赖、访问网络/API、生成正式数据、修改 app.py/requirements.txt、覆盖历史文件、commit、push 或创建标签。

## Day 1 Task 02：数据契约与验证引擎（2026-12-02）

- 用户已确认 docs/data_interface_v0.1.1.md 为当前开发阶段冻结规范。代码契约固定其字段顺序、类型、R/O/C 标记和文档 SHA-256；本轮未修改该规范及根目录 v0.1.0。
- 新建 bloom/contracts.py、bloom/data.py、bloom/validation.py 和 tests/test_validation.py、tests/test_input_export.py。采用标准库 csv/json/unittest，不安装新依赖；Python 使用指定 bloom 解释器。
- 已实现十表的表头/类型/R 必填/枚举/主键检查，以及七张主数据表的核心条件规则、普通/多态/数组/复合外键、父子同组和循环检查、精确排版归一化重复题跨组检查、当前 confirmed 人工最终标注指针、空背景人工依据与无证据答案检查。
- 三种输入导出只输出冻结规范的文本白名单，拒绝未接受记录、未冻结组、未知/拒绝权限、条件不满足及不匹配的 API provider/service/region/purpose。此模块只构造字典，不调用网络。权限门禁检查已登记血缘来源，不能代替人工确认血缘是否完整或许可是否真实/有效。
- validate_manifest 当前仅提供基本结构、版本、路径约束、七表字节 SHA-256、表头和行数核查；不等于完整发布验收。尚未实现全部嵌套 manifest/cohort/授权证据文件/规范化输入指纹/计数/历史 lineage 的交叉验收，不能据此宣称数据快照可正式冻结。
- 核心验证并非冻结规范的全部语义实现：实验三表的跨运行组件引用、完整状态和 Qwen 置信度上下文约束、生成日志全部输入输出引用、近重复/语义证据判断、争议修订分叉的完整裁定仍需后续实现。当前低层 export_input 不接收 manifest，也未验证共同 cohort/数据包级冻结，不能作为正式批量实验入口。
- 实际运行命令：D:\AnacondaLoad\envs\bloom\python.exe -B -m unittest discover -s tests -v。最终 26 项测试通过（0.094 秒），含规范指纹核对、合成 CSV 往返、哈希损坏/路径逃逸、非法标签、缺字段、重复键、孤立引用、错误裁定、跨分区关系、白名单、权限拒绝及 no_evidence 空答案。所有夹具均程序构造，不读取旧 12 条记录或建立正式数据集。
- 初轮测试暴露数组/多态 FK 和 Windows 临时目录 ACL 问题，均已修复并重跑。测试使用项目 .cache 下的唯一合成临时目录，成功轮次自动清理其自身文件；此前失败轮次可能残留空临时目录，不用于研究数据。
- 未修改 app.py、requirements.txt、现有 CSV 或历史材料，未接入模型/API、训练、安装依赖、启动服务、commit、push 或创建标签。界面仍是旧输入原型；数据工具尚未接入页面。下一步先审查本版覆盖边界，再补齐发布/实验门禁，不将字段或核心关系校验当作完整数据集验证。

## 历史校准材料的边界

旧国际学院课程的 12 条试标注仅作为历史校准材料，不自动并入新数据集，也不进入最终测试集。旧 P06/P11/P12 等审核任务不再作为当前实施主线；其待确认状态没有因项目重启而自动解决。

旧 `data/source_manifest.csv`、`docs/annotation_guidelines_v0.1.md`、私有 CSV、原卷及核对记录均保留。历史来源核对、AI 建议、学生整体认可及旧准则均不能描述为新数据集的审核结果，也不等于独立人工标注或导师确认。Specification 正式获批不意味着旧标注准则获批或旧来源权限获确认。

Task 01 结构核查显示：旧 CSV 为 12 条、32 字段，题目文本 12 条非空，背景文本 11 条非空，背景状态均为 complete_from_source，最终标签和分区均为空。旧来源清单的 URL、获取日期为空，使用及再分发权限未确认；清单中的轮次状态与 D3 记录应按历史时间语境理解，本次未修改来源清单或重新核验原卷。

## 继续采用的技术方案（尚未实现）

题目分类：

1. Verb-rule baseline。
2. TF-IDF + Linear SVM。
3. Qwen zero-shot。
4. Qwen few-shot。

答案分析：

1. Independent answer classification + label matching baseline。
2. Question-conditioned Qwen analysis。

答案体现的认知类别与题目认知要求的匹配程度分别记录，匹配程度为已体现、部分体现、未体现。分析提供文本依据、缺失认知过程及具体改进建议，不实施自动评分。认知要求、难度、事实正确性和认知匹配不得相互替代；无法判断的答案不强行分类。

分类评价继续采用 macro-F1、accuracy、各类别 precision/recall 和混淆矩阵；答案分析的具体评价细则仍待明确。方法选定不代表实现或实验完成。

## 数据与实验约束

- 优先采用真实英文题目；AI 训练增强与生成答案必须明确标识。
- AI 候选标签不得冒充独立人工标注或导师确认标签。
- 关联题目、改写题、拆分子题和答案按 group_id 保持在同一分区。
- 先进行训练、开发、留出测试集划分，再调参；Few-shot 示例仅来自训练集，模型及 Prompt 只在开发集调整。
- 正式测试优先采用真实题目，不加入训练增强样本，不使用留出测试集调参。
- 记录数据来源、权限、版本、配置、实际结果及局限；受限内容保留在合规存储中，不提交仓库。
- 导师抽查与用户研究尚未完成；不编造审核进度、导师意见或实验结果。

## 新暂定排期（内部核心开发目标）

| 时间（Asia/Shanghai） | 暂定目标 |
| --- | --- |
| 2026-11-28 至 2026-12-04 | 项目基线、新数据设计、数据接口、规则基线 |
| 2026-12-05 至 2026-12-11 | SVM、Qwen 分类及答案分析核心实现 |
| 2026-12-12 至 2026-12-18 | 系统集成、开发集实验及核心系统候选版 |

三周计划仅为内部核心开发目标，受数据准备及审核进度约束，表中项目均不表示已经完成。最终留出测试及用户研究遵守获批 Specification 的正式安排，不视为三周计划内已完成工作。正式中期口试日期为 2027-03-01 至 2027-03-05（用户确认）。

## 待确认事项与下一步

新数据来源与权限、规模及类别覆盖、字段与数据接口、独立人工标注和审核流程、具体划分比例、Qwen 版本与运行方式、Prompt 和答案反馈评价细则仍待落实。导师抽查及用户研究尚未完成；正式测试和研究的具体执行细节以获批 Specification 为准，本仓库未据此补写未知日期或批准意见。

下一步先设计新数据字段、group_id 与来源权限记录及验收条件；经后续任务授权后再实施数据接口和规则基线，不沿用旧试标注审核作为默认实施主线。

## Task 02 实际修改与验证

本任务仅更新 AGENTS.md、PROJECT_STATUS.md、README.md、.gitignore，补充重启基线、历史边界、技术方案、内部排期及敏感文件和缓存规则。未修改应用、依赖、旧规范、来源清单或现有数据，未安装依赖、调用 API、启动服务或执行 Git 写入操作。

已检查 git status --short、git diff --stat 及 git diff --check；仅四个授权目标文件修改，无暂存变更。新增敏感文件及缓存规则命中预期路径，.env.example 仍允许跟踪，git ls-files -ci --exclude-standard 无输出，未意外忽略已有跟踪文件。初次差异检查发现文件末尾多余空行，已移除并复查。未进行应用或模型测试。


## Task 03：旧材料整理与公开基线准备（2026-12-02）

- 整理前盘点 54 个文件（排除 .git）：8 个 tracked、45 个 ignored、1 个未忽略未跟踪设计草案。逐文件用途、研究证据判断、Git 状态和建议记录在被忽略的 `data/private/task03_audit_20261202/inventory_before.json`。
- 33 个旧 D3/recheck 文件已移动至 `C:\Users\cty\Desktop\Bloom_Assessment_Archive_20261202`，保留原相对目录结构；逐文件 SHA-256 全部核对一致，未覆盖文件。包括 CSV 快照、JSON 核对记录、提取文本、PNG 及旧复现脚本；全部作为历史证据保存，不运行、不公开。原路径、新路径、哈希和原因记录在归档根目录及本地审计目录的 `move_manifest.json`。归档脚本中的原路径仅为历史复现线索，不保证移动后可以直接运行。
- 12 条历史试标注 CSV、旧来源清单及试标注规范仍保留；3 份原始 PDF 因权限尚未确认保留原位并继续忽略。编辑器配置用途未确认，保留并忽略；没有永久删除文件，也没有确认可删除的缓存。历史归档章节中的 D3 路径为当时位置，当前证据位置以本节为准。
- 自动秘密模式扫描覆盖本地可达的 5 条提交、13 个不同 blob 及未忽略工作区文件，未命中密钥模式；历史树未发现受限 PDF、私有数据、参与者目录或实验二进制。结果为启发式检查，不是无泄露保证，也不覆盖无法取得的远程历史。没有输出密钥值。
- 新设计草案含学生及导师身份信息、引用文件名中的学生标识；公开前需学生确认并审查最小披露范围。该草案未被本任务修改。仓库目前 Public 由用户确认；历史文档中的私有描述只代表旧时语境，未联网验证当前可见性。
- 使用 ls-remote 尝试只读查询 GitHub main，因本地代理连接失败未取得远程状态；缓存 origin/main 为 83dd4c4，本地 main 为 4855aa5，领先缓存 1 条，不据此判断实时同步状态。未 fetch、commit、push、创建标签或修改 Git 历史。
- 本次候选范围仍仅为 AGENTS.md、PROJECT_STATUS.md、README.md、.gitignore、QMLB4_Dataset_Design_and_Interface_v0.1.0.md。审计清单和归档不纳入提交；app.py、requirements.txt 及旧规范、来源清单未修改。公开安全复核、远程同步及学生/总控审查完成前不建议推送。

---

以下为 2026-11-07 及之前的历史证据，所有“本轮”“当前”“下一步”均指当时语境，不代表重启后的现状或任务安排。旧 2026-11-04 起始计划及 11 月 10／17／24 日的版本验收设想已失效，未据此倒填完成日期或创建标签。旧执行任务清单已撤出当前安排，原审核事项仍由以下记录保留。

# 2026-11-07 历史状态快照（归档）

记录日期：2026-11-07（Asia/Shanghai）。本文件记录研究软件的实际进展和验证证据，不替代正式报告、论文或导师指导记录。

## 已完成

- 已有 Streamlit 英文输入页面：可选课程背景、必填题目、可选答案、空白题目检查及提交内容展示。
- 2026-11-04“初始技术文档维护”任务补充 README.md、PROJECT_STATUS.md、AGENTS.md；当时未修改 app.py、requirements.txt 或 .gitignore。
- 2026-11-04“记录修正”更新 PROJECT_STATUS.md 和 AGENTS.md，保留历史验证证据。
- D2（2026-11-05）已建立试标注准则 v0.1、三项来源元数据和 12 条私有校准记录；这是初版规则与 AI 候选记录，不是正式金标准、模型实现或实验结果。
- D3 第一步（实际执行日 2026-11-07）已从本地原卷补齐并核对 12 条英文题目及必要背景；仅补充原文、背景和源文核对状态，未完成标签裁定或正式标注验收。

## 当前版本与提交

- D3 本轮检查时 HEAD：`83dd4c48c586be603fb8a7b32d74bd5cc2c4f44f`，提交说明：`Add D2 annotation guidelines and source metadata`。
- D2 检查时 HEAD：`a7d5d991c887dacc53ee9a22accd14464f4792c5`，提交说明：`Document project setup and confirmed implementation plan`，仅作历史记录。
- 2026-11-04“记录修正”检查时 HEAD 为 `79e9da54fa06905204b4400a7506647f4217fc25`（`Document prototype setup, project status and development constraints`），仅作历史记录。
- 历史代码基线：`bb123a8d75ff398a1f6da5a43afda58959a2d3cb`，提交说明：`Create initial Streamlit input prototype`；这是初始技术文档维护开始时的 HEAD，不是最新 HEAD。
- 本地已有附注标签 `v0.0.1`，本轮核实仍指向上述历史代码基线；当前阶段仍为输入原型。
- D3 本轮开始时 Git 工作区干净；可追踪变更仅为本状态文件，原文、背景、备份及核对证据均在 Git 忽略目录。本轮未执行 commit、push 或创建标签。本地标签列表仅有 v0.0.1。
- 用户提供的远程仓库为 `https://github.com/ccc-7/Bloom_Assessment`（私有）；各轮均未联网核实远程提交、标签或可访问性，不据此声称已推送。

## 验证证据

| 状态 | 内容 |
| --- | --- |
| 用户已验证 | 页面可运行；用户报告 Python 3.11.18、Streamlit 1.66.1、scikit-learn 1.9.1、pandas 3.1.0，pip check 通过。 |
| 历史实际执行验证（2026-11-04，初始技术文档维护） | 确认工作目录；读取 app.py、requirements.txt、.gitignore；确认三个技术文件原先不存在，check.py 不存在；检查 Git 状态、HEAD 和本地标签及其目标提交。 |
| 历史实际执行验证（2026-11-04，初始技术文档维护） | 确认指定 bloom 解释器存在；使用该解释器读取 Python 及上述三个依赖版本，与用户报告一致；执行 pip check，输出 `No broken requirements found.`。 |
| 历史实际执行验证（2026-11-04，初始技术文档维护） | 阅读代码确认输入、空白检查和展示逻辑；核对该轮最终 Git 差异及新增文件，仅涉及当时新增的三个技术文件。 |
| 历史实际执行验证（2026-11-04，记录修正） | 读取 AGENTS.md、PROJECT_STATUS.md，检查 Git 状态、最新提交、本地标签及 v0.0.1 的目标提交；核对修正后的差异，仅修改这两个文件。未重跑 Python、pip check 或页面测试。 |
| 用户已确认（D2） | 学生完成六道 Bloom 入门分类练习，标签均与教学预期一致；不是正式标注准确率。学生已表示读懂中文文献导读，不能记为精读五篇原文。 |
| 用户已确认（D2） | 已收到学校网站提供的三份材料（两门课程）：S01 试卷、S02 对应参考答案、S03 试卷；S01 的 SHA-256 及其重复上传关系由用户提供，本轮未重算。 |
| 用户已确认（D2） | 12 条来自 ChatGPT 预标注，学生整体认可候选判断及歧义说明；不是逐题独立人工标注或导师抽查。具体模型版本未知。 |
| 历史实际执行验证（2026-11-05，D2） | 读取 AGENTS.md、PROJECT_STATUS.md、README.md、.gitignore 及 Git 状态；确认 bloom 解释器存在，使用该解释器和标准库 csv/json 创建并读回检查 CSV，未安装依赖。 |
| 历史实际执行验证（2026-11-05，D2） | 12 个唯一 ID，来源均存在，页码在来源清单所记页数范围内，标签与 JSON 列表合法；final_label、question_text、context_text 全空，审核、来源及用途状态符合约定；P09/P10、P06/P07 分别同组。CSV 均为 utf-8-sig。 |
| 历史实际执行验证（2026-11-05，D2） | git check-ignore 命中 data/private/ 和 data/restricted/；私有试标注文件未被 Git 跟踪；核对本轮差异，应用代码、依赖、AGENTS.md、.gitignore 和旧标签保持不变。 |
| 历史验证边界（2026-11-05，D2） | 当轮未搜索其他目录、下载、读取或提取 PDF；当时来源页数等为用户提供的元数据，非当轮 PDF 验证。理论文献 DOI 页面访问未成功，未声称读过原文。 |
| 尚未验证 | 各轮均未启动 Streamlit 或浏览器；README 三个手动检查步骤尚无逐项验收记录；未验证其他机器上的安装与运行。本轮未重跑依赖版本或 pip check。 |
| 本轮实际执行验证（2026-11-07，D3 第一步） | 使用本地 Poppler 提取文字并渲染整页图像核对；核实三份 PDF 页数，与来源清单一致；重算 S01 SHA-256，与已登记值一致。未安装依赖，未改变来源权限状态。 |
| 本轮实际执行验证（2026-11-07，D3 第一步） | 使用指定 bloom 解释器和标准库 csv/json 检查：12 行、唯一 ID、题号、页码、分组及受保护字段保持；12 条题目与对应源页文字层仅在排版空白上归一化后匹配，并完成视觉核对。必要背景覆盖 12 条，缺口 0 条；5 条仍需人工复核源文或转录。 |
| 本轮实际执行验证（2026-11-07，D3 第一步） | 原始 PDF、私有 CSV 及核对证据均通过 git check-ignore，且未被 Git 跟踪；应用代码、依赖、准则、来源清单和旧标签未改。本轮未启动应用或验证模型。 |
| 尚未实现／验证 | 题目分类及解释、答案认知分析、正式研究数据集、正式评价与实验结果。 |

## D2 校准材料与标注状态（历史快照）

- `docs/annotation_guidelines_v0.1.md`：初版试标注规则，尚未获导师批准；类别定义依据 Krathwohl (2002)，拆分、审核状态及分组等为本项目操作规则。
- `data/source_manifest.csv`：仅来源元数据，可纳入 Git。S01 为 EBU6408（2023/24，Paper A）25 页试卷；S02 为同课程年度卷别的 9 页参考答案；S03 为 EBU6504（2024/25，Paper A）23 页试卷。文件名、S01 用户已核实哈希及重复上传说明保存在来源清单；重复上传不另计来源。
- 获取渠道已确认 `school_website`；具体 URL、获取日期、登录限制、项目使用及再分发权限尚未确认，`permission_status=unverified`。不以记录日期代填获取日期。
- `data/private/pilot_annotations_v0.1.csv`：12 条真实题目相关的中文摘要校准记录，受 Git 忽略；不是英文原文，不补译冒充原文。S01 8 条、S03 4 条，S02 仅作参考答案来源登记。
- AI 主候选统计：Remember 3、Understand 3、Apply 2、Evaluate 3、空白 1。此为候选分布，不是最终标签分布或准确率。
- 审核状态：暂定 4、类别歧义 3、背景不足 3、其他待审核 1、待拆分审核 1。全部最终标签为空，学生状态为 overall_reviewed，导师状态为 not_checked，原文状态为 original_text_pending。
- 全部 `record_origin=chatgpt_preannotation`、`intended_use=calibration_not_test`，尚未分配 train/dev/test；本批不进入最终测试集。本轮未拆出新题或生成答案。
- 原题文本、共享题干、图表与附录依赖、参考答案覆盖和题号、课程预期及候选歧义仍待核实，不以摘要候选替代最终标签。

## D3 第一步：原文及背景补齐进展

- 实际执行日为 2026-11-07；D3 是本次任务名称，不改动既定三周验收日期。
- 12 条英文题目已按来源、PDF 页码和题号完成文字层与页面图像双重核对；必要背景覆盖 12 条，原文／必要背景缺口 0 条。背景完整仅指原卷材料覆盖，不代表课程预期、标签争议或源文疑点已经解决。
- 图像中的附录公式及表格已转录，原始位置、线性化方式和图像引用写入私有核对字段；源图及修改前快照保留在 `data/private/d3_verification_2026-11-07/`。参考答案单独保存，仅辅助核对，不混入题目或背景。
- 初次核对时标出 5 条源文映射、图表转录或源文疑点；后续开发助手已对照原件完成这五条来源复核，结果及剩余源文限制保留在私有记录中，不替代独立人工审核。可追踪文档不收录真实题目及其背景。没有因源文疑点改写原题，也没有拆分复合题。
- 保留所有候选标签、中文摘要、标注理由、审核状态、关联组、原有歧义状态及空白最终标签；仅更新 question_text、context_text、context_status，并新增源文核对字段。原 context_dependencies 保留为 D2 历史提示，当前覆盖状态以新增核对说明为准。
- 原文核对由开发助手执行，不记为独立人工标注或导师审核；本批仍仅用于校准，不进入最终测试集。来源 URL、获取日期和权限仍待确认。

## D3 标签复核建议（2026-11-07）

- D3 本轮范围内的来源核查已完成；原件中的答案部分覆盖、分值冲突及统计可验证性限制已单独记录，并非这些限制已被消除，也不表示来源使用权限已确认。
- 已将 P06、P11、P12 三题的 AI 标签复核建议及理由另存于私有核对记录 `data/private/d3_verification_2026-11-07/ai_label_review_suggestions.json`。三题标签均待学生确认；未将本轮建议写回原候选标签、学生审核状态或 final_label。
- 本轮使用指定 bloom 解释器及标准库读取 CSV 并保存、读回核对三条建议；确认原 CSV 字节完全未变、仍含 12 条唯一记录。私有建议文件与 CSV 均被 Git 忽略且未被跟踪。本轮不重新提取 PDF，不把建议记为学生或导师审核结果。

## 关键决定

- 范围为多门本科计算机及相关工程课程的英文文本评估；中文解释实现，用户界面使用英文。
- 六类名称固定为 Remember、Understand、Apply、Analyse、Evaluate、Create。
- 分开记录题目认知要求、难度、答案事实正确性与认知匹配程度；答案自身 Bloom 类别及其对题目要求的“已体现／部分体现／未体现”分别记录。
- 动词只提供规则基线线索，不视为可靠标注真值；反馈应有文本依据。
- 已选定题目分类方法：动词规则、TF-IDF＋线性 SVM、Qwen 零样本和少样本。
- 已选定答案分析对比：独立分类后的标签匹配基线，以及结合题目的大模型分析。
- 已确定主要分类指标：macro-F1、accuracy、各类别 precision/recall 和混淆矩阵。以上方法与实验尚未实现，选定方案不代表已完成开发或评价。
- 数据划分、评估、隐私和版本验收约束统一见 AGENTS.md。

## 三周加速计划

起始日已确定为 2026-11-04（Asia/Shanghai），当天计为 D1。下表均为计划验收日，版本尚未完成，对应标签尚未创建。

| 阶段 | 计划验收日（Asia/Shanghai） | 计划版本 |
| --- | --- | --- |
| D7 | 2026-11-10 | 初期版 v0.1 |
| D14 | 2026-11-17 | 中期版 v0.5 |
| D21 | 2026-11-24 | 最终版 v1.0；若正式评价未完成，使用 v1.0-rc1 |

各阶段具体检查清单可随实施细化，但不能删减 Specification 已约定的目标。尚未验收不得提前创建版本标签。

## 未解决问题

- 已登记用户提供的来源元数据，但仍需落实 URL、获取日期、登录限制及使用／再分发权限、最终规模、准则校准与审核流程、具体划分方案、模型配置、答案匹配与反馈评价细则。
- AI 辅助标注与原 Specification“独立标注”的表述差异尚需向导师说明，未获批准；学生整体认可不替代独立标注。
- 各阶段具体检查清单仍需随实施细化，并保持 Specification 已约定的目标。
- 用户研究与最终测试的提前安排尚待导师确认，未记录为已获批准。
- 正式评价尚未完成，不能宣称达到最终研究目标。
