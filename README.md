# PM Agent 复现版

面向产品经理的 AI 工作流引擎(滴滴代驾 PM Agent 的可运行复现)。覆盖 **BRD 评审 →
写 PRD → PRD 自查 → PRD 模拟评审 → 产品业务问答** 5 大核心场景,分层引擎设计
(主引擎 + 子 Agent)、动态 Prompt 组装(场景 × 视角 × 业务模块)、团队知识资产
引用、三段可校验工程链路(Writing Plan / 有界检索 / 门禁检查)。

```
原系统(滴滴代驾产品团队自研)        复现版
─────────────────────────────────────────────────────
主引擎(规则驱动 4 场景)      →    CLAUDE.md 引擎规则 + 4 个规则驱动 skill
子 Agent(写 PRD)            →    write-prd skill(三阶段编排)
950+ 真实 PRD 知识库          →    knowledge/ 28 份 mock 语料 + 纯 stdlib 索引
向量+关键词多路召回            →    scripts/search.py(关键词倒排 + token 向量余弦)
Writing Plan / 门禁检查        →    scripts/plan_check.py / gate_check.py(可 1:1 复现)
内测指标 1.8x / 70.6%         →    代理评测口径,见 docs/指标口径.md
```

## 快速上手

**无 Python / 无 API / 只有浏览器?** 走零环境路线(发给同事也用它):
1. 双击 `web/检索演示.html` — 纯浏览器体验有界检索(与 search.py 同逻辑)
2. 双击 `workspace/演示报告.html` — 一条需求 5 场景全流程可视化
3. 详见 `docs/交接说明.md`

```bash
# 1. 重建知识索引(语料变更后运行)
python scripts/kb.py

# 2. 直接对话使用(Claude Code 环境)
# 「帮我评审这份 BRD」 → brd-review skill
# 「帮我写 PRD」       → write-prd skill(三阶段:写作计划→方向稿→正文门禁)
# 「自查我的 PRD」     → prd-selfcheck skill
# 「模拟评审我的 PRD」 → prd-sim-review skill
# 「会员折扣和优惠券能叠加吗」 → biz-qa skill

# 3. 打包交付(发给同事)
python scripts/package.py
```

## 目录结构

```
CLAUDE.md            主引擎规则:场景路由、prompt 组装、知识引用规范、工程门禁
prompts/             动态 prompt 模板:scenarios(5 场景框架)/ roles(6 视角)/ modules(8 业务模块)
skills/              7 个 skill:brd-review / write-prd / prd-selfcheck / prd-sim-review / biz-qa / flowchart / end-design
scripts/             可校验工程链路:kb / search / brd_check / plan_check / gate_check / rule_check / simulate_review
knowledge/           团队知识资产:prds(28 份)/ glossary(术语)/ rules(规则)/ cases(踩坑案例)/ domains(领域总结)/ writing(写法框架)/ tastes(端 taste)
workspace/           运行时产物(按案例分目录)
tests/               自测(fixtures + run_tests.py)
docs/                架构说明.md(分层引擎与差异对照)、指标口径.md(评测方法)
```

## 五场景速览

| 场景 | 何时用 | 如何执行 | 关键产物 |
|------|--------|----------|----------|
| ① BRD 评审 | 收到运营 BRD,进入产品方案前 | 合理性/可行性/规则冲突/技术风险四维审查 + 「你没注意到」关联提醒(带来源) | brd_review_report.md |
| ② 写 PRD | 需求确认要做,开始动笔 | 写作计划(脚本校验)→ 方向稿(PM 确认)→ 完整正文(门禁检查);产出流程图与交互稿 | writing_plan.json / 方向稿.md / prd.md / gate_report.json |
| ③ PRD 自查 | 初稿写完,正式评审前 | 模块识别 → 「从 N 条规则筛出 X 条」→ 必改/建议/通过 三类结论 + 修改清单 | selfcheck_report.md |
| ④ 模拟评审 | 上评审会之前 | 产品/技术/测试三角色发言 → 产品管理者七维评分与红黄绿灯(脚本计算) | sim_review_report.md |
| ⑤ 业务问答 | 随时 | 围绕术语/历史需求/产品规则,带 [来源:编号] 回答 | 问答记录 |

## 设计理由(一句话版)

- **分层引擎**:规则驱动场景(评审/自查/问答)输出可预期,主引擎直出;写 PRD 是生成式场景,子 Agent 用最重的多步编排 + 门禁,把 LLM 的随机发挥变成可校验工程
- **动态组装**:场景 × 视角 × 业务模块组合指令,命中模块全部注入(只增不减),规则越多 AI 越精准
- **有界检索**:统一走检索脚本、限制条数与用途分层注入,同时解决「历史与当前事实混用」和「上下文超限」两个真实问题
- **三重门禁**:写前(计划校验)/ 写中(有界检索)/ 写后(门禁检查)形成可校验的工程化链路

## 复现说明(与原系统的差异)

语料为 mock、检索为 stdlib 简化实现、指标为代理口径;原系统内部基建
(LLM-Wiki / G-Brain / 检索脚本 / Cooper / 真实设计 skill)无法 1:1 复现,以等价
机制替代。详细对照见 [docs/架构说明.md](docs/架构说明.md),评测口径见
[docs/指标口径.md](docs/指标口径.md)。
