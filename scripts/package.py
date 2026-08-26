# -*- coding: utf-8 -*-
"""PM Agent 复现 — 交付包打包(package.py)。

把项目封装为单个 zip,便于发给没有 Python / 无 LLM API 的同事:
打开 zip 后按 docs/交接说明.md 的三步路线即可完整观看与演示(全部为
静态产物,零依赖:web/检索演示.html、workspace/演示报告.html)。

排除项(不出包):
  - agent.pdf / _extracted.txt   mentor 原始设计文档,内部文件
  - knowledge/.index/            Python 脚本 5 秒可重建;前端演示已内嵌数据
  - __pycache__ / *.pyc          缓存

用法:python scripts/package.py [--out 输出路径]
"""
import argparse
import pathlib
import sys
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402

EXCLUDE_DIRS = {"__pycache__", ".git", ".index"}
EXCLUDE_FILES = {"agent.pdf", "_extracted.txt", "agent.pdf.done"}
EXCLUDE_SUFFIXES = {".pyc"}


def collect(root):
    """收集 (arcname, abs_path) 列表,arcname 带 didiprd/ 顶层前缀。"""
    items = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if p.name in EXCLUDE_FILES or p.suffix in EXCLUDE_SUFFIXES:
            continue
        if p.is_file():
            items.append((pathlib.Path("didiprd") / rel, p))
    return items


def main():
    common.ensure_utf8()
    parser = argparse.ArgumentParser(description="PM Agent 交付包打包")
    parser.add_argument("--out", default=str(common.ROOT.parent / "didiprd-交付包.zip"),
                        help="zip 输出路径(默认 didiprd-交付包.zip,位于项目外)")
    args = parser.parse_args()

    out = pathlib.Path(args.out)
    items = collect(common.ROOT)
    total = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for arc, src in items:
            zf.write(src, arc)
            total += src.stat().st_size

    n_files = len(items)
    print(f"[package] 已生成 {out}")
    print(f"[package] 文件 {n_files} 个 · 原大小 {total // 1024} KB · "
          f"zip {out.stat().st_size // 1024} KB")
    print("[package] 首推查看:didiprd/docs/交接说明.md → didiprd/web/检索演示.html "
          "→ didiprd/workspace/演示报告.html")


if __name__ == "__main__":
    main()
