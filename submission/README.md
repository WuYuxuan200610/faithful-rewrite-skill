# faithful-rewrite 使用说明

科研写作「保真改写」Skill 包。评分器安装到 `/skills/weekly-skill`，入口 `SKILL.md`。

## 包结构

| 路径 | 内容 |
|---|---|
| `SKILL.md` | 入口与总流程（含合法 name/description frontmatter） |
| `config/skill.yaml` | 默认配置：语言/体裁、锁定范围、输出路径、input 查找位置、预算 |
| `rules/fidelity-rules.md` | 保真边界、八类必保信息、六类重大错误、失败处理 |
| `rules/ai-flavor-patterns.md` | 中文/英文 AI 特征诊断清单（套话/重复/机械/拔高/空泛） |
| `rules/checklist-template.md` | 逐段与全文核对表模板、待复核约定 |
| `scripts/extract_docx.py` | 无第三方依赖解析 docx：段落索引、E 编号、黄高亮、批注 |
| `scripts/check_fidelity.py` | 机器可核对项：编号齐全、范围、数字/引文/高亮数字保留、状态词提醒 |
| `scripts/validate_output.py` | 校验 result.json 外层字段与逐段产物结构 |
| `m02/` | 公开开发案例 P01 的运行记录（M02） |
| `SUBMISSION.md` | 好任务 / 好作品 / 好效果 |

## 环境与依赖

- 仅要求 Python 3（stdlib）；三个脚本均不依赖第三方库。无需联网。
- 按 Harbor 约定，输入资源 `resources/cases/C0X/input.json`、`resources/common/` 与 Word 材料
  以 `environment/resources.yaml` 的布局挂载；`config/skill.yaml` 的 `input_locations` 已列出
  常见挂载点，题面若给出路径则优先使用。

## 使用方法

1. 确认任务属于「保真改写」：输入含编号段落（E01–E08，公开案例 E01–E09）与黄色高亮的 Word。
2. 加载 Skill 后按 `SKILL.md` 五阶段执行：定位输入 → 解析 Word（`extract_docx.py`）→
   逐段保真契约 → 批量改写（每批 ≤2 段）→ `check_fidelity.py` 机器校验 → 组装 `result.json` 与
   `delivery.md` → `validate_output.py` 校验 → 写运行记录。
3. 输出：`/app/output/result.json`（统一外层字段 case_id/result/evidence/status/uncertainties）、
   `/app/output/delivery.md`（可粘贴替换稿）、P01 时 `/app/output/run/run_record.json`（M02）。

## 限制与失败处理

- 只处理圈定编号段落；未编号段落、全文润色、翻译不在范围内。
- Word 缺失/无法解析/编号不全：如实记录缺项与影响，status 用「部分完成」或「无法判断」，
  不编造输出。
- 某段无法安全改写：保留原文并说明理由（如 C01 E01）；宁可保留也不冒险引入保真错误。
- 机器校验 error 级必须全部通过才提交；warning 级逐条人工确认。

## 自查清单（提交前）

- [ ] SKILL.md frontmatter 含合法 `name`（kebab-case）与 `description`；
- [ ] 包内仅文本文件（.md/.txt/.json/.yaml/.py 等），无 pdf/docx/png；
- [ ] 文件数 ≤50、单文件 ≤500 KB、总大小 ≤2 MB、无符号链接；
- [ ] 包内无账号、密码、令牌、API Key；
- [ ] `scripts/*.py` 用 `python3 -m py_compile` 检查语法；`check_fidelity.py --strict` 通过；
- [ ] 对照 `SUBMISSION.md` 三块（好任务/好作品/好效果）核对内容如实。

## 提交前必改（本项目打包时留待填写的两项）

- [ ] **GITHUB_URL.txt 第一行**：当前为占位符 `https://github.com/<你的账号>/<仓库名>`，务必替换为
      你的公开 GitHub 链接（用未登录 GitHub 的浏览器窗口打开确认可见）；第二行 `SKILL.md` 指定
      作品文件相对路径。
- [ ] **提交凭证与 trace**：`playground submit --outputs` 指向本目录，`--trace` 指向你本次
      真实执行的会话日志（jsonl）；trace 质量影响最终系数（`harbor_x_trace_gate30_full70_v2`：
      <30 分总分为 0，≥70 分全额系数）。提交前用 `playground trace validate` 检查。

## 复用到新案例

把新案例的 Word 与 `input.json` 放入环境目录，重跑上述流程即可；体裁/语言/锁定范围通过
`config/skill.yaml` 或题面调整。若新案例编号规则不同（非 E01…），在配置
`passage_label_pattern` 中修改匹配模式。