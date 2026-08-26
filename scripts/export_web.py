# -*- coding: utf-8 -*-
"""PM Agent 复现 — 导出零依赖前端检索演示(web/检索演示.html)。

同事环境无 Python、无 LLM API 时,无法运行 scripts/search.py。
本脚本把索引(index.json)+ 术语表(glossary.json)内嵌进单文件 HTML,
浏览器内用 JS 实现与 search.py 完全同逻辑的有界检索:
  倒排查词(术语表词权重 ×3)→ 0.7×关键词分 + 0.3×token 向量余弦 → topk
双击打开该 HTML 即可体验,无需任何环境。

用法:python scripts/export_web.py
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402

TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<title>PM Agent 有界检索演示(零依赖)</title>
<style>
  body { font-family: "Microsoft YaHei", "PingFang SC", sans-serif; margin: 0;
         background: #f4f6f8; color: #1f2937; line-height: 1.6; }
  .wrap { max-width: 900px; margin: 0 auto; padding: 26px 20px 60px; }
  header { background: linear-gradient(135deg, #1e3a5f, #2563eb); color: #fff;
           border-radius: 14px; padding: 22px 28px; margin-bottom: 16px; }
  header h1 { margin: 0 0 6px; font-size: 24px; }
  header p { margin: 4px 0; opacity: .92; font-size: 13.5px; }
  .boundary { background: #fff7ed; border: 1px solid #fdba74; border-radius: 10px;
              padding: 10px 16px; font-size: 12.5px; color: #9a3412; margin-bottom: 16px; }
  .searchbox { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }
  #q { flex: 1; min-width: 260px; padding: 11px 14px; font-size: 15px;
       border: 2px solid #dbe2ea; border-radius: 10px; outline: none; }
  #q:focus { border-color: #2563eb; }
  select, button { padding: 10px 14px; font-size: 14px; border-radius: 10px;
                   border: 2px solid #dbe2ea; background: #fff; cursor: pointer; }
  button.primary { background: #2563eb; color: #fff; border-color: #2563eb; }
  .presets { display: flex; gap: 8px; flex-wrap: wrap; margin: 4px 0 18px; }
  .preset { font-size: 12.5px; border: 1px solid #c7d2fe; color: #4338ca;
            background: #eef2ff; border-radius: 20px; padding: 4px 12px; cursor: pointer; }
  .preset:hover { background: #e0e7ff; }
  .meta { font-size: 12.5px; color: #64748b; margin: 6px 0 14px; }
  .result { background: #fff; border: 1px solid #e2e8f0; border-radius: 12px;
            padding: 14px 18px; margin-bottom: 12px; box-shadow: 0 1px 3px rgba(0,0,0,.05); }
  .result .top { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }
  .rid { font-family: Consolas, monospace; font-size: 13px; color: #1d4ed8; font-weight: 700; }
  .rtitle { font-size: 15.5px; font-weight: 600; }
  .badge { font-size: 11.5px; border-radius: 4px; padding: 1px 8px; }
  .badge.on { background: #dcfce7; color: #15803d; }
  .badge.off { background: #fee2e2; color: #b91c1c; }
  .badge.dom { background: #e0e7ff; color: #4338ca; }
  .score { margin-left: auto; font-size: 14px; color: #2563eb; font-weight: 700; }
  .scorebar { height: 5px; background: #e2e8f0; border-radius: 3px; margin: 8px 0;
              overflow: hidden; }
  .scorebar div { height: 100%; background: #2563eb; border-radius: 3px; }
  .hits { font-size: 12.5px; color: #475569; margin: 4px 0; }
  .hit { display: inline-block; background: #dbeafe; color: #1d4ed8; border-radius: 4px;
         padding: 0 7px; margin: 0 3px 3px 0; font-size: 12px; }
  .src { font-size: 11.5px; color: #94a3b8; margin-top: 4px; word-break: break-all; }
  details { font-size: 12.5px; color: #475569; margin-top: 6px; }
  summary { cursor: pointer; color: #2563eb; }
  .fields { font-family: Consolas, monospace; font-size: 12px; color: #334155;
            background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px;
            padding: 8px 10px; margin-top: 6px; }
  .empty { text-align: center; color: #94a3b8; padding: 40px 0; font-size: 14px; }
  footer { text-align: center; color: #94a3b8; font-size: 12px; margin-top: 26px; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>PM Agent 有界检索演示</h1>
    <p>纯浏览器运行(单文件、零依赖):倒排查词(术语表词权重 ×3)+ token 向量余弦 0.7/0.3 融合,与 scripts/search.py 完全同逻辑</p>
    <p>无需 Python、无需 API、无需联网 —— 双击本文件即可使用</p>
  </header>
  <div class="boundary"><b>复现说明:</b>语料为 mock(132 篇文档:28 份样例 PRD / 35 术语 / 48 规则 / 5 案例 / 8 领域总结 / 写法与品味);原系统为 950+ 真实 PRD 的向量+关键词多路召回,本演示为纯 stdlib/JS 复现,机制同构。</div>

  <div class="searchbox">
    <input id="q" type="text" placeholder="输入查询,如:会员折扣和优惠券能叠加吗">
    <select id="layer">
      <option value="glossary">术语层 glossary(黑话/易混淆)</option>
      <option value="fact">事实层 fact(历史 PRD)</option>
      <option value="case">案例层 case(踩坑事故)</option>
      <option value="rule">规则层 rule(评审 checklist)</option>
      <option value="domain">领域层 domain(领域总结)</option>
      <option value="writing">写法层 writing(优秀写法)</option>
      <option value="all">全部语料</option>
    </select>
    <select id="topk">
      <option value="3">3 条</option>
      <option value="5" selected>5 条</option>
      <option value="10">10 条</option>
    </select>
    <button class="primary" onclick="doSearch()">检索</button>
  </div>
  <div class="presets">
    <span style="font-size:12.5px;color:#94a3b8;align-self:center">试试:</span>
    <span class="preset" onclick="preset('glossary','会员折扣和优惠券能叠加吗')">会员折扣和优惠券能叠加吗</span>
    <span class="preset" onclick="preset('fact','动态加价 供需 系数')">动态加价 供需 系数</span>
    <span class="preset" onclick="preset('case','里程券 为什么下线')">里程券 为什么下线</span>
    <span class="preset" onclick="preset('rule','减免 计算顺序 兜底')">减免 计算顺序 兜底</span>
    <span class="preset" onclick="preset('domain','计费 演进')">计费 演进</span>
  </div>
  <div class="meta" id="meta"></div>
  <div id="results"></div>
  <footer>PM Agent 复现版 · 有界检索:按用途分层(layer 限定语料)、限制条数(topk)、引用格式 [来源:编号]</footer>
</div>

<script>
"use strict";
const IDX = /*__DATA__*/;

/* ---------- 与 scripts/common.py 对齐 ---------- */
const STOP = new Set("的 了 和 与 及 在 是 为 对 将 把 被 从 到 于 中 内 上 下 一个 这个 那个 进行 需要 可以 应该 必须 以及 或者 并且 通过 根据 我们 你们 他们 该 本 其 此 以 等 各 个 需求 功能 场景 用户 产品 设计 实现 提供 使用 包含 支持 相关 对应 如下 如下所示 如下表 见图".split(" "));
const GLOSS = IDX.glossary.slice().sort((a, b) => b.length - a.length);

function normalize(text) {
  let s = "";
  for (const ch of text) {
    const c = ch.codePointAt(0);
    s += (c >= 0xFF01 && c <= 0xFF5E) ? String.fromCharCode(c - 0xFEE0) : ch;
  }
  // 注意:JS 的 \W 匹配所有非 ASCII,而 Python 的 \W(Unicode 模式)不匹配中文。
  // 用白名单(中文/字母/数字/下划线)对齐 Python 行为。
  return s.toLowerCase().replace(/[^一-鿿a-z0-9_]+/g, "");
}

function tokens(text) {
  const t = normalize(text);
  const out = [];
  let i = 0;
  while (i < t.length) {
    let matched = null;
    for (const term of GLOSS) {
      if (t.startsWith(term, i)) { matched = term; break; }
    }
    if (matched) { out.push(matched); i += matched.length; continue; }
    const m = /^[a-z0-9]+/.exec(t.slice(i));
    if (m) { out.push(m[0]); i += m[0].length; continue; }
    const ch = t[i];
    if (ch >= "一" && ch <= "鿿") {
      if (i + 1 < t.length && t[i + 1] >= "一" && t[i + 1] <= "鿿") {
        out.push(t.slice(i, i + 2)); i += 1;
      } else { out.push(ch); i += 1; }
    } else { i += 1; }
  }
  return out.filter(x => !STOP.has(x));
}

function cosine(a, b) {
  let dot = 0, na = 0, nb = 0;
  for (const k in a) { if (b[k]) dot += a[k] * b[k]; na += a[k] * a[k]; }
  for (const k in b) nb += b[k] * b[k];
  return (na && nb) ? dot / (Math.sqrt(na) * Math.sqrt(nb)) : 0;
}

/* ---------- 与 scripts/search.py 对齐 ---------- */
const LAYER_CORPUS = { fact: "prd", domain: "domain", writing: "writing",
                       glossary: "glossary", case: "case", rule: "rule" };
const PREFIX = { prd: "PRD-", glossary: "GLO-", rule: "RULE-", case: "CASE-",
                 domain: "DOM-", writing: "WRI-" };

function search(query, layer, topk) {
  const docs = IDX.docs;
  const allIds = Object.keys(docs);
  const prefix = (layer && layer !== "all") ? PREFIX[LAYER_CORPUS[layer]] : "";
  const candidates = prefix ? allIds.filter(d => docs[d].id.startsWith(prefix)) : allIds;
  const qToks = tokens(query);
  if (!qToks.length) return { toks: [], results: [] };
  const glossSet = new Set(IDX.glossary);
  const kw = {}, hits = {};
  for (const t of qToks) {
    const w = glossSet.has(t) ? 3.0 : 1.0;
    const post = IDX.inverted[t] || {};
    for (const did in post) {
      if (prefix && !docs[did].id.startsWith(prefix)) continue;
      kw[did] = (kw[did] || 0) + w * post[did];
      (hits[did] = hits[did] || []).push(t);
    }
  }
  const maxKw = Math.max(1, ...Object.values(kw));
  const qVec = {};
  qToks.forEach(t => { qVec[t] = (qVec[t] || 0) + 1; });
  const results = [];
  for (const did of candidates) {
    const kwN = (kw[did] || 0) / maxKw;
    const v = cosine(qVec, IDX.vectors[did] || {});
    const score = 0.7 * kwN + 0.3 * v;
    if (score <= 0) continue;
    results.push({ id: docs[did].id, title: docs[did].title, domain: docs[did].domain,
                   status: docs[did].status, source: docs[did].source,
                   fields: docs[did].fields || [], hits: hits[did] || [],
                   score: Math.round(score * 10000) / 10000 });
  }
  results.sort((a, b) => b.score - a.score);
  return { toks: qToks, results: results.slice(0, topk) };
}

/* ---------- 渲染 ---------- */
function esc(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function render(r) {
  const hitHtml = r.hits.map(h => `<span class="hit">${esc(h)}</span>`).join("");
  const badge = r.status === "已下线"
    ? `<span class="badge off">已下线</span>`
    : `<span class="badge on">在线</span>`;
  return `<div class="result">
    <div class="top">
      <span class="rid">${esc(r.id)}</span><span class="rtitle">${esc(r.title)}</span>
      <span class="badge dom">${esc(r.domain || "-")}</span>${badge}
      <span class="score">${r.score.toFixed(4)}</span>
    </div>
    <div class="scorebar"><div style="width:${Math.round(r.score * 100)}%"></div></div>
    <div class="hits">命中文:${hitHtml || "<span style='color:#94a3b8'>无</span>"}</div>
    ${r.fields.length ? `<details><summary>字段表(${r.fields.length} 个)</summary>
      <div class="fields">${r.fields.map(esc).join(" · ")}</div></details>` : ""}
    <div class="src">${esc(r.source)}</div>
  </div>`;
}

function doSearch() {
  const q = document.getElementById("q").value.trim();
  const layer = document.getElementById("layer").value;
  const topk = parseInt(document.getElementById("topk").value, 10);
  const box = document.getElementById("results");
  const meta = document.getElementById("meta");
  if (!q) { box.innerHTML = `<div class="empty">输入查询词,点击「检索」</div>`; return; }
  const r = search(q, layer, topk);
  meta.innerHTML = `query「${esc(q)}」· layer ${esc(layer)} · topk ${topk}
    · 分词 [${r.toks.map(esc).join(", ")}] · 召回 ${r.results.length} 条`;
  box.innerHTML = r.results.length
    ? r.results.map(render).join("")
    : `<div class="empty">无命中 — 知识库未覆盖该查询(演示正确行为:明说未覆盖,不编造)</div>`;
}

function preset(layer, q) {
  document.getElementById("layer").value = layer;
  document.getElementById("q").value = q;
  doSearch();
}

document.getElementById("q").addEventListener("keydown", e => { if (e.key === "Enter") doSearch(); });
doSearch();
</script>
</body>
</html>
"""


def main():
    common.ensure_utf8()
    idx = common.read_json(common.ROOT / "knowledge" / ".index" / "index.json")
    gloss = common.read_json(common.ROOT / "knowledge" / "glossary.json")

    docs = {}
    for did, d in idx["docs"].items():
        path = d.get("path", "")
        rel = str(path).replace(str(common.ROOT), "").replace("\\", "/").lstrip("/")
        docs[did] = {
            "id": d["id"],
            "title": d["title"],
            "domain": d["domain"],
            "status": d.get("status", "在线"),
            "source": rel or "",
            "fields": d.get("fields", []),
        }

    data = {
        "version": idx.get("version", "?"),
        "docs": docs,
        "inverted": idx["inverted"],
        "vectors": idx["vectors"],
        "glossary": [g["term"] for g in gloss],
    }
    js_data = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    html = TEMPLATE.replace("/*__DATA__*/", js_data)

    out = common.ROOT / "web" / "检索演示.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    common.write_text(out, html)
    print(f"[export] 已生成 {out} ({len(html) // 1024} KB,单文件零依赖)")
    print(f"[export] 文档 {len(docs)} 篇 · 倒排词条 {len(idx['inverted'])} · 术语 {len(data['glossary'])}")


if __name__ == "__main__":
    main()
