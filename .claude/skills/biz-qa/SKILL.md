---
name: biz-qa
description: 产品业务问答场景(贯穿全程)。围绕内部术语、历史需求、产品规则提供带来源的业务解释,如「会员折扣和优惠券能叠加吗」「那个功能当初为什么下线了」。触发词:XX是什么意思、XX和XX能叠加吗、为什么下线、当初为什么、查一下术语、业务问答、这个规则怎么来的。
---

# 产品业务问答

## 角色
主引擎场景,贯穿前四个场景全程:评审 BRD 时查历史决策、写 PRD 时确认术语口径、
自查时理解规则来由,都能直接问。

## 执行步骤

### 1. 识别问题类型
术语(是什么/区别)→ 历史需求(为什么下线/当初怎么定的)→ 产品规则(能叠加吗/状态机)

### 2. 有界检索(唯一入口)
按类型选语料:
- 术语: `python scripts/search.py --query "<问题>" --layer glossary --topk 3`
- 历史需求: `python scripts/search.py --query "<问题>" --layer fact --topk 5`
  + `python scripts/search.py --query "<问题>" --layer case --topk 3`
- 产品规则: `python scripts/search.py --query "<问题>" --layer rule --topk 5`
  + 必要时 `--layer fact`
必要时补充 `python scripts/search.py --query "<问题>" --layer domain --topk 2`

### 3. 组装回答
按 `prompts/scenarios/qa.md` 模板:直接回答 + 逐条 [来源:编号] 原文摘录。

## 强约束
- 每条结论必须带来源与原文摘录;检索无命中写「知识库未覆盖该问题」,禁止编造
- 回答简短直接,不复述检索过程
- 其他 skill 执行中遇到口径疑问时,允许内联调用本流程
