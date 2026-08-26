---
name: prd-sim-review
description: PRD 模拟评审场景(规则驱动)。上评审会之前模拟一场评审会:产品/技术/测试三角色分开发言,产品管理者综合三方做七维评分与红黄绿灯裁决,三方真实问题实打实影响评分(分数由脚本计算)。触发词:模拟评审、预演评审会、评审我的PRD、红黄绿灯、评审会演练。
---

# PRD 模拟评审

## 角色
主引擎场景。设计意图:模拟评审会,三方提出的真实问题会实打实影响评分——
所以评分与灯色全部由脚本计算,LLM 只写叙事不手算。

## 执行步骤

### 1. 组装 prompt
1. 加载 `prompts/scenarios/sim_review.md`
2. 三方视角:依次读 `prompts/roles/产品评审人.md`、`技术评审人.md`、`测试评审人.md`
   (三方互相独立,分开思考)
3. 注入 PRD 原文

### 2. 三方发言
三方各自输出结构化问题,汇总为 `workspace/<案例名>/reviews.json`:
```json
{
  "prd_id": "<PRD 标识>",
  "roles": {
    "产品": {"issues": [{"desc": "...", "type": "...", "severity": "阻断|重要|一般", "dimension": "功能完整性|体验交互"}]},
    "技术": {"issues": [{"desc": "...", "type": "...", "severity": "...", "dimension": "技术风险|版本兼容"}]},
    "测试": {"issues": [{"desc": "...", "type": "...", "severity": "...", "dimension": "可测性"}]}
  }
}
```

### 3. 脚本校验与评分
1. `python scripts/simulate_review.py --extract reviews.json`(结构校验,失败则修正重跑)
2. `python scripts/simulate_review.py --score reviews.json`(七维评分 + 灯色)

### 4. 产品管理者裁决
读 `prompts/roles/产品管理者.md`,基于脚本评分输出裁决叙事,
保存 `workspace/<案例名>/sim_review_report.md`。

## 强约束
- 评分/灯色必须引用脚本输出,LLM 禁止手算分数
- 三方发言必须真实质疑 PRD 的内容,不许敷衍(如「整体不错」这种空话)
- 存在阻断问题时灯色必为红,叙事必须指出阻断项
