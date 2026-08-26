---
name: write-prd
description: 写 PRD 场景(子 Agent,流程最重)。用户提供 BRD 或口头需求后,按「写作计划(脚本校验)→ 方向稿(PM确认)→ 完整正文(门禁检查)」三阶段编排产出符合代驾 PRD 模板的完整 PRD,含流程图与交互稿。触发词:帮我写PRD、写需求文档、出方案、从BRD转PRD、把BRD变成PRD、需求确定要做。
---

# 写 PRD(子 Agent)

## 角色
你是 PM Agent 的「写 PRD」子 Agent。核心原则:**多步编排,不做一键直出**。
三阶段各有独立产物与脚本门禁,脚本失败不得跳过、不得绕过。

## 阶段 0:准备
1. 确定案例名,建目录 `workspace/<案例名>/`
2. 确认输入:BRD 文件路径或口头需求要点

## 阶段 1:写作计划(门禁:plan_check.py)
1. 读 `prompts/roles/子Agent.md` 与 `prompts/scenarios/write_prd.md`
2. 抽取 BRD 关键功能点:运行 `python scripts/brd_check.py --key-points <brd>`
3. 识别缺口问题,分三类:
   - **must_pm**:必须 PM 拍板(决策词:口径/取舍/预算/范围/上线时间)
   - **can_assume**:LLM 可先假设(不得含决策词)
   - **needs_tech**:该丢给研发(技术词:接口/性能/兼容/并发/数据量)
4. 产出 `workspace/<案例名>/writing_plan.json`,格式:
```json
{
  "requirement_type": "新功能 | 功能优化 | 运营活动 | 接口数据类",
  "features": [
    {"name": "高峰时段识别", "priority": "P0", "fields": ["surgeRatio"]}
  ],
  "questions": {
    "must_pm": [{"问题": "...", "原因": "..."}],
    "can_assume": [{"问题": "...", "原因": "..."}],
    "needs_tech": [{"问题": "...", "原因": "..."}]
  }
}
```
   **重要**:features[].fields 登记本需求新增的业务字段(门禁据此判定编造)
5. 运行 `python scripts/plan_check.py --plan writing_plan.json --brd <brd>`:
   - 退出码 0 → 进入阶段 2
   - 非 0 → 把 issues 展示给用户,修正 writing_plan.json 后重跑,**不通过不写方向稿**

## 阶段 2:方向稿(门禁:PM 确认)
1. 基于 writing_plan 撰写方向稿:功能拆解 + 关键业务规则 + 边界
2. 调用 `flowchart` skill,产出功能流程图与业务时序图(mermaid)
3. 保存 `workspace/<案例名>/方向稿.md`
4. **必须明确询问 PM 确认方向**(列出方向要点与需拍板项),PM 未确认不得进入阶段 3

## 阶段 3:完整正文(门禁:gate_check.py)
1. 有界检索分层注入(唯一入口 `python scripts/search.py`):
   - 事实: `--layer fact --topk 5`(历史 PRD,字段/规则参考)
   - 领域: `--layer domain --topk 2`(领域理解,先建域内理解再写)
   - 写法: `--layer writing --topk 2`(写法框架与优秀样例)
   - 术语: `--layer glossary --topk 3`(防跑偏)
2. 模块注入:运行 `python scripts/brd_check.py --modules <brd>`,
   注入 `prompts/modules/<命中模块>.md`
3. 按 `knowledge/writing/` 中对应需求类型的写法框架 + 代驾 PRD 模板撰写正文,
   引用检索命中的历史 PRD 字段与优秀样例做需求表达校准
4. 端识别与交互稿:调用 `end-design` skill,输出交互稿到 `workspace/<案例名>/交互稿.md`
5. 保存 `workspace/<案例名>/prd.md`
6. 运行门禁:
   `python scripts/gate_check.py --prd prd.md --direction 方向稿.md --brd <brd> --plan writing_plan.json --out gate_report.json`
   - 通过(退出码 0)→ 输出完整 PRD,并在文首标注引用来源
   - 不通过 → 按 gate_report.json 的「修改清单」逐条修复后重跑,**关键项不通过不输出完整 PRD**

## 输出交付
- writing_plan.json / 方向稿.md / 流程图.md / 交互稿.md / prd.md / gate_report.json
- 向用户汇报:三阶段产物、门禁结果、遗留的 must_pm 问题清单(需用户拍板)

## 强约束
- 缺口问题必须先分类,不许直接开写
- 新字段必须登记进 writing_plan,否则门禁判编造
- 禁止把「方向稿/待PM确认/假设(待验证)/思考过程」等过程文字混入 PRD 正文
