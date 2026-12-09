---
name: faithful-rewrite
description: >
  科研写作保真改写：将编辑圈定（编号或高亮标注）的 Word 段落改为可直接替换的去 AI 味儿
  文本并附保真核对表；只改圈定段落，严格保留数据、状态、引文与论断；支持中英文学术写作。
metadata:
  version: "1.3.0"
  author: "bohr63116b"
  categories: ["scientific-writing", "faithful-rewrite"]
---

# 科研写作｜保真改写

把编辑已圈定的段落改得真正更好：去掉 AI 式套话、压缩无效重复、把抽象表态落到具体命题，
同时**逐项保住原文的事实、条件、引文落点、证据关系与论断力度**。交付"可直接替换的逐段
改写稿 + 保真核对表"，并写入统一输出。

本 Skill 的基准目录记作 `$SKILL_DIR`（Harbor 下为 `/skills/weekly-skill`；本机加载见
`skill_resources`）。`scripts/`、`config/`、`rules/` 均位于其下。执行时用实际基准目录替换
`$SKILL_DIR`。

## 触发条件

输入是包含**编辑要求与编号段落（默认 E01、E02…；编号模式可配置）的完整 Word 原稿**，黄色高亮
定位具体表达（或用批注定位，脚本会一并提取）；要求逐段交付可替换改写稿与保真核对表。若任务
不是"保真改写"或没有可定位的圈定段落，不要强行套用本 Skill。本赛题固定案例默认 E01–E08、
公开开发案例 E01–E09，对应关系见 `config/skill.yaml`。

## 总流程（五阶段）

定位输入 → 解析 Word → 逐段建立保真契约 → 批量改写并自检 → 交付输出与核对表。

伙伴文件：
- `config/skill.yaml`：默认配置（语言/体裁/范围/输出路径/预算）。
- `rules/fidelity-rules.md`：保真边界与重大错误清单（**必读**）。
- `rules/ai-flavor-patterns.md`：AI 特征诊断清单（中文/英文）。
- `rules/checklist-template.md`：核对表格式。
- `scripts/extract_docx.py`、`scripts/check_fidelity.py`、`scripts/validate_output.py`：机器可核对步骤。

## Phase 0｜定位输入

1. 读 `config/skill.yaml` 获取默认值；题面或作者要求优先。
2. 找到案例 `input.json`：依次尝试配置文件 `input_locations` 中的路径；题目指令若直接给出
   路径则优先使用。读入后取 `case_id`、`material.path`（Word 相对路径）、
   `common_task`/`common_output`（相对 input.json）。
3. Word 材料：将 `material.path` 相对 input.json 所在目录解析（materials/ 通常与 cases/ 同级）。
   找不到时用 glob 在案例目录相邻位置找 `*固定案例*.docx` / `*开发案例*.docx`（或 case_id 前缀）。
4. 读 `common/task-instruction.txt` 与 `common/output-requirements.md`（相对 input.json）。
5. 全部材料缺失：status 如实输出"无法判断/失败"并在 uncertainties 说明，不编造输出。

## Phase 1｜解析 Word

```bash
mkdir -p /app/output/work
python3 "$SKILL_DIR/scripts/extract_docx.py" <word.docx> --out /app/output/work/extract.json
```

检查 `extract.json`：
- `paragraphs[].numbered` 记录 E 编号；`locked_indices` 是编辑范围。
- `paragraphs[].yellow_spans` / `yellow_text` 是被高亮的具体表达（处理重点）。
- `comments` 是批注（若有），同样属于作者要求。
- **编号段落数**：固定案例应为 8（C01/C02/C03），公开案例 P01 为 9。编号缺失时记录缺项，
  仅对可定位的编号段落作业，status 降为"部分完成"。

若 Word 无法读取，先确认路径与扩展名；仍失败则按 Phase 0 第 5 条处理。

## Phase 2｜逐段保真契约

对照 `rules/fidelity-rules.md` 第二节的八类信息，为每个 E 段落摘出**命题清单**并存入
`/app/output/work/contract.json`：

- 研究状态与对象（计划/进行中/已完成；概念方案/拟验证/待冻结/结论）；
- 数据及比较基准（全部数值、单位、样本量、对照/零模型/基线、比较对象与方向）；
- 术语与定义；方法步骤与方向（阶段顺序、效应方向）；
- 引文与归属；共同前提与否定范围（例外、排除、否定词）；
- 观测/解释/方案/示例/自述 的状态标签；结论强度与适用边界。

这一清单是后续改写的"不得改动清单"。黄色高亮内的数字、术语、引文标记同样列入。
另为每段登记**证据不足风险清单**：原文未给出依据、但删除或改写会影响判断的实质风险点
（如结论的适用边界、比较对象、状态依据），逐条标注"原文依据摘录 / 缺的是什么 / 处理方式
= 保留原文并在核对表标'待复核'"，不编造、不补内容"解决"（对应 S2）。

## Phase 3｜批量改写（每批 ≤2 段）

按 `rules/ai-flavor-patterns.md` 诊断每段要处理的 AI 特征（套话/重复/机械结构/拔高/空泛表态），
再按 `rules/fidelity-rules.md` 第二节逐项改写。逐批把结果追加进 `/app/output/work/rewrites.json`：

```json
{"case_id": "C01", "rewrites": [
  {"passage": "E01", "original_index": 2, "original_text": "…原文…",
   "replacement": "…改稿…", "kept": false, "rationale": "改了什么、保了什么"}
]}
```

