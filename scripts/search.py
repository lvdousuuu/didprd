# -*- coding: utf-8 -*-
"""PM Agent 复现 — 有界知识检索(search.py)。

对应原系统的「有界知识检索(写中)」:查历史 PRD、领域理解、写法参考等统一走检索
脚本,限制条数与用途分层注入,禁止 LLM 全局检索。

召回:多路融合
  - 路 1(关键词):倒排查词,术语表词权重 ×3
  - 路 2(向量):token 计数向量余弦相似度(生产版为真实 embedding 向量,
    复现版以 token 向量为 stand-in,纯 stdlib 实现)
  - 融合:0.7 × 关键词分(归一化)+ 0.3 × 向量分

用法:
  python scripts/search.py --query "会员折扣和优惠券能叠加吗" --corpus all --topk 5
  python scripts/search.py --query "加价系数" --layer fact --human
"""
import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402

INDEX_PATH = common.ROOT / "knowledge" / ".index" / "index.json"

# layer → corpus 映射:调用方声明"用途",检索脚本按用途限定语料范围
LAYER_CORPUS = {
    "fact": "prd",
    "domain": "domain",
    "writing": "writing",
    "glossary": "glossary",
    "case": "case",
    "rule": "rule",
}

CORPUS_PREFIX = {
    "prd": "PRD-",
    "glossary": "GLO-",
    "rule": "RULE-",
    "case": "CASE-",
    "domain": "DOM-",
    "writing": "WRI-",
}


def load_index():
    if not INDEX_PATH.exists():
        sys.exit("[search] 索引不存在,请先运行:python scripts/kb.py")
    return common.read_json(INDEX_PATH)


def select_corpus(index, corpus, layer):
    prefix = CORPUS_PREFIX[corpus] if corpus != "all" else ""
    if layer in LAYER_CORPUS and corpus == "all":
        prefix = CORPUS_PREFIX[LAYER_CORPUS[layer]]
    return {d_id: d for d_id, d in index["docs"].items() if d["id"].startswith(prefix)}


def cosine(a, b):
    if not a or not b:
        return 0.0
    inter = set(a) & set(b)
    dot = sum(a[t] * b[t] for t in inter)
    na = sum(v * v for v in a.values()) ** 0.5
    nb = sum(v * v for v in b.values()) ** 0.5
    return dot / (na * nb) if na and nb else 0.0


def search(query, corpus="all", layer=None, topk=5):
    index = load_index()
    docs = select_corpus(index, corpus, layer)
    q_toks = common.tokens(query)
    if not q_toks:
        return {"query": query, "results": [], "note": "查询无有效词元"}

    glossary = set(common.load_glossary())
    inverted = index["inverted"]
    vectors = index["vectors"]

    kw_scores, hits_map = {}, {}
    for t in q_toks:
        weight = 3.0 if t in glossary else 1.0
        for d_id, tf in inverted.get(t, {}).items():
            if d_id in docs:
                kw_scores[d_id] = kw_scores.get(d_id, 0.0) + weight * tf
                hits_map.setdefault(d_id, []).append(t)

    max_kw = max(kw_scores.values()) if kw_scores else 1.0
    q_vec = {t: q_toks.count(t) for t in set(q_toks)}

    results = []
    for d_id, doc in docs.items():
        kw_norm = kw_scores.get(d_id, 0.0) / max_kw
        vec_score = cosine(q_vec, vectors.get(d_id, {}))
        score = 0.7 * kw_norm + 0.3 * vec_score
        if score <= 0:
            continue
        results.append({
            "id": d_id,
            "title": doc["title"],
            "domain": doc["domain"],
            "status": doc.get("status", "在线"),
            "score": round(score, 4),
            "source": doc["path"],
            "hits": hits_map.get(d_id, []),
            "fields": doc.get("fields", []),
        })

    results.sort(key=lambda r: r["score"], reverse=True)
    results = results[:topk]
    return {
        "query": query,
        "corpus": corpus,
        "layer": layer or "all",
        "topk": topk,
        "recalled": len(results),
        "note": "关键词 + token 向量双路召回(生产版为向量+关键词多路召回,复现版以纯 stdlib 实现)",
        "results": results,
    }


def main():
    common.ensure_utf8()
    parser = argparse.ArgumentParser(description="PM Agent 有界知识检索")
    parser.add_argument("--query", required=True, help="查询内容")
    parser.add_argument("--corpus", default="all",
                        choices=["all", "prd", "glossary", "rule", "case", "domain", "writing"],
                        help="语料范围")
    parser.add_argument("--layer", default=None,
                        choices=["fact", "domain", "writing", "glossary", "case", "rule"],
                        help="检索用途(按用途限定语料)")
    parser.add_argument("--topk", type=int, default=5, help="返回条数")
    parser.add_argument("--human", action="store_true", help="输出人类可读文本而非 JSON")
    args = parser.parse_args()

    result = search(args.query, args.corpus, args.layer, args.topk)
    if args.human:
        print(f"查询「{result['query']}」 召回 {result['recalled']} 条({result['note']})")
        for r in result["results"]:
            line = f"  [{r['id']}] {r['title']}({r['domain']},{r['status']}) score={r['score']}"
            if r["hits"]:
                line += " 命中:" + ",".join(r["hits"])
            print(line)
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
