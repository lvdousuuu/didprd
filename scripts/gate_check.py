# -*- coding: utf-8 -*-
"""PM Agent 复现 — 工程链路 3:PRD 门禁检查(gate_check.py)。

对应原系统「门禁检查(写后)」:PRD 初稿完成后自动校验,关键项不通过则不输出完整 PRD。

四项可复现判定:
  1. fabrication 编造字段/接口:PRD 中的标识符必须属于「历史 PRD 字段 ∪ BRD 字段 ∪
     writing_plan 登记字段」,集合外命中即疑似编造(新字段必须在写作计划登记)
  2. consistency 拆解一致性:方向稿的功能点必须全部出现在 PRD Feature List(token 重叠 ≥ 0.7)
  3. coverage BRD 关键点遗漏:BRD 关键功能点必须全部出现在 PRD 中(token 重叠 ≥ 0.6)
  4. process 过程内容混入:方向稿/待PM确认/假设(待验证)/TBD 等过程性文字不得进入正文

用法:
  python scripts/gate_check.py --prd <prd.md> --direction <方向稿.md> --brd <brd.md> --plan <writing_plan.json>
退出码 0 = 通过,非 0 = 不通过(gate_report.json 给出修改清单)。
"""
import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import brd_check  # noqa: E402
import common  # noqa: E402
import kb  # noqa: E402
from search import load_index  # noqa: E402

PROCESS_PATTERNS = [
    "以上是", "思考过程", "内部思考", "我建议", "待PM确认", "待PM拍板", "待确认",
    "待拍板", "方向稿", "暂不展开", "假设(", "待验证", "TBD", "待补充", "占位",
    "草稿", "过程稿", "接下来我将", "我们先", "以下是我", "仅供内部",
]

OVERLAP_FEATURE = 0.7   # 方向稿功能点 → PRD 功能列表
OVERLAP_KEYPOINT = 0.6  # BRD 关键点 → PRD 正文


def extract_features(text):
    """抽取文档中的功能点:### 功能标题(如「### F1 高峰时段识别」)与功能表行。

    只匹配三级标题(###),避免把「## 功能拆解」这类章节名误认为功能;
    同时排除「流程图/时序图」章节(方向稿规范含 mermaid 流程图章节,
    其标题不是功能点)。
    """
    feats = []
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r"^###\s+(?:[Ff]\d+\s*[:：]?\s*)?(.+)$", s)
        if m and not m.group(1).startswith(("功能", "字段")) \
                and "流程图" not in m.group(1) and "时序图" not in m.group(1):
            feats.append(m.group(1).strip())
        elif s.startswith("|") and "---" not in s:
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) >= 2 and re.fullmatch(r"[Ff]\d+", cells[0]):
                feats.append(cells[1])
    return feats


def prd_features(prd_text):
    """PRD 侧功能点:只取「功能列表」表(表头含「功能」)的行 + ### 标题。"""
    feats = []
    in_feature_table = False
    for line in prd_text.splitlines():
        s = line.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if "功能" in cells and ("优先级" in cells or "类型" in cells):
                in_feature_table = True
                continue
            if in_feature_table and len(cells) >= 2 and re.fullmatch(r"[Ff]\d+", cells[0]):
                feats.append(cells[1])
        else:
            in_feature_table = False
        m = re.match(r"^#{2,3}\s+(?:[Ff]\d+\s*[:：]?\s*)?(.+)$", s)
        if m and "字段" not in m.group(1) and "功能" != m.group(1).strip() \
                and "流程图" not in m.group(1) and "时序图" not in m.group(1):
            feats.append(m.group(1).strip())
    return feats


def check_fabrication(prd_text, brd_text, plan):
    """编造字段/接口检测。

    只查两类「定义位置」的标识符,避免误伤正文中的自然英文词:
      1. PRD 字段表(表头含「字段」/「类型」)的第一列
      2. 提及「接口」的行或反引号代码片段
    允许集合 = 历史 PRD 字段 ∪ BRD 标识符 ∪ writing_plan 登记字段。
    """
    index = load_index()
    allowed = set()
    for doc in index["docs"].values():
        allowed.update(doc.get("fields", []))
    allowed.update(common.extract_identifiers(brd_text))
    for f in plan.get("features", []):
        allowed.update(f.get("fields", []))
    found = set(kb.extract_fields(prd_text))
    for line in prd_text.splitlines():
        if "接口" in line or line.strip().startswith("`"):
            found |= common.extract_identifiers(line)
    fake = sorted(found - allowed)
    return {
        "pass": len(fake) == 0,
        "allowed_pool": len(allowed),
        "found": len(found),
        "suspects": fake,
    }


