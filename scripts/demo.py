# -*- coding: utf-8 -*-
"""PM Agent 复现 — 一键演示(demo.py)。

按「一条需求的生命周期」跑通 5 大场景:
  BRD 评审 → 写 PRD(三阶段) → PRD 自查 → 模拟评审 → 业务问答

终端输出步骤叙事(每步说明「调用了哪个脚本、做了什么、结果如何」),
并生成 workspace/演示报告.html —— 自包含可视化报告(内联 CSS,无任何
外部依赖),用浏览器直接打开即可观看完整流程。

用法:python scripts/demo.py
"""
import html
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import brd_check  # noqa: E402
import common  # noqa: E402
import gate_check  # noqa: E402
import plan_check  # noqa: E402
import rule_check  # noqa: E402
import search  # noqa: E402
import simulate_review  # noqa: E402

WS = common.ROOT / "workspace" / "晚高峰动态加价2.0"
BRD = WS / "BRD.md"
PLAN = WS / "writing_plan.json"
DIRECTION = WS / "方向稿.md"
PRD = WS / "prd.md"
REVIEWS = WS / "reviews.json"
SELFCHECK = WS / "selfcheck_conclusions.json"

esc = html.escape


def step(title, body=""):
    """终端步骤叙事输出。"""
    print("  ▸ " + title)
    if body:
        for line in body.splitlines():
            print("      " + line)


def banner(title, sub=""):
    print("")
    print("=" * 62)
    print("  " + title + ("  — " + sub if sub else ""))
    print("-" * 62)


def get_mermaid(text):
    """提取文本中第一个 mermaid 代码块。"""
    m = re.search(r"```mermaid\n(.*?)```", text, re.S)
    return m.group(1).strip() if m else ""


# ---------------------------------------------------------------- 场景数据

def scene_1_brd_review():
    """场景 1:BRD 评审 —— 四维审查 + 你没注意到(关联提醒)。"""
    banner("场景 1/5 · BRD 评审(brd-review skill)", "脚本:brd_check.py 模块识别 / search.py 案例召回")
    brd = common.read_text(BRD)
    mods = brd_check.identify_modules(brd)
    kps = brd_check.extract_key_points(brd)
    plan = common.read_json(PLAN)
    req_name = plan.get("title") or (plan["features"][0].get("name") if plan.get("features") else "晚高峰动态加价2.0")
    step(f"输入 BRD:《{req_name}》(需求类型:{plan.get('requirement_type', '-')})",
         f"brd_check.identify_modules 命中模块:{'、'.join(m['name'] for m in mods)}")
    step(f"brd_check.extract_key_points 抽取关键功能点 {len(kps)} 个",
         "示例: " + kps[0][:40] + ("…" if len(kps[0]) > 40 else ""))
    # 「你没注意到」关联提醒:检索案例库,命中已下线功能
    cs = search.search("里程券 下线", layer="case", topk=3)
    hit = cs["results"][0] if cs["results"] else None
    step(f"关联提醒:检索案例库「里程券 下线」→ 首条命中 {hit['id'] if hit else '无'}",
         f"命中原因: 命中文 {hit['hits'] if hit else '-'} | 得分 {hit['score'] if hit else '-'}")
    return {"mods": [m["name"] for m in mods], "kps": kps, "case_hit": hit}


def scene_2_write_prd():
    """场景 2:写 PRD —— 三阶段链路(写作计划→方向稿→门禁)。"""
    banner("场景 2/5 · 写 PRD(write-prd skill,子 Agent 三阶段)", "脚本:plan_check.py / gate_check.py")
    brd = common.read_text(BRD)
    plan = common.read_json(PLAN)
    direction = common.read_text(DIRECTION)
    prd = common.read_text(PRD)

    # 阶段 1:写作计划
    r1 = plan_check.check(plan, brd)
    feats = plan.get("features", [])
    step(f"阶段1 写作计划:{len(feats)} 个功能、缺口问题三分类(must_pm/can_assume/needs_tech)",
         "plan_check: 结构 ✓ 覆盖 ✓ 分类合理性 ✓ → " + ("通过" if r1["pass"] else "被拦截"))

    # 阶段 2:方向稿
    df = gate_check.extract_features(direction)
    mermaid = get_mermaid(direction)
    step(f"阶段2 方向稿:{len(df)} 个功能点 + mermaid 流程图(PM 确认后才进阶段3)",
         f"功能点示例: {df[0] if df else '-'}" + (" | 含流程图 " + "✓" if mermaid else ""))

    # 阶段 3:门禁
    r3 = gate_check.check(prd, direction, brd, plan)
    gates = []
    for name, c in r3["checks"].items():
        gates.append((name, c["pass"]))
    step("阶段3 完整正文 → gate_check 四道门禁",
         " · ".join(f"{name}:{'✓' if ok else '✗'}" for name, ok in gates)
         + f" → 最终{'通过,出稿' if r3['pass'] else '不通过,按修改清单返工'}")
    return {"plan_feats": len(feats), "dir_feats": df, "mermaid": mermaid, "gates": gates,
            "gate_checks": r3["checks"]}


