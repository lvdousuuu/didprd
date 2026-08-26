# -*- coding: utf-8 -*-
"""PM Agent 复现 — 场景 4:PRD 模拟评审(simulate_review.py)。

对应原系统「PRD 模拟评审」:三个角色分开发言(产品看功能完整性和体验;技术看阻断性
风险;测试给出可测性质疑和用例建议),最后由「产品管理者」角色综合三方发言做七维
评分和红黄绿灯裁决——三方提出的真实问题会实打实影响评分。

设计:分数与灯色全部由脚本计算,LLM 只写叙事不手算,保证「问题→扣分→灯色」可审计。

七维:功能完整性 / 体验交互 / 技术风险 / 可测性 / 运营合规 / 数据口径 / 版本兼容
扣分:阻断 8 分、重要 4 分、一般 1 分(每维起评 100)
灯色:存在阻断问题 → 红灯;综合分 < 70 → 黄灯;否则绿灯

用法:
  python scripts/simulate_review.py --extract <三方发言.json>   # 结构校验
  python scripts/simulate_review.py --score <三方发言.json>      # 评分与灯色裁决
"""
import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402

ROLES = {"产品", "技术", "测试"}
DIMENSIONS = ["功能完整性", "体验交互", "技术风险", "可测性", "运营合规", "数据口径", "版本兼容"]
SEVERITY_DEDUCT = {"阻断": 8, "重要": 4, "一般": 1}
VALID_SEVERITY = set(SEVERITY_DEDUCT)
ROLE_DIMENSION = {"产品": ("功能完整性", "体验交互"), "技术": ("技术风险", "版本兼容"), "测试": ("可测性",)}


def extract(reviews):
    """校验三方发言的结构:每角色 issues[] 含 desc/type/severity/dimension。"""
    issues = []
    roles = reviews.get("roles", {})
    for role in ROLES:
        if role not in roles:
            issues.append(f"缺少「{role}」角色发言")
            continue
        arr = roles[role].get("issues", [])
        if not arr:
            issues.append(f"「{role}」未提出问题(评审会应有真实质疑)")
        for i, e in enumerate(arr):
            if not e.get("desc"):
                issues.append(f"{role}.issues[{i}] 缺少 desc")
            if e.get("severity") not in VALID_SEVERITY:
                issues.append(f"{role}.issues[{i}] severity 非法:{e.get('severity')},应为 {sorted(VALID_SEVERITY)}")
            if e.get("dimension") not in DIMENSIONS:
                issues.append(f"{role}.issues[{i}] dimension 非法:{e.get('dimension')},应为 {DIMENSIONS}")
    return {"pass": not issues, "issues": issues}


def score(reviews):
    """七维评分与红黄绿灯裁决。"""
    errs = extract(reviews)
    if not errs["pass"]:
        return {"pass": False, "issues": errs["issues"]}

    dim_scores = {d: 100 for d in DIMENSIONS}
    deductions = []
    for role, payload in reviews["roles"].items():
        for e in payload.get("issues", []):
            dim = e["dimension"]
            deduct = SEVERITY_DEDUCT[e["severity"]]
            dim_scores[dim] -= deduct
            deductions.append({
                "role": role,
                "desc": e["desc"],
                "severity": e["severity"],
                "dimension": dim,
                "deducted": deduct,
            })

    total = round(sum(dim_scores.values()) / len(DIMENSIONS))
    any_blocker = any(d["severity"] == "阻断" for d in deductions)
    light = "红灯" if any_blocker else ("黄灯" if total < 70 else "绿灯")
    return {
        "pass": True,
        "dimensions": dim_scores,
        "total": total,
        "light": light,
        "deductions": deductions,
    }


def main():
    common.ensure_utf8()
    parser = argparse.ArgumentParser(description="PM Agent PRD 模拟评审")
    parser.add_argument("--extract", metavar="FILE", help="三方发言结构校验")
    parser.add_argument("--score", metavar="FILE", help="七维评分与灯色裁决")
    args = parser.parse_args()

    if args.extract:
        data = common.read_json(args.extract)
        print(json.dumps(extract(data), ensure_ascii=False, indent=2))
        sys.exit(0 if extract(data)["pass"] else 1)
    elif args.score:
        data = common.read_json(args.score)
        print(json.dumps(score(data), ensure_ascii=False, indent=2))
        sys.exit(0 if score(data)["pass"] else 1)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
