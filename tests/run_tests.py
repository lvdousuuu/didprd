# -*- coding: utf-8 -*-
"""PM Agent 复现 — 自测(端到端验收的自动化部分)。

覆盖:BRD 解析(模块识别/关键点)、Writing Plan 校验(通过/拦截)、门禁检查
(通过/编造/过程混入/BRD遗漏 四类)、有界检索(三层召回)、规则筛选与结论校验、
模拟评审(绿灯/红灯/结构校验)。

用法:python tests/run_tests.py
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import brd_check  # noqa: E402
import common  # noqa: E402
import gate_check  # noqa: E402
import kb  # noqa: E402
import plan_check  # noqa: E402
import rule_check  # noqa: E402
import search  # noqa: E402
import simulate_review  # noqa: E402

FIX = common.ROOT / "tests" / "fixtures"
results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    mark = "PASS" if cond else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail and not cond else ""))


def load(name):
    p = FIX / name
    if p.suffix == ".json":
        return common.read_json(p)
    return common.read_text(p)


def main():
    common.ensure_utf8()
    print("== 0. 重建索引 ==")
    kb.build_index()

    brd = load("brd_demo.md")
    direction = load("direction_ok.md")
    plan_ok = load("plan_ok.json")
    plan_bad = load("plan_bad.json")
    prd_ok = load("prd_ok.md")

    print("\n== 1. BRD 解析 ==")
    kps = brd_check.extract_key_points(brd)
    check("BRD 关键功能点抽取 ≥ 8 个", len(kps) >= 8, f"实际 {len(kps)}: {kps}")
    mods = {m["name"] for m in brd_check.identify_modules(brd)}
    check("BRD 模块识别含计费与价格", "计费与价格" in mods, f"命中 {mods}")
    check("BRD 模块识别含优惠券与营销", "优惠券与营销" in mods, f"命中 {mods}")

    print("\n== 2. Writing Plan 校验 ==")
    r = plan_check.check(plan_ok, brd)
    check("合格写作计划通过", r["pass"], json.dumps(r["issues"], ensure_ascii=False))
    r = plan_check.check(plan_bad, brd)
    check("不合格写作计划被拦截(类型/features/分类)", not r["pass"],
          json.dumps(r["issues"], ensure_ascii=False)[:200])

    print("\n== 3. 门禁检查 ==")
    df = gate_check.extract_features(direction + "\n### 功能流程图\n### 业务时序图\n")
    check("功能点提取过滤流程图/时序图章节", "功能流程图" not in df and "业务时序图" not in df and len(df) >= 6,
          f"误提取: {[f for f in df if '流程' in f or '时序' in f]}")
    g = gate_check.check(prd_ok, direction, brd, plan_ok)
    check("合格 PRD 门禁四项全过", g["pass"],
          json.dumps({k: v for k, v in g["checks"].items()}, ensure_ascii=False)[:300])
    g = gate_check.check(load("prd_fabricated.md"), direction, brd, plan_ok)
    check("编造字段被拦截", not g["pass"] and not g["checks"]["fabrication"]["pass"],
          f"suspects={g['checks']['fabrication']['suspects']}")
    g = gate_check.check(load("prd_process_leak.md"), direction, brd, plan_ok)
    check("过程内容混入被拦截", not g["pass"] and not g["checks"]["process"]["pass"],
          json.dumps(g["checks"]["process"]["leaked"], ensure_ascii=False)[:200])
    g = gate_check.check(load("prd_missing_brd.md"), direction, brd, plan_ok)
    check("BRD 关键点遗漏被拦截", not g["pass"] and not g["checks"]["coverage"]["pass"],
          f"missing={g['checks']['coverage']['missing']}")

    print("\n== 4. 有界检索 ==")
    s = search.search("会员折扣和优惠券能叠加吗", layer="glossary", topk=3)
    check("术语层召回含叠加规则相关", any(r["id"].startswith("GLO-") and ("叠加" in r["hits"] or "会员折扣" in r["hits"]) for r in s["results"]),
          json.dumps([r["id"] for r in s["results"]]))
    s = search.search("动态加价 供需 系数", layer="fact", topk=3)
    check("事实层首条命中 PRD-计费-001", s["results"][0]["id"] == "PRD-计费-001",
          [r["id"] for r in s["results"]][:3])
    s = search.search("里程券 下线", layer="case", topk=2)
    check("案例层首条命中 CASE-02", s["results"][0]["id"] == "CASE-02",
          [r["id"] for r in s["results"]])

    print("\n== 5. 规则筛选与结论校验 ==")
    fr = rule_check.filter_rules({"计费与价格"}, prd_ok)
    check("规则筛选 total=48", fr["total"] == 48, f"total={fr['total']}")
    check("规则筛选 selected ≥ 6", fr["selected"] >= 6, f"selected={fr['selected']}")
    rep = rule_check.report(load("conclusions_ok.json"))
    check("自查结论汇总(1必改/1建议/1通过)", rep["pass"] and rep["summary"]["必改"] == 1 and rep["summary"]["建议"] == 1,
          json.dumps(rep["summary"], ensure_ascii=False))
    rep = rule_check.report(load("conclusions_bad.json"))
    check("非法结论被拦截", not rep["pass"], json.dumps(rep["issues"], ensure_ascii=False))

    print("\n== 6. 模拟评审 ==")
    e = simulate_review.extract(load("reviews_ok.json"))
    check("三方发言结构校验通过", e["pass"], json.dumps(e["issues"], ensure_ascii=False))
    sc = simulate_review.score(load("reviews_ok.json"))
    check("绿灯且综合分 > 90", sc["pass"] and sc["light"] == "绿灯" and sc["total"] > 90,
          f"light={sc.get('light')} total={sc.get('total')}")
    sc = simulate_review.score(load("reviews_blocker.json"))
    check("阻断问题 → 红灯", sc["pass"] and sc["light"] == "红灯", f"light={sc.get('light')}")
    e = simulate_review.extract(load("reviews_bad.json"))
    check("结构非法被拦截(缺角色/非法维度)", not e["pass"], json.dumps(e["issues"], ensure_ascii=False))

    print("\n" + "=" * 40)
    failed = [n for n, ok, _ in results if not ok]
    print(f"共 {len(results)} 项,通过 {len(results) - len(failed)} 项,失败 {len(failed)} 项")
    if failed:
        print("失败项:", failed)
        sys.exit(1)
    print("全部通过 ✓")


if __name__ == "__main__":
    main()
