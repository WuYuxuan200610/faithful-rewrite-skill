# faithful-rewrite：科研写作保真改写 Skill

一个用于 **DeepSeek Harness** 的可复用 Skill：把编辑已圈定（在 Word 中编号/高亮标注）的科研段落，改写为**可直接替换**的去 AI 味儿文本，并逐段交付**保真核对表**——严格保留事实、数据、研究状态、术语、方法方向、引文归属、观测/解释/方案/示例区分与结论边界，只改圈定段落，不新增内容。支持中/英文稿件与可行性报告、研究论文、语言学等体裁。

**作品位置：** 本仓库 `submission/` 目录即参赛提交包（入口 `submission/SKILL.md`），随附 `SUBMISSION.md`（好任务/好作品/好效果）与公开开发案例运行记录（`submission/m02/`）。编号与高亮的定位模式可配置（`config/skill.yaml` 的 `passage_label_pattern`），可复用到不同编号体系。

## 包结构

```
submission/
├── SKILL.md                入口：frontmatter + 五阶段保真改写流程
├── SUBMISSION.md           好任务 / 好作品 / 好效果
├── README.md               使用说明与提交前自查清单
├── GITHUB_URL.txt          本仓库链接（参赛约定）
├── config/skill.yaml       语言/体裁/范围/输出路径/预算等配置
├── rules/                  保真边界与六类重大错误 / AI 特征诊断 / 核对表模板
├── scripts/                纯标准库：docx 解析、确定性保真校验、输出结构校验
└── m02/                    P01 运行记录（输入与 SHA、配置、过程、校验、结果、异常、状态）
```

## 快速使用

1. 把 `submission/` 作为 Skill 包挂载（Harbor 约定安装到 `/skills/weekly-skill`）。
2. 智能体加载 `SKILL.md` 后按五阶段执行：定位输入 → 解析 Word → 逐段保真契约 → 批量改写并自检 → 交付 `result.json` 与核对表。
3. 脚本仅依赖 Python 3 标准库，无需联网。

## 验证与限制

- 已在 C01/C02/C03/P01 等价重构样例上跑通全流程：`check_fidelity.py --strict` 与 `validate_output.py` 全部通过；官方 DSH 环境下 Skill 可被正常发现与加载。
- 官方固定案例 Word 不在公开资源（仅有 SHA-256），验证基于按题面描述重构的等价样本；评分以 Harbor 环境内官方冻结 Word 为准。
- 语义保真（论断强度、示例/自述区分、引文归属）由逐段核对表与复核承担；机器只兜底可精确定位的数字/引文/范围。

## 参赛说明

- 提交包只含文本文件（≤50 个、单文件 ≤500 KB、总计 ≤2 MB、无凭证）。
- 正式评分走 Harbor：`playground submit --outputs <本包目录> --trace <会话日志>`，详见 `submission/README.md` 与 `提交前核对单.txt`。