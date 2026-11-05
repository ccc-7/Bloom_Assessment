# Bloom Assessment

本科毕设：Automatic classification of written assessments based on the Bloom taxonomy。面向多门本科计算机及相关工程课程的英文文本评估。

目标功能是对题目进行 Bloom 六类分类并解释，再结合题目分析答案的认知匹配程度，提供有文本依据的形成性反馈。类别名称固定为 Remember、Understand、Apply、Analyse、Evaluate、Create。

## 当前功能与限制

目前是本地 Streamlit 输入应用，暂未接入分类模型或 API。页面支持可选课程背景、必填题目、可选答案；提交时拒绝空白题目，去除输入首尾空白后展示提交内容。界面保留英文。

题目分类及解释、答案分析、正式研究数据集和实验均未实现。已建立初版试标注准则与私有校准记录，尚非最终金标准。当前展示内容不能作为分类结果或答案评价。

## 标注材料

- [试标注准则 v0.1](docs/annotation_guidelines_v0.1.md)：尚未获导师批准的初版项目规则。
- [来源清单](data/source_manifest.csv)：仅来源元数据，可纳入 Git；获取渠道与使用权限分别记录，权限尚未确认。
- `data/private/pilot_annotations_v0.1.csv`：私有校准记录，被 Git 忽略，不提交；不是最终测试集或独立人工标注金标准。详见 PROJECT_STATUS.md。

## 环境与运行

本地项目：`C:\Users\cty\Desktop\Bloom_Assessment`。2026-11-04 使用 `D:\AnacondaLoad\envs\bloom\python.exe` 实测：Python 3.11.18、Streamlit 1.66.1、scikit-learn 1.9.1、pandas 3.1.0；`pip check` 通过。

在 PowerShell 中进入项目目录后，按需安装现有锁定依赖（本次文档维护没有执行安装）：

```powershell
Set-Location 'C:\Users\cty\Desktop\Bloom_Assessment'
& 'D:\AnacondaLoad\envs\bloom\python.exe' -m pip install -r requirements.txt
```

启动本地应用，并打开终端显示的本地地址：

```powershell
& 'D:\AnacondaLoad\envs\bloom\python.exe' -m streamlit run app.py
```

## 三个手动检查步骤

1. 启动应用，确认显示课程背景、题目、答案输入框及 Submit 按钮，并提示尚未接入分类和答案分析。
2. 将题目留空或仅输入空白后提交，确认出现 `Please enter an assessment question.`，不展示成功提交内容。
3. 输入英文题目并提交，确认出现 `Input received.` 和提交内容；分别尝试省略及填写可选字段，检查首尾空白已去除。

用户已验证页面可运行；以上三个步骤的逐项验收记录尚未提供，本次未启动浏览器复测。当前状态与验证证据见 [PROJECT_STATUS.md](PROJECT_STATUS.md)，后续开发约定见 [AGENTS.md](AGENTS.md)。