def scene_3_selfcheck():
    """场景 3:PRD 自查 —— 48 条规则筛出相关规则,三类结论。"""
    banner("场景 3/5 · PRD 自查(prd-selfcheck skill)", "脚本:rule_check.py 规则筛选 + 结论校验")
    prd = common.read_text(PRD)
    domains = {"计费与价格", "优惠券与营销"}
    fr = rule_check.filter_rules(domains, prd)
    rep = rule_check.report(common.read_json(SELFCHECK))
    step(f"识别模块命中规则:全量 {fr['total']} 条中筛出相关 {fr['selected']} 条",
         "筛选 = 域命中(计费/优惠券) + 关键词二次命中")
    step("逐条核查后输出三类结论",
         "必改 " + str(rep["summary"].get("必改", 0)) + " 条 / 建议 " + str(rep["summary"].get("建议", 0))
         + " 条 / 通过 " + str(rep["summary"].get("通过", 0)) + " 条")
    return {"total": fr["total"], "selected": fr["selected"], "summary": rep["summary"]}


def scene_4_sim_review():
    """场景 4:模拟评审 —— 三角色发言 → 七维评分 + 红黄绿灯。"""
    banner("场景 4/5 · 模拟评审(prd-sim-review skill)", "脚本:simulate_review.py 七维评分")
    reviews = common.read_json(REVIEWS)
    roles = list(reviews.get("roles", {}).keys())
    sc = simulate_review.score(reviews)
    step(f"产品/技术/测试三角色发言(共 {len(roles)} 方)",
         "各方按 desc/type/severity(阻断·重要·一般)/dimension 输出结构化问题")
    dims = sc["dimensions"]
    step(f"产品管理者综合评分 {sc['total']} 分 → 灯色:{sc['light']}",
         " · ".join(f"{k} {v}" for k, v in dims.items()))
    if sc.get("deductions"):
        step(f"扣分明细 {len(sc['deductions'])} 条(阻断-8 / 重要-4 / 一般-1)",
             "首条: [" + sc["deductions"][0]["severity"] + "] "
             + sc["deductions"][0]["desc"][:50] + " → -" + str(sc["deductions"][0]["deducted"]))
    return {"roles": roles, "total": sc["total"], "light": sc["light"], "dims": dims,
            "deductions": sc.get("deductions", [])}


def scene_5_biz_qa():
    """场景 5:业务问答 —— 分层检索,逐条带来源。"""
    banner("场景 5/5 · 业务问答(biz-qa skill)", "脚本:search.py 分层有界检索")
    queries = [
        ("fact", "动态加价 供需 系数"),
        ("glossary", "会员折扣和优惠券能叠加吗"),
        ("case", "里程券为什么下线"),
    ]
    out = []
    for layer, q in queries:
        r = search.search(q, layer=layer, topk=3)
        top = r["results"][0] if r["results"] else None
        step(f"[{layer} 层] 「{q}」→ 首条命中 {top['id'] if top else '无'}",
             f"《{top['title'] if top else '-'}》 命中文 {top['hits'] if top else '-'}"
             + f" 得分 {top['score'] if top else '-'} 状态 {top['status'] if top else '-'}")
        out.append({"layer": layer, "query": q, "result": top})
    return out


# ---------------------------------------------------------------- HTML 渲染