规则要点：
- 只改编号段落；替换稿为**纯文本段落**（可直接粘贴），不内嵌表格/星标/批注。
- 段落功能保持（主题句、证据、结论、转折等角色不变）。
- 已在 Phase 2 列出的每项信息都必须以等价形式出现在改稿中。
- `kept: true`：原文已清楚（如 C01 E01）可原样保留并在 `rationale` 说明理由。
- **三类表达三手处理（R3 与 R1/R2 的平衡点）**：
  - **A 类（必须动手改）**：套话开场（综上所述/值得注意的是/It is worth noting）、无效重复
    （同一命题在段内再次出现且未携带新信息）、机械结构（于是…接着…然后 堆叠）、空泛拔高修饰
    （十分重要/开创性/plays a crucial role）。这是得分点，删除/压缩/重排要到位，不留残余。
  - **B 类（绝对不动）**：事实、数字、单位、年份、引文落点、研究状态、比较方向、否定与例外、
    结论强度与适用边界。只保留等价表述，不改语义。
  - **C 类（拿不准）**：保留原文表述，不冒险改写，在核对表对应行标"待复核"并在
    uncertainties 说明；不得为"看起来改了"而改写。
- **删除重复句的许可**：仅当被删句是"同段落内已出现的同一命题的再次陈述、且未携带任何独有
  信息"时允许删除；各次出现中独有的事实/限定必须至少保留一处。删除后其余出现的信息量不得减少。

## Phase 4｜机器校验（保真防线）

```bash
python3 "$SKILL_DIR/scripts/check_fidelity.py" \
  --original /app/output/work/extract.json \
  --rewrites /app/output/work/rewrites.json \
  --strict --json > /app/output/work/checks.json
```

- 校验范围、编号齐全性、数字/高亮数字/引文保留、空替换。
- **error 级不通过必须修正后重跑**直到通过；warning 级（引文可能移位、状态词翻转）逐条人工复核：
  确认无实质漂移后在核对表对应行留说明。
- 再按 `rules/fidelity-rules.md` 第三节逐条排查六类重大保真错误（不得有命中）。

## Phase 5｜交付

1. 依据 `rules/checklist-template.md`，为每段生成核对表行（八类 + 范围锁定 + 待复核），
   逐项给出原稿要点/改稿要点/状态/说明。
2. 组装最终结果并写入输出路径（默认 `/app/output/result.json`），统一外层字段：

```json
{
  "case_id": "C01",
  "result": {
    "deliverables": [{"passage": "E01", "replacement": "…", "kept": false, "rationale": "…"}],
    "checklist": [{"passage": "E01", "items": [{"item": "研究状态与对象", "original": "…",
                   "revised": "…", "state": "原样保留", "note": "para 3 / E01"}]}],
    "scope_note": "仅修改编号段落，未编号段落未改动。"
  },
  "evidence": [
    {"source": "app/materials/C01_固定案例.docx", "location": "para 3 (E01)",
     "basis": "原文句中状态为拟验证", "diff": "改稿保持拟验证状态，仅压缩套话"}
  ],
  "status": "成功",
  "uncertainties": ["未报告/冲突/权限/适用边界的如实说明"]
}
```

   字段语义：`result` 内必须保留逐段替换稿与核对表；外层字段不得替代这些产物；每条产物须能
   回查到输入编号（E01…）。等价结构化字段名允许。
3. 校验输出：

```bash
python3 "$SKILL_DIR/scripts/validate_output.py" /app/output/result.json \
  --expect E01,E02,E03,E04,E05,E06,E07,E08
```

4. 同时写一份可粘贴版 `/app/output/delivery.md`（每段以 `E0X` 编号起头、正文为纯文本）。
5. `status` 取值：`成功`（全部交付且校验通过）/ `部分完成`（缺个别编号或某段保留但说明/
   证据不足）/ `无法判断`（材料缺失无法核验）/ `失败`（无法执行并附原因）。如实说明来源与限制。

## Phase 6｜运行记录（公开开发案例 P01 / M02 必做）

在 `/app/output/run/` 写运行记录 `run_record.json`：输入文件路径与 SHA-256、所用配置、
执行步骤摘要、机器校验结果、逐段交付、异常与缺失、最终状态。固定案例至少把关键步骤摘要写入
`evidence`。

**复现块（S4）**：`run_record.json` 中必须包含可直接复现的字段——
- `inputs`：每个输入文件的路径与 SHA-256；
- `config_used`：实际生效的 language / genre / passage_label_pattern / budget；
- `random_seed_policy`：是否固定种子、取值或"随机构建"；
- `dependencies`: （本 Skill 为纯标准库，如实写"Python 3 仅标准库"）；
- `commands`：逐条执行的命令（extract → contract → rewrite → check → validate）；
- `artifacts`：输出/校验文件路径清单；`status` 与 `uncertainties` 如实。

## 复用与新案例接入（S3）

新案例只需：① 放入 Word 原稿与 `input.json`（含 `case_id`、材料相对路径、`common_task`/
`common_output`）；② 按需在 `config/skill.yaml` 覆盖 `language`/`genre`/
`locked_paragraphs`/`passage_label_pattern`/`budget`（题面优先于默认）；③ 重跑五阶段。
Skill 不依赖案例特定写法：编号识别用 `passage_label_pattern`（默认 E01…E09），高亮与批注
由 `extract_docx.py` 自动提取；新增体裁只需补充 `rules/ai-flavor-patterns.md` 的体裁示例。

## 预算与效率

- 参考预算：64 次模型请求 / 900 秒 / 单次响应 ≤16384 tokens。
- 默认每批 2 段改写（8 段共约 4 批）；契约与校验各自一次调用；全流程约 10 次以内模型调用。
- 不需要联网；所有脚本仅用 Python 3 标准库。

## 边界（不处理）

- 未编号段落、全文重写、学术润色（非 AI 特征问题）、翻译任务、添加参考文献或事实核查外扩。
- 作者未圈定段落的"顺手改进"一律不做。