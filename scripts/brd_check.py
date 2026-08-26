# -*- coding: utf-8 -*-
"""PM Agent 复现 — BRD 解析(brd_check.py)。

场景 1(BRD 评审)与写 PRD 链路的公共底座:
  --modules    用 domains.json 关键词对 BRD 做模块识别(加权匹配)
  --key-points 抽取 BRD 关键功能点(【关键】标记项 + 功能表行)

用法:
  python scripts/brd_check.py --modules <brd.md>
  python scripts/brd_check.py --key-points <brd.md>
"""
import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402


def read_input(path):
    """支持传文件路径或直接传文本内容。"""
    p = pathlib.Path(path)
    if p.exists():
        return common.read_text(p)
    return path


def identify_modules(text):
    """按 domains.json 关键词做模块识别,返回命中域列表(按命中数降序)。"""
    result = []
    for d_id, info in common.domain_keywords().items():
        hits = []
        for kw in info["keywords"]:
            if kw in text:
                hits.append(kw)
        if hits:
            result.append({"id": d_id, "name": info["name"], "matched": hits})
    result.sort(key=lambda r: len(r["matched"]), reverse=True)
    return result


def extract_key_points(text):
    """抽取 BRD 关键功能点:
    1. 含【关键】标记的行(去掉标记与行首符号)
    2. 功能表的行(第一列为 F\d+ 或「功能」,取第二列内容)
    去重后返回字符串列表。
    """
    points = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        s = line.strip()
        if "【关键】" in s:
            rest = s.split("【关键】", 1)[1].strip()
            rest = re.sub(r"^[-*•\d\.、:\s]+", "", rest)
            rest = rest.split(":", 1)[1].strip() if re.match(r"^[Ff]\d+:", rest) else rest
            if rest:
                points.append(rest)
        elif s.startswith("|") and "---" not in s:
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) >= 2 and (re.fullmatch(r"[Ff]\d+", cells[0]) or cells[0] == "功能"):
                name = cells[0].lower()
                if cells[1] and name not in ("功能",):
                    points.append(cells[1])
    # 去重(保序)
    seen, out = set(), []
    for p in points:
        k = common.normalize(p)
        if k and k not in seen:
            seen.add(k)
            out.append(p)
    return out


def main():
    common.ensure_utf8()
    parser = argparse.ArgumentParser(description="PM Agent BRD 解析")
    parser.add_argument("--modules", metavar="FILE", help="模块识别:传 BRD 文件路径")
    parser.add_argument("--key-points", metavar="FILE", help="关键功能点抽取:传 BRD 文件路径")
    args = parser.parse_args()

    if args.modules:
        text = read_input(args.modules)
        print(json.dumps(identify_modules(text), ensure_ascii=False, indent=2))
    elif args.key_points:
        text = read_input(args.key_points)
        print(json.dumps(extract_key_points(text), ensure_ascii=False, indent=2))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