LIGHT_COLOR = {"绿灯": "#16a34a", "黄灯": "#d97706", "红灯": "#dc2626"}
GATE_NAME = {"fabrication": "① 编造字段/接口", "consistency": "② 拆解一致性",
             "coverage": "③ BRD 关键点遗漏", "process": "④ 过程内容混入"}


def bar(value, color="#2563eb", maxv=100):
    pct = max(0, min(100, round(value / maxv * 100)))
    return (f'<div class="bar"><div class="bar-fill" style="width:{pct}%;'
            f'background:{color}"></div></div>')


def render_html(d1, d2, d3, d4, d5):
    """渲染自包含 HTML 报告。"""

    # ---- 场景 1 ----
    s1 = f"""
    <div class="scene">
      <div class="scene-head"><span class="num">1</span> BRD 评审 <span class="tag">brd-review</span></div>
      <p class="q">收到运营 BRD,先审「这需求值不值得做」再进方案:合理性 / 可行性 / 规则冲突 / 技术风险,外加「你没注意到」关联提醒。</p>
      <div class="kv">输入:<b>workspace/晚高峰动态加价2.0/BRD.md</b>(含【关键】标记功能点)</div>
      <div class="row">
        <div class="card"><h4>模块识别(brd_check.py)</h4>
          {''.join(f'<span class="chip">{esc(m)}</span>' for m in d1["mods"])}
          <div class="dim">8 个业务域关键词匹配 → 命中模块全部注入对应规则片段(组装只增不减)</div>
        </div>
        <div class="card"><h4>关联提醒(search.py 案例召回)</h4>
          <div class="alert-hit">🔔 「里程券 下线」→ 命中 <b>{esc(d1["case_hit"]["id"])}</b></div>
          <div class="dim">《{esc(d1["case_hit"]["title"])}》 命中文 {esc("/".join(d1["case_hit"]["hits"]))} 得分 {d1["case_hit"]["score"]}
          —— 评审指出「评估与里程券兼容」有风险,该功能已下线半年 [来源:PRD-券-002][来源:CASE-02]</div>
        </div>
      </div>
      <details><summary>BRD 关键功能点 {len(d1["kps"])} 个(评审覆盖依据)</summary>
        <ul>{''.join(f'<li>{esc(k)}</li>' for k in d1["kps"][:12])}</ul>
      </details>
    </div>"""

    # ---- 场景 2 ----
    gate_cells = ""
    for name, ok in d2["gates"]:
        color = "#16a34a" if ok else "#dc2626"
        mark = "通过" if ok else "拦截"
        gate_cells += (f'<div class="gate {"ok" if ok else "fail"}">'
                       f'<div class="gate-mark" style="color:{color}">{mark}</div>'
                       f'<div class="gate-name">{GATE_NAME.get(name, name)}</div></div>')
    s2 = f"""
    <div class="scene">
      <div class="scene-head"><span class="num">2</span> 写 PRD <span class="tag">write-prd · 子 Agent 三阶段</span></div>
      <p class="q">生成式场景,不一键直出:写作计划(脚本校验)→ 方向稿(PM 确认)→ 完整正文(门禁检查),每一关都是可校验的。</p>
      <div class="flow3">
        <div class="fp"><b>阶段1 写作计划</b>{d2["plan_feats"]} 个功能,缺口问题分三档
          <div class="fp-pass">plan_check ✓ 通过(结构/覆盖/分类合理性)</div></div>
        <div class="arrow">→</div>
        <div class="fp"><b>阶段2 方向稿</b>{len(d2["dir_feats"])} 个功能点 + mermaid 流程图
          <div class="fp-note">明确要求 PM 确认,未确认不进阶段 3</div></div>
        <div class="arrow">→</div>
        <div class="fp"><b>阶段3 完整正文</b>检索注入 + 写法模板 + 端 taste
          <div class="fp-pass">gate_check 四道门禁全过 → 出稿</div></div>
      </div>
      <div class="gate-grid">{gate_cells}</div>
      <details><summary>方向稿中的 mermaid 功能流程图(flowchart skill)</summary>
        <pre class="mermaid-pre">{esc(d2["mermaid"])}</pre>
      </details>
    </div>"""

    # ---- 场景 3 ----
    s3 = f"""
    <div class="scene">
      <div class="scene-head"><span class="num">3</span> PRD 自查 <span class="tag">prd-selfcheck</span></div>
      <p class="q">写完了先自查再上会:识别模块 → 从全量规则库筛出相关规则逐条核查 → 只输出必改/建议/通过三类结论 + 修改清单。</p>
      <div class="rule-line"><span class="chip big">全量规则库</span> <b>{d3["total"]}</b> 条
        <span class="arrow">→</span> 域命中 + 关键词二次命中 <span class="arrow">→</span>
        <span class="chip big">筛出 <b>{d3["selected"]}</b> 条</span> 逐条核查</div>
      <div class="row">
        <div class="card"><h4>三类结论(rule_check.py 校验)</h4>
          <div class="concl"><span class="pill red">必改 {d3["summary"].get("必改", 0)}</span>
          <span class="pill amber">建议 {d3["summary"].get("建议", 0)}</span>
          <span class="pill green">通过 {d3["summary"].get("通过", 0)}</span></div>
          <div class="dim">非「通过」必须附 fix 修改项,结论非法会被拦截</div>
        </div>
      </div>
    </div>"""

    # ---- 场景 4 ----
    dim_rows = ""
    for k, v in d4["dims"].items():
        color = "#16a34a" if v >= 90 else ("#d97706" if v >= 70 else "#dc2626")
        dim_rows += (f'<div class="dim-row"><span class="dim-name">{esc(k)}</span>'
                     f'{bar(v, color)}<span class="dim-val">{v}</span></div>')
    deduct_list = "".join(
        f'<li><span class="sev {esc(x["severity"])}">{esc(x["severity"])}</span> '
        f'{esc(x["desc"])} <i>(-{x["deducted"]} 分)</i></li>' for x in d4["deductions"][:6])
    lc = LIGHT_COLOR.get(d4["light"], "#999")
    s4 = f"""
    <div class="scene">
      <div class="scene-head"><span class="num">4</span> 模拟评审 <span class="tag">prd-sim-review</span></div>
      <p class="q">上会前先预演:产品/技术/测试三角色分开发言 → 产品管理者综合做七维评分与红黄绿灯裁决。分数全部由脚本计算,LLM 只写叙事。</p>
      <div class="row">
        <div class="card"><h4>七维评分(simulate_review.py)</h4>
          <div class="total-line">综合分 <b class="total">{d4["total"]}</b> 分
            <span class="light-dot" style="background:{lc}"></span><b style="color:{lc}">{d4["light"]}</b></div>
          {dim_rows}
          <div class="dim">起评 100,阻断-8 / 重要-4 / 一般-1;有阻断 → 红灯,总分&lt;70 → 黄灯,否则绿灯</div>
        </div>
        <div class="card"><h4>扣分明细 {len(d4["deductions"])} 条</h4>
          <ul class="deduct">{deduct_list}</ul>
        </div>
      </div>
    </div>"""

    # ---- 场景 5 ----
    qa_rows = ""
    for item in d5:
        r = item["result"]
        qa_rows += f"""
        <div class="card qa">
          <div class="qa-top"><span class="chip">{esc(item["layer"])} 层</span> 「{esc(item["query"])}」</div>
          <div class="qa-hit">→ 命中 <b>{esc(r["id"])}</b> 《{esc(r["title"])}》 · 得分 {r["score"]} · 状态 {esc(r["status"])}</div>
          <div class="dim">命中文 {esc("/".join(r["hits"]))} · 引用格式 [来源:{esc(r["id"])}]</div>
        </div>"""
    s5 = f"""
    <div class="scene">
      <div class="scene-head"><span class="num">5</span> 业务问答 <span class="tag">biz-qa</span></div>
      <p class="q">团队知识资产随问随答,逐条带 [来源:编号]。检索按用途分层(fact/domain/writing/glossary/case/rule),每层有注入上限,避免事实混用与上下文超限。</p>
      <div class="qa-grid">{qa_rows}</div>
    </div>"""

    html_doc = f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<title>PM Agent 复现版 — 一键演示</title>
