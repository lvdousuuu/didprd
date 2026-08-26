# -*- coding: utf-8 -*-
"""PM Agent 复现 — 知识索引构建(kb.py)。

扫描 knowledge/ 下的语料(历史 PRD、术语表、规则、踩坑案例、领域总结、写法框架),
构建 knowledge/.index/index.json:
  - 倒排表 {token: {doc_id: tf}}
  - 每篇文档的 token 向量(token 计数,供余弦相似度做"向量路"召回)
  - 文档元数据(编号/标题/域/状态/路径/关键词/字段表)
幂等,可反复重跑。
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402

INDEX_PATH = common.ROOT / "knowledge" / ".index" / "index.json"

FRONT_KEY = ("编号", "域", "状态", "关键词")


def parse_frontmatter(text):
    """解析 PRD 的 frontmatter(--- 包裹的 yaml 简化版)。"""
    meta = {}
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            block = text[3:end]
            for line in block.strip().splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
            return meta, text[end + 4 :]
    return meta, text


def extract_fields(body):
    """从字段表提取字段名。

    字段表的特征:表头行包含「字段」与「类型」,其后 | 行的第一列为字段名。
    """
    fields = []
    in_field_table = False
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if "字段" in cells and "类型" in cells:
                in_field_table = True
                continue
            if in_field_table and cells and common.extract_identifiers(cells[0]):
                fields.append(cells[0])
        else:
            in_field_table = False
    return fields


def doc_entry(doc_id, title, domain, status, path, keywords, fields, text):
    return {
        "id": doc_id,
        "title": title,
        "domain": domain,
        "status": status,
        "path": str(path),
        "keywords": keywords,
        "fields": fields,
        "text": text,
    }


def scan_prds():
    docs = {}
    prd_root = common.ROOT / "knowledge" / "prds"
    for md in sorted(prd_root.rglob("*.md")):
        text = common.read_text(md)
        meta, body = parse_frontmatter(text)
        doc_id = meta.get("编号", md.stem)
        title = ""
        for line in body.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        fields = extract_fields(body)
        docs[doc_id] = doc_entry(
            doc_id,
            title,
            meta.get("域", md.parent.name),
            meta.get("状态", "在线"),
            md,
            [k.strip() for k in meta.get("关键词", "").split(",") if k.strip()],
            fields,
            text,
        )
    return docs


def scan_json_corpus(json_path, id_prefix, domain_key=None, title_key=None):
    """通用扫描:glossary / rules / cases 等 JSON 语料。"""
    docs = {}
    if not json_path.exists():
        return docs
    for item in common.read_json(json_path):
        raw = str(item.get("id") or item.get("term") or item.get("text", "")[:20])
        doc_id = id_prefix + raw.removeprefix(id_prefix)  # 避免 id 自带前缀时重复
        title = item.get(title_key) or item.get("term") or item.get("text", "")[:20]
        docs[doc_id] = doc_entry(
            doc_id,
            title,
            item.get("domain", ""),
            "在线",
            json_path,
            item.get("keywords", []),
            [],
            item.get("text", "") + " " + item.get("definition", "") + " " + item.get("summary", ""),
        )
    return docs


def scan_md_dir(rel_dir, id_prefix):
    """通用扫描:domains/、writing/ 等 MD 语料。"""
    docs = {}
    root = common.ROOT / rel_dir
    if not root.exists():
        return docs
    for md in sorted(root.glob("*.md")):
        text = common.read_text(md)
        doc_id = id_prefix + md.stem
        title = md.stem
        docs[doc_id] = doc_entry(doc_id, title, "", "在线", md, [], [], text)
    return docs


def build_index():
    docs = {}
    docs.update(scan_prds())
    docs.update(scan_json_corpus(common.ROOT / "knowledge" / "glossary.json", "GLO-", domain_key="domain", title_key="term"))
    docs.update(scan_json_corpus(common.ROOT / "knowledge" / "rules.json", "RULE-", domain_key="domain"))
    docs.update(scan_json_corpus(common.ROOT / "knowledge" / "cases.json", "CASE-", domain_key="domain", title_key="title"))
    docs.update(scan_md_dir("knowledge/domains", "DOM-"))
    docs.update(scan_md_dir("knowledge/writing", "WRI-"))

    inverted = {}
    vectors = {}
    for doc_id, doc in docs.items():
        toks = common.tokens(doc["text"])
        vec = {}
        for t in toks:
            vec[t] = vec.get(t, 0) + 1
            inverted.setdefault(t, {}).setdefault(doc_id, vec[t])
        vectors[doc_id] = vec

    index = {
        "version": "1.0",
        "doc_count": len(docs),
        "docs": {k: {kk: vv for kk, vv in v.items() if kk != "text"} for k, v in docs.items()},
        "inverted": inverted,
        "vectors": vectors,
    }
    common.write_json(INDEX_PATH, index)
    return index


def main():
    common.ensure_utf8()
    parser = argparse.ArgumentParser(description="构建 PM Agent 知识索引")
    parser.add_argument("--stats", action="store_true", help="仅输出语料统计")
    args = parser.parse_args()
    idx = build_index()
    n_prd = sum(1 for d in idx["docs"].values() if d["id"].startswith("PRD-"))
    n_glo = sum(1 for d in idx["docs"].values() if d["id"].startswith("GLO-"))
    n_rule = sum(1 for d in idx["docs"].values() if d["id"].startswith("RULE-"))
    n_case = sum(1 for d in idx["docs"].values() if d["id"].startswith("CASE-"))
    print(f"[kb] 索引构建完成 → {INDEX_PATH}")
    print(f"[kb] 文档数:PRD {n_prd} / 术语 {n_glo} / 规则 {n_rule} / 案例 {n_case} / 其他 {idx['doc_count'] - n_prd - n_glo - n_rule - n_case}")
    print(f"[kb] 词条数:{len(idx['inverted'])}")


if __name__ == "__main__":
    main()
