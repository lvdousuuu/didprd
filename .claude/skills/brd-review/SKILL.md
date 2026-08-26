---
name: brd-review
description: BRD 评审场景(规则驱动)。收到运营 BRD 后、进入产品方案之前,从合理性、可行性、规则冲突、技术风险四个维度审查,并输出「你没注意到」的关联提醒(如与已下线功能的潜在冲突、对其他业务模块的隐性影响)。触发词:评审BRD、这个需求合理吗、BRD审查、帮我看看这份需求、收到运营的BRD。
---

# BRD 评审

## 角色
主引擎场景。按「场景 × 视角 × 业务模块」动态组装 prompt,输出可校验的评审报告。

## 执行步骤

### 1. 组装 prompt(动态组装,内容全部来自文件与脚本)
1. 加载场景框架:读 `prompts/scenarios/brd_review.md`
2. 加载角色视角:读 `prompts/roles/主引擎.md`
3. 模块识别:运行 `python scripts/brd_check.py --modules <brd路径>`,
   对每个命中模块加载 `prompts/modules/<模块名>.md` 注入(组装只增不减)
4. 有界检索:运行 `python scripts/search.py --query "<BRD 摘要>" --layer fact --topk 5`
   与 `python scripts/search.py --query "<BRD 摘要>" --layer case --topk 3`,
   结果作为事实与关联提醒的来源
5. 注入 BRD 原文

### 2. 输出评审报告
按 brd_review.md 模板输出,四维审查 + 「你没注意到」关联提醒 + 需 PM 拍板清单。

### 3. 保存产物
保存到 `workspace/<案例名>/brd_review_report.md`。

## 强约束
- 关联提醒每条必须带 `[来源:编号]`,只写检索命中的内容;检索无命中就写
  「知识库未覆盖该关联」,禁止编造(比如不能说"半年前有个功能下线"除非检索命中)
- 规则冲突维度必须检索 rules 语料核对
- 结论要明确:通过 / 有条件通过 / 打回,不许模糊表态