def check_consistency(direction_text, prd_text):
    """拆解一致性:方向稿功能点 ⊆ PRD 功能列表。"""
    df = extract_features(direction_text)
    pf = prd_features(prd_text)
    missing = []
    for f in df:
        if not any(common.token_overlap(f, p, OVERLAP_FEATURE) >= OVERLAP_FEATURE for p in pf):
            missing.append(f)
    return {"pass": len(missing) == 0, "direction_features": len(df), "prd_features": len(pf), "missing": missing}


def check_coverage(prd_text, brd_text):
    """BRD 关键功能点遗漏:关键点 token 必须 ⊆ PRD 正文。"""
    kps = brd_check.extract_key_points(brd_text)
    prd_toks = set(common.tokens(prd_text))
    missing = []
    for kp in kps:
        kp_toks = set(common.tokens(kp))
        if not kp_toks:
            continue
        ratio = len(kp_toks & prd_toks) / len(kp_toks)
        if ratio < OVERLAP_KEYPOINT:
            missing.append(kp)
    return {"pass": len(missing) == 0, "key_points": len(kps), "missing": missing}


def check_process(prd_text):
    """过程内容混入:扫描过程性短语与占位符。"""
    leaked = []
    for pat in PROCESS_PATTERNS:
        for m in re.finditer(re.escape(pat), prd_text):
            start = max(0, prd_text.rfind("\n", 0, m.start()))
            end = prd_text.find("\n", m.end())
            ctx = prd_text[start:end if end != -1 else len(prd_text)].strip()[:60]
            leaked.append({"pattern": pat, "context": ctx})
            break  # 每个模式只记一行
    return {"pass": len(leaked) == 0, "leaked": leaked}


def check(prd_text, direction_text, brd_text, plan):
    checks = {
        "fabrication": check_fabrication(prd_text, brd_text, plan),
        "consistency": check_consistency(direction_text, prd_text),
        "coverage": check_coverage(prd_text, brd_text),
        "process": check_process(prd_text),
    }
    fix_list = []
    if not checks["fabrication"]["pass"]:
        fix_list.append(f"疑似编造字段/接口:{','.join(checks['fabrication']['suspects'])}(新字段请在 writing_plan.features[].fields 登记)")
    if not checks["consistency"]["pass"]:
        fix_list.append(f"PRD 缺失方向稿功能点:{','.join(checks['consistency']['missing'])}")
    if not checks["coverage"]["pass"]:
        fix_list.append(f"BRD 关键功能点遗漏:{','.join(checks['coverage']['missing'])}")
    if not checks["process"]["pass"]:
        leaked_desc = ";".join(f"{l['pattern']}({l['context']})" for l in checks["process"]["leaked"])
        fix_list.append("过程内容混入正文:" + leaked_desc)
    return {"pass": all(c["pass"] for c in checks.values()), "checks": checks, "修改清单": fix_list}


def main():
    common.ensure_utf8()
    parser = argparse.ArgumentParser(description="PM Agent PRD 门禁检查")
    parser.add_argument("--prd", required=True, help="PRD 初稿路径")
    parser.add_argument("--direction", required=True, help="方向稿路径")
    parser.add_argument("--brd", required=True, help="BRD 路径")
    parser.add_argument("--plan", required=True, help="writing_plan.json 路径")
    parser.add_argument("--out", default=None, help="报告输出路径(默认打印)")
    args = parser.parse_args()

    prd_text = common.read_text(args.prd)
    direction_text = common.read_text(args.direction)
    brd_text = brd_check.read_input(args.brd)
    plan = common.read_json(args.plan)

    result = check(prd_text, direction_text, brd_text, plan)
    if args.out:
        common.write_json(args.out, result)
        print(f"[gate] 报告已写入 {args.out},通过:{result['pass']}")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["pass"] else 1)


if __name__ == "__main__":
    main()
