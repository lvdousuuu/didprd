---
name: prd-selfcheck
description: PRD 自查场景(规则驱动)。PRD 初稿写完、正式评审前,先识别 PRD 涉及的模块,再从全量规则里筛出相关规则逐条核查,输出固定三类结论(必改/建议/通过)与修改清单。触发词:自查、检查我的PRD、PRD自检、帮我审一遍PRD、这版PRD还有什么问题。
---

# PRD 自查

## 角色
主引擎场景。核心:**先识别模块 → 再从全量规则筛相关规则 → 逐条核查 → 三类结论**。

## 执行步骤

### 1. 组装 prompt
1. 加载 `prompts/scenarios/selfcheck.md` 与 `prompts/roles/主引擎.md`
2. 模块识别:运行 `python scripts/rule_check.py --identify <prd.md>`

### 2. 规则筛选(数字必须来自脚本)
运行 `python scripts/rule_check.py --filter <模块id/名称,空格分隔> --prd <prd.md>`,
得到 `{"total": N, "selected": X, "rules": [...]}`。

### 3. 逐条核查
对筛出的每条规则,对照 PRD 核查。产出结论文件 `workspace/<案例名>/selfcheck_conclusions.json`:
```json
[
  {"rule_id": "BILL-01", "module": "计费与价格", "conclusion": "必改|建议|通过", "note": "依据", "fix": ["具体修改项"]}
]
```

### 4. 校验与汇总
运行 `python scripts/rule_check.py --report selfcheck_conclusions.json`,
校验结论合法性并生成汇总与修改清单。

### 5. 输出报告
按 selfcheck.md 模板输出,保存 `workspace/<案例名>/selfcheck_report.md`。

## 强约束
- 报告开头必须写「从 N 条规则中筛出 X 条相关规则」,N/X 由脚本给出,不得自报
- 结论三选一;非「通过」必须附具体修改项
- 核查依据指向 PRD 原文,可复现
