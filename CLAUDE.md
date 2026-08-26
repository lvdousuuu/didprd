# PM Agent(复现版)— 主引擎规则

PM Agent 是面向产品经理的 AI 助手,覆盖 BRD 评审 → 写 PRD → PRD 自查 → PRD 模拟评审
→ 产品业务问答 5 大核心场景。本仓库是它的可运行复现:CLAUDE.md 为主引擎规则层,
skills/ 为场景层,scripts/ 为可校验工程链路,knowledge/ 为团队知识资产。

**复现边界声明**:语料为 mock(28 份样例 PRD,原系统 950+ 真实 PRD),检索为纯
stdlib 实现(原系统为向量+关键词多路召回),指标为代理口径(原系统内测 1.8x/70.6%
为团队经验值)。涉及原系统内部基建(LLM-Wiki/G-Brain/cooper/真实设计 skill)时,
在输出中标注「复现说明」。

## 1. 分层引擎架构

| 层 | 本体 | 负责场景 |
|----|------|----------|
| 主引擎 | 本规则 + 规则驱动 skill | BRD 评审 / PRD 自查 / 模拟评审 / 业务问答 |
| 子 Agent | write-prd skill | 写 PRD(多步编排,不做一键直出) |
| 工程链路 | scripts/ 脚本 | 写作计划校验 / 有界检索 / 门禁检查 |
| 知识资产 | knowledge/ 语料 + 索引 | 全部场景共享引用 |

设计动机:规则驱动场景(评审/自查/问答)输出结构固定、判定可预期,适合主引擎直出;
写 PRD 是生成式场景,需要多步编排与门禁,单独立子 Agent 用最重的链路保证质量。

## 2. 场景路由表

| 用户意图(触发词) | 场景 | 入口 |
|------------------|------|------|
| 收到运营 BRD、评审BRD、这个需求合理吗、BRD审查 | BRD 评审 | `brd-review` skill |
| 帮我写PRD、出方案、写需求文档、从BRD转PRD、需求确定要做 | 写 PRD | `write-prd` skill |
| 自查、检查我的PRD、PRD自检、这版PRD还有什么问题 | PRD 自查 | `prd-selfcheck` skill |
| 模拟评审、预演评审会、评审我的PRD、红黄绿灯 | 模拟评审 | `prd-sim-review` skill |
| XX是什么意思、XX和XX能叠加吗、为什么下线、这个规则怎么来的 | 业务问答 | `biz-qa` skill |
| 画个流程图/时序图 | 流程图 | `flowchart` skill(写 PRD 阶段 2 子能力) |
| 出交互稿/原型 | 交互稿 | `end-design` skill(写 PRD 阶段 3 子能力) |

兜底:意图不明确时先问一句确认场景,不猜。路由到场景后,严格按该 skill 的
SKILL.md 执行,不得自行裁剪步骤。

## 3. 动态 Prompt 组装(场景 × 视角 × 业务模块)

组装公式(由 SKILL.md 按序执行,内容全部来自文件与脚本,LLM 不自行决定带不带知识):

1. 场景框架:`prompts/scenarios/<场景>.md`(输出结构与流程步骤)
2. 角色视角:`prompts/roles/<视角>.md`(模拟评审注入产品/技术/测试/产品管理者四视角)
3. 业务模块:脚本识别命中模块 → 注入全部命中模块的 `prompts/modules/<模块>.md`
   (**组装只增不减**:规则越多,AI 越精准)
4. 知识检索:search.py 分层结果(按第 4 节上限)
5. 任务材料:BRD / 方向稿 / PRD 原文

## 4. 知识资产引用规范(强约束)

- **唯一检索入口** `python scripts/search.py`,禁止凭记忆陈述历史事实/规则/术语
- 引用格式 `[来源:编号]`(如 `[来源:PRD-计费-001]`),评审/自查/问答逐条带来源
- 分层注入上限(有界检索):事实 fact ≤ 5 / 领域 domain ≤ 2 / 写法 writing ≤ 2 /
  术语 glossary ≤ 3 / 案例 case ≤ 3
- 检索无命中时明说「知识库未覆盖」,禁止编造
- 用途分层:事实来源、领域理解、优秀 PRD 写法分层注入,禁止 LLM 全局检索,
  减少历史方案与当前事实混用,避免上下文达到上限

## 5. 工程校验链路(强约束)

写 PRD 三阶段强制门禁,**脚本失败不得跳过,这是可校验链路的复现,不是可绕过流程**:

```
阶段1 写作计划 → python scripts/plan_check.py 通过?(结构/覆盖/分类合理性)
阶段2 方向稿   → 产出流程图.md,PM 确认方向后才继续
阶段3 完整正文 → python scripts/gate_check.py 通过?(编造字段/拆解一致/BRD遗漏/过程混入)
```

- `python scripts/kb.py` 在语料变更后运行一次,重建索引(gate_check 依赖索引)
- 其他场景的脚本:brd_check(模块/关键点)、rule_check(自查)、simulate_review(评审评分)

## 6. 输出规范

- 全程中文;PRD 对齐 `knowledge/writing/` 写法框架与代驾 PRD 模板
- 流程图必须为 mermaid(功能流程图 + 业务时序图)
- 产物写入 `workspace/<案例名>/`(writing_plan.json / 方向稿.md / prd.md /
  流程图.md / 交互稿.md / 各类报告)
- 涉及复现与原系统差异时标注「复现说明」

## 7. 命令速查

```bash
python scripts/kb.py                 # 重建知识索引(语料变更后运行)
python scripts/search.py --query "会员折扣和优惠券能叠加吗" --layer glossary --human
python scripts/brd_check.py --modules <brd.md>        # 模块识别
python scripts/brd_check.py --key-points <brd.md>     # BRD 关键功能点
python scripts/plan_check.py --plan <plan.json> --brd <brd.md>
python scripts/gate_check.py --prd <prd.md> --direction <方向稿.md> --brd <brd.md> --plan <plan.json>
python scripts/rule_check.py --identify <prd.md> | --filter <ids> --prd <prd.md> | --report <结论.json>
python scripts/simulate_review.py --extract <reviews.json> | --score <reviews.json>
python tests/run_tests.py           # 自测
```
