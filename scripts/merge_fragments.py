# -*- coding: utf-8 -*-
"""PM Agent 复现 — 语料片段合并(merge_fragments.py)。

将 knowledge/_fragments/ 下的领域片段(glossary-*/rules-*/cases-*)合并为
knowledge/glossary.json、rules.json、cases.json,并做基础校验:
  - 字段完整性(缺字段报错)
  - 唯一性(id 不重复)
合并后可运行 python scripts/kb.py 重建索引。
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402

FRAG_DIR = common.ROOT / "knowledge" / "_fragments"
OUT = {
    "glossary": common.ROOT / "knowledge" / "glossary.json",
    "rules": common.ROOT / "knowledge" / "rules.json",
    "cases": common.ROOT / "knowledge" / "cases.json",
}
REQUIRED = {
    "glossary": {"term", "type", "definition", "source"},
    "rules": {"id", "domain", "category", "text", "keywords"},
    "cases": {"id", "domain", "title", "summary", "lesson", "keywords", "related_prds"},
}


def merge(kind):
    items = []
    for fp in sorted(FRAG_DIR.glob(f"{kind}-*.json")):
        items.extend(common.read_json(fp))
    missing = []
    seen_ids = set()
    for i, item in enumerate(items):
        miss = REQUIRED[kind] - set(item)
        if miss:
            missing.append(f"第{i + 1}条({item.get('id', item.get('term', '?'))})缺字段:{sorted(miss)}")
        if kind != "glossary":
            if item.get("id") in seen_ids:
                missing.append(f"id 重复:{item.get('id')}")
            seen_ids.add(item.get("id"))
    if missing:
        sys.exit(f"[merge] {kind} 校验失败:\n" + "\n".join(missing))
    common.write_json(OUT[kind], items)
    return len(items)


def main():
    common.ensure_utf8()
    counts = {k: merge(k) for k in ("glossary", "rules", "cases")}
    for k, n in counts.items():
        print(f"[merge] {k}.json 合并完成:{n} 条")
    print("[merge] 完成后请运行 python scripts/kb.py 重建索引")


if __name__ == "__main__":
    main()
