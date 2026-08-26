# -*- coding: utf-8 -*-
"""PM Agent 复现 — 场景 3:PRD 自查(rule_check.py)。

对应原系统「PRD 自查」:先识别 PRD 涉及哪些模块,再从全量规则里筛出相关的那一小撮
来查,报告开头会告诉你「从 N 条规则中筛出 X 条相关规则」;输出固定三类结论:
必改 / 建议 / 通过,附修改清单。

子命令:
  --identify <prd.md>   模块识别(与 brd_check 同逻辑)
  --filter <ids/names>  规则筛选(按域命中 + 规则关键词在 PRD 文本中命中)
  --report <结论.json>  结论校验与汇总(结论必须 ∈ 必改/建议/通过,非「通过」必须附修改项)
"""
import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import brd_check  # noqa: E402
import common  # noqa: E402

RULES_PATH = common.ROOT / "knowledge" / "rules.json"


def load_rules():
    if not RULES_PATH.exists():
        sys.exit("[rule_check] 缺少 knowledge/rules.json")
    return common.read_json(RULES_PATH)


def filter_rules(domains, prd_text=None):
    """从全量规则筛出相关规则:域命中 或 规则关键词在 PRD 文本中命中。"""
    rules = load_rules()
    selected = []
    for r in rules:
        if r.get("domain") in domains:
            selected.append(r)
        elif prd_text and any(kw in prd_text for kw in r.get("keywords", [])):
            selected.append(r)
    return {"total": len(rules), "selected": len(selected), "rules": selected}


def report(conclusions):
    """校验自查结论结构,输出固定格式报告与修改清单。"""
    valid = {"必改", "建议", "通过"}
    issues = []
    summary = {"必改": 0, "建议": 0, "通过": 0}
    fix_list = []
    for i, c in enumerate(conclusions):
        conc = c.get("conclusion")
        if conc not in valid:
            issues.append(f"结论[{i}]「{conc}」非法,应为 {sorted(valid)}")
            continue
        summary[conc] += 1
        if conc != "通过":
            fixes = c.get("fix", [])
            if not fixes:
                issues.append(f"结论[{i}]「{c.get('rule_id', '?')}」判定为{conc}但未附修改项")
            fix_list.extend(fixes)
    ok = not issues
    return {"pass": ok, "summary": summary, "修改清单": fix_list, "issues": issues}


def main():
    common.ensure_utf8()
    parser = argparse.ArgumentParser(description="PM Agent PRD 自查")
    parser.add_argument("--identify", metavar="FILE", help="模块识别")
    parser.add_argument("--filter", metavar="IDS", help="规则筛选:传域 id/name(空格或逗号分隔)")
    parser.add_argument("--prd", metavar="FILE", help="PRD 路径(供规则关键词二次命中)")
    parser.add_argument("--report", metavar="FILE", help="自查结论 JSON 校验与汇总")
    args = parser.parse_args()

    if args.identify:
        text = brd_check.read_input(args.identify)
        print(json.dumps(brd_check.identify_modules(text), ensure_ascii=False, indent=2))
    elif args.filter is not None:
        domains = set(x.strip() for x in args.filter.replace(",", " ").split())
        # 若传的是 id,先翻译成 name
        name_by_id = {d["id"]: d["name"] for d in common.read_json(common.ROOT / "knowledge" / "domains.json")["domains"]}
        domains = {name_by_id.get(d, d) for d in domains}
        prd_text = common.read_text(args.prd) if args.prd else None
        print(json.dumps(filter_rules(domains, prd_text), ensure_ascii=False, indent=2))
    elif args.report:
        conclusions = common.read_json(args.report)
        print(json.dumps(report(conclusions), ensure_ascii=False, indent=2))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
