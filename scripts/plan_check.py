# -*- coding: utf-8 -*-
"""PM Agent 复现 — 工程链路 1:Writing Plan 校验(plan_check.py)。

对应原系统「Writing Plan(写前)」:写 PRD 前生成结构化写作计划,明确需求按哪类
写法拆解、哪些问题必须 PM 确认、哪些 LLM 可以假设、哪些需要技术确认;只有经过
脚本校验通过,才允许写方向稿和完整 PRD。

三项可复现判定:
  1. 结构:需求类型合法、features 非空、三类问题数组非空且每条含{问题,原因}
  2. 覆盖:plan.features 必须覆盖 BRD 的全部关键功能点(token 重叠 ≥ 0.6)
  3. 分类合理性:must_pm 含决策词、can_assume 不得含决策词、needs_tech 含技术词

用法:
  python scripts/plan_check.py --plan workspace/<案例>/writing_plan.json --brd <brd.md>
退出码 0 = 通过,非 0 = 不通过(issues 会给出每项不合格原因)。
"""
import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import brd_check  # noqa: E402
import common  # noqa: E402

REQ_TYPES = {"新功能", "功能优化", "运营活动", "接口数据类"}

DECISION_WORDS = ["拍板", "口径", "取舍", "预算", "决定", "确认", "上线时间", "范围"]
TECH_WORDS = ["接口", "性能", "兼容", "并发", "数据量", "耗时", "延迟", "成功率", "风控", "稳定性", "耗时"]


def _question_text(entry):
    """兼容中文/英文键。"""
    return entry.get("问题") or entry.get("question") or json.dumps(entry, ensure_ascii=False)


def check_structure(plan):
    issues = []
    if plan.get("requirement_type") not in REQ_TYPES:
        issues.append({"check": "结构", "detail": f"需求类型应为 {sorted(REQ_TYPES)},当前:{plan.get('requirement_type')}"})
    features = plan.get("features", [])
    if not features or not isinstance(features, list):
        issues.append({"check": "结构", "detail": "features 不能为空"})
    else:
        for i, f in enumerate(features):
            if not f.get("name"):
                issues.append({"check": "结构", "detail": f"features[{i}] 缺少 name"})
    q = plan.get("questions", {})
    for key in ("must_pm", "can_assume", "needs_tech"):
        arr = q.get(key, [])
        if not arr:
            issues.append({"check": "结构", "detail": f"questions.{key} 不能为空(缺口问题必须三分类)"})
        else:
            for i, e in enumerate(arr):
                if not _question_text(e) or not (e.get("原因") or e.get("reason")):
                    issues.append({"check": "结构", "detail": f"questions.{key}[{i}] 必须含问题与原因"})
    return issues


def check_coverage(plan, brd_text):
    issues = []
    key_points = brd_check.extract_key_points(brd_text)
    if not key_points:
        return issues  # BRD 无关键点可核时跳过
    features = plan.get("features", [])
    names = [f.get("name", "") for f in features]
    for kp in key_points:
        if not any(common.token_overlap(kp, n, 0.6) >= 0.6 for n in names):
            issues.append({"check": "覆盖", "detail": f"BRD 关键功能点「{kp}」未被 writing_plan.features 覆盖"})
    return issues


def check_categories(plan):
    issues = []
    q = plan.get("questions", {})
    for e in q.get("must_pm", []):
        t = _question_text(e)
        if not any(w in t for w in DECISION_WORDS):
            issues.append({"check": "分类", "detail": f"must_pm「{t[:40]}」缺少决策词({DECISION_WORDS}),不像必须 PM 拍板的问题"})
    for e in q.get("can_assume", []):
        t = _question_text(e)
        if any(w in t for w in DECISION_WORDS):
            issues.append({"check": "分类", "detail": f"can_assume「{t[:40]}」含决策词,应归入 must_pm"})
    for e in q.get("needs_tech", []):
        t = _question_text(e)
        if not any(w in t for w in TECH_WORDS):
            issues.append({"check": "分类", "detail": f"needs_tech「{t[:40]}」缺少技术词({TECH_WORDS}),不像需要技术同学确认的问题"})
    return issues


def check(plan, brd_text):
    issues = []
    issues += check_structure(plan)
    issues += check_coverage(plan, brd_text)
    issues += check_categories(plan)
    return {"pass": len(issues) == 0, "issues": issues}


def main():
    common.ensure_utf8()
    parser = argparse.ArgumentParser(description="PM Agent Writing Plan 校验")
    parser.add_argument("--plan", required=True, help="writing_plan.json 路径")
    parser.add_argument("--brd", required=True, help="BRD 文件路径")
    args = parser.parse_args()

    plan = common.read_json(args.plan)
    brd_text = brd_check.read_input(args.brd)
    result = check(plan, brd_text)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["pass"] else 1)


if __name__ == "__main__":
    main()