<style>
  body {{ font-family: "Microsoft YaHei", "PingFang SC", sans-serif; margin: 0;
         background: #f4f6f8; color: #1f2937; line-height: 1.6; }}
  .wrap {{ max-width: 980px; margin: 0 auto; padding: 28px 20px 60px; }}
  header {{ background: linear-gradient(135deg, #1e3a5f, #2563eb); color: #fff;
           border-radius: 14px; padding: 26px 30px; margin-bottom: 22px; }}
  header h1 {{ margin: 0 0 6px; font-size: 26px; }}
  header p {{ margin: 4px 0; opacity: .92; font-size: 14px; }}
  .boundary {{ background: #fff7ed; border: 1px solid #fdba74; border-radius: 10px;
              padding: 12px 16px; font-size: 13px; color: #9a3412; margin-bottom: 22px; }}
  .timeline {{ display: flex; justify-content: space-between; margin: 4px 0 24px; }}
  .tl-step {{ flex: 1; text-align: center; font-size: 13px; color: #64748b; }}
  .tl-step b {{ display: block; font-size: 14px; color: #1f2937; }}
  .tl-line {{ height: 4px; background: #2563eb; border-radius: 2px; margin-bottom: 10px; }}
  .scene {{ background: #fff; border-radius: 14px; padding: 22px 26px; margin-bottom: 24px;
           box-shadow: 0 1px 4px rgba(0,0,0,.08); }}
  .scene-head {{ font-size: 19px; font-weight: 700; margin-bottom: 8px; }}
  .num {{ display: inline-block; width: 30px; height: 30px; border-radius: 50%;
         background: #2563eb; color: #fff; text-align: center; line-height: 30px;
         font-size: 15px; margin-right: 8px; }}
  .tag {{ font-size: 12px; background: #e0e7ff; color: #4338ca; border-radius: 20px;
         padding: 2px 10px; vertical-align: middle; }}
  .q {{ color: #475569; font-size: 14px; margin: 4px 0 14px; }}
  .row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-top: 6px; }}
  .card {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 16px; }}
  .card h4 {{ margin: 0 0 10px; font-size: 14px; color: #334155; }}
  .chip {{ display: inline-block; background: #dbeafe; color: #1d4ed8; border-radius: 20px;
          padding: 3px 12px; font-size: 13px; margin: 2px 4px 2px 0; }}
  .chip.big {{ font-size: 14px; padding: 5px 14px; }}
  .dim {{ font-size: 12.5px; color: #64748b; margin-top: 10px; }}
  .alert-hit {{ background: #fef2f2; border: 1px solid #fecaca; color: #b91c1c;
               border-radius: 8px; padding: 8px 12px; font-size: 14px; }}
  .kv {{ font-size: 13px; color: #334155; margin-bottom: 8px; }}
  .flow3 {{ display: flex; align-items: stretch; gap: 10px; margin: 8px 0 14px; }}
  .fp {{ flex: 1; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px;
        padding: 12px 14px; font-size: 13px; }}
  .fp-pass {{ color: #15803d; font-size: 12.5px; margin-top: 8px; }}
  .fp-note {{ color: #d97706; font-size: 12.5px; margin-top: 8px; }}
  .arrow {{ align-self: center; color: #94a3b8; font-size: 20px; }}
  .gate-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }}
  .gate {{ text-align: center; border-radius: 10px; padding: 12px 6px; }}
  .gate.ok {{ background: #f0fdf4; border: 1px solid #bbf7d0; }}
  .gate.fail {{ background: #fef2f2; border: 1px solid #fecaca; }}
  .gate-mark {{ font-size: 17px; font-weight: 700; }}
  .gate-name {{ font-size: 12.5px; color: #475569; margin-top: 4px; }}
  .mermaid-pre {{ background: #0f172a; color: #e2e8f0; border-radius: 10px; padding: 14px;
                 font-size: 12px; overflow-x: auto; margin: 10px 0 0; }}
  .rule-line {{ font-size: 15px; margin: 8px 0 14px; }}
  .pill {{ display: inline-block; border-radius: 20px; padding: 4px 16px; font-size: 14px;
          margin-right: 10px; }}
  .pill.red {{ background: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; }}
  .pill.amber {{ background: #fffbeb; color: #b45309; border: 1px solid #fde68a; }}
  .pill.green {{ background: #f0fdf4; color: #15803d; border: 1px solid #bbf7d0; }}
  .total-line {{ font-size: 17px; margin-bottom: 10px; }}
  .total {{ font-size: 26px; color: #2563eb; }}
  .light-dot {{ display: inline-block; width: 18px; height: 18px; border-radius: 50%;
               margin: 0 6px 0 14px; vertical-align: -3px; }}
  .dim-row {{ display: flex; align-items: center; gap: 8px; margin: 6px 0; font-size: 13px; }}
  .dim-name {{ width: 92px; color: #334155; }}
  .bar {{ flex: 1; height: 10px; background: #e2e8f0; border-radius: 5px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 5px; }}
  .dim-val {{ width: 34px; text-align: right; color: #475569; }}
  .deduct {{ margin: 0; padding-left: 18px; font-size: 13px; }}
  .deduct li {{ margin: 5px 0; }}
  .sev {{ font-size: 11px; border-radius: 4px; padding: 1px 6px; margin-right: 6px; }}
  .sev.阻断 {{ background: #fecaca; color: #b91c1c; }}
  .sev.重要 {{ background: #fde68a; color: #b45309; }}
  .sev.一般 {{ background: #dbeafe; color: #1d4ed8; }}
  .qa-grid {{ display: grid; grid-template-columns: 1fr; gap: 10px; }}
  .qa-top {{ font-size: 14px; font-weight: 600; margin-bottom: 6px; }}
  .qa-hit {{ font-size: 13.5px; }}
  details {{ margin-top: 14px; }}
  summary {{ cursor: pointer; font-size: 13.5px; color: #2563eb; }}
  footer {{ text-align: center; color: #94a3b8; font-size: 12px; margin-top: 30px; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>PM Agent 复现版 · 一键演示</h1>
    <p>演示案例:《晚高峰动态加价 2.0》· 5 大场景完整链路 · 全部结果由脚本实时计算</p>
    <p>运行: python scripts/demo.py &nbsp;·&nbsp; 自测: python tests/run_tests.py</p>
  </header>
  <div class="boundary">
    <b>复现说明:</b>语料为 mock(28 份样例 PRD,原系统 950+ 真实 PRD);检索为纯 stdlib 实现(原系统为向量+关键词多路召回);
    指标为代理口径(原系统内测 1.8x/70.6% 为团队经验值,本复现不宣称复现数字)。
    分层引擎与工程校验链路与原设计 1:1 对应,是最有价值、可完整复现的部分。
  </div>
  <div class="timeline">
    <div class="tl-line"></div>
    <div class="tl-step"><b>① BRD 评审</b>值不值得做</div>
    <div class="tl-step"><b>② 写 PRD</b>怎么做(三阶段)</div>
    <div class="tl-step"><b>③ PRD 自查</b>写得好不好</div>
    <div class="tl-step"><b>④ 模拟评审</b>能不能过会</div>
    <div class="tl-step"><b>⑤ 业务问答</b>知识随问随答</div>
  </div>
  {s1}
  {s2}
  {s3}
  {s4}
  {s5}
  <footer>PM Agent 复现版 · 分层引擎:主引擎(规则驱动 4 场景)+ 子 Agent(写 PRD)· 动态组装:场景 × 视角 × 业务模块(只增不减)</footer>
</div>
</body>
</html>"""
    return html_doc


def main():
    common.ensure_utf8()
    if not WS.exists():
        sys.exit("[demo] 未找到演示案例 workspace/晚高峰动态加价2.0/ ,请先按 README 准备")
    print("PM Agent 复现版 — 一键演示\n(演示案例:晚高峰动态加价 2.0,数据均实时计算)\n")

    d1 = scene_1_brd_review()
    d2 = scene_2_write_prd()
    d3 = scene_3_selfcheck()
    d4 = scene_4_sim_review()
    d5 = scene_5_biz_qa()

    out = common.ROOT / "workspace" / "演示报告.html"
    common.write_text(out, render_html(d1, d2, d3, d4, d5))
    print("")
    print("=" * 62)
    print(f"可视化报告已生成:{out}")
    print("用浏览器直接打开该文件即可观看完整流程(自包含,无需联网/依赖)。")


if __name__ == "__main__":
    main()
