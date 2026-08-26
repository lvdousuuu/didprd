# -*- coding: utf-8 -*-
"""PM Agent 复现 — 共享工具。

提供:项目根路径、UTF-8 安全输出、JSON 读写、中文分词(术语表最长匹配 + 字符
bigram + 英文/数字 token)、文本规范化、token 重叠率(门禁/覆盖校验用)、
标识符提取(编造字段检测用)。
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# ---------- 编码 ----------

def ensure_utf8():
    """Windows 控制台默认 GBK,统一切到 UTF-8,避免中文输出乱码。"""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass

# ---------- 文件读写 ----------

def read_text(p):
    return pathlib.Path(p).read_text(encoding="utf-8")

def write_text(p, s):
    pathlib.Path(p).write_text(s, encoding="utf-8")

def read_json(p):
    return json.loads(read_text(p))

def write_json(p, obj):
    p = pathlib.Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8"
    )

# ---------- 规范化 ----------

_FULL2HALF = {chr(0xFF01 + i): chr(0x21 + i) for i in range(94)}
_STOPWORDS = {
    "的", "了", "和", "与", "及", "在", "是", "为", "对", "将", "把", "被",
    "从", "到", "于", "中", "内", "上", "下", "一个", "这个", "那个", "进行",
    "需要", "可以", "应该", "必须", "以及", "或者", "并且", "通过", "根据",
    "我们", "你们", "他们", "该", "本", "其", "此", "以", "等", "各", "个",
    "需求", "功能", "场景", "用户", "产品", "设计", "实现", "提供", "使用",
    "包含", "支持", "相关", "对应", "如下", "如下所示", "如下表", "见图",
}

def normalize(text):
    """全角转半角、去空白与标点,统一为小写。"""
    text = "".join(_FULL2HALF.get(c, c) for c in text)
    text = re.sub(r"[\s\W_]+", "", text.lower())
    return text

# ---------- 分词 ----------

_GLOSSARY_TERMS = []

def load_glossary():
    """读取术语表,按长度降序缓存(最长匹配优先)。"""
    global _GLOSSARY_TERMS
    if not _GLOSSARY_TERMS:
        fp = ROOT / "knowledge" / "glossary.json"
        if fp.exists():
            _GLOSSARY_TERMS = sorted(
                {g["term"] for g in read_json(fp)}, key=len, reverse=True
            )
    return _GLOSSARY_TERMS

_EN_RE = re.compile(r"[a-z0-9]+")

def tokens(text):
    """分词:术语表最长匹配 > 英文/数字 token > 剩余汉字按 bigram 切分。

    返回的 token 均不含空格,可直接用于倒排与重叠率计算。
    """
    text = normalize(text)
    terms = load_glossary()
    out = []
    i, n = 0, len(text)
    while i < n:
        matched = None
        for t in terms:  # 已按长度降序
            if text.startswith(t, i):
                matched = t
                break
        if matched:
            out.append(matched)
            i += len(matched)
            continue
        m = _EN_RE.match(text, i)
        if m:
            out.append(m.group(0))
            i = m.end()
            continue
        ch = text[i]
        if "一" <= ch <= "鿿":
            if i + 1 < n and "一" <= text[i + 1] <= "鿿":
                out.append(text[i : i + 2])
                i += 1
            else:
                out.append(ch)
                i += 1
        else:
            i += 1
    return [t for t in out if t not in _STOPWORDS]

def token_overlap(a, b, threshold=0.6):
    """a、b 的重叠率。

    1. 归一化后的字符串互为子串 → 1.0(中文功能名与长描述比较时,包含关系是最强信号)
    2. 否则取 token 集合交集占较小集合的比例。
    """
    na, nb = normalize(a), normalize(b)
    if not na or not nb:
        return 0.0
    if na in nb or nb in na:
        return 1.0
    ta, tb = set(tokens(a)), set(tokens(b))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb))

def extract_identifiers(text):
    """提取 snake_case / camelCase 标识符(疑似字段/接口名)。

    用于门禁的「编造字段/接口」检测:剔除纯数字、长度过短及常见噪声词。
    """
    pats = [
        re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+){1,}"),  # snake_case
        re.compile(r"[a-z][a-zA-Z0-9]{2,40}"),            # camelCase
    ]
    noise = {
        "app", "url", "api", "json", "http", "https", "md", "id", "ui", "ux",
        "pm", "ai", "llm", "prd", "brd", "bug", "toast", "web", "h5", "appid",
        "sku", "sku_id", "wx", "qq", "ok", "tab", "list", "page", "title",
        "text", "type", "name", "data", "time", "date", "user", "order",
    }
    found = set()
    for pat in pats:
        for m in pat.finditer(normalize(text)):
            tok = m.group(0)
            if len(tok) >= 3 and tok not in noise and not tok.isdigit():
                found.add(tok)
    return found

def domain_keywords():
    """读取 domains.json 元数据(id -> 关键词表),供模块识别。"""
    fp = ROOT / "knowledge" / "domains.json"
    if not fp.exists():
        return {}
    data = read_json(fp)
    return {d["id"]: {"name": d["name"], "keywords": d["keywords"]} for d in data["domains"]}
