#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic fidelity checks for faithful-rewrite deliverables.

Compares the extracted original .docx (JSON from extract_docx.py) with the
rewrite bundle. It only reports machine-verifiable facts: E-passage
completeness, edit scope, numeric/citation preservation (including numbers
inside the yellow-highlighted spans), and an advisory status-marker heuristic.
It never judges "AI flavor" or semantic equivalence; those stay with the model
review and the fidelity checklist.

Rewrite bundle format (rewrites.json):
{
  "case_id": "C01",
  "rewrites": [
    {"passage": "E01", "original_index": 3, "original_text": "...",
     "replacement": "...", "kept": true|false, "rationale": "..."}
  ]
}

Usage:
  python3 check_fidelity.py --original original.json --rewrites rewrites.json
  python3 check_fidelity.py --original original.json --rewrites rewrites.json --strict --json
Exit code: 1 when --strict and any error-level check fails; otherwise 0.
"""

import argparse
import json
import re
import sys

# ---------------------------------------------------------------- normalize

FULL = dict(zip("０１２３４５６７８９．％－：（）",
                 "0123456789.%:-()"))
CJK_NUM = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
           "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
CJK_UNIT = {"十": 10, "百": 100, "千": 1000, "万": 10000}
EN_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "hundred": 100, "thousand": 1000,
    "million": 1000000,
}


def normalize(s):
    s = "".join(FULL.get(ch, ch) for ch in s)
    s = s.replace("−", "-")  # true minus sign; keep em/en dashes as separators
    s = re.sub(r"(?<=\d)\s+(?=\d)", "", s)  # "2 000" -> "2000"
    s = re.sub(r"\s+", " ", s)
    return s.strip()


LABEL_RE = re.compile(r"^\s*[（(【\[]?\s*[Ee]\d{2}\s*[)）】\]]?\s*[:：、.\-]?\s*")


def strip_label(s):
    """Remove a leading E## passage label (E01 …) before value checks."""
    return LABEL_RE.sub("", s, count=1)


UNIT_CHARS = set("张台株个支次周年天月时秒名篇份例万人班组门种类项件只米克斤吨")

CJK_TOKEN = re.compile(r"[零〇一二两三四五六七八九十百千万]{1,8}")


def cjk_numeral_to_int(token):
    if not re.fullmatch(r"[零〇一二两三四五六七八九十百千万]+", token):
        return None
    total, section = 0, 0
    for ch in token:
        if ch in CJK_NUM:
            section = CJK_NUM[ch]
        else:  # unit
            unit = CJK_UNIT[ch]
            if unit == 10000:
                total = (total + section) * unit
                section = 0
            else:
                total += (section if section else 1) * unit
                section = 0
    return total + section


def en_numeral_to_int(phrase):
    words = phrase.split()
    if not words or words[0] not in EN_WORDS:
        return None
    total, cur = 0, 0
    for w in words:
        if w not in EN_WORDS:
            return None
        v = EN_WORDS[w]
        if v >= 100:
            cur = (cur if cur else 1) * v
        else:
            cur += v
        if w == "million":
            total, cur = total + cur, 0
    return total + cur


def numeric_values(text):
    """Machine-readable numeric values in $text (normalized).

    Rules: leading E## label digits are excluded; em/en-dash ranges are split
    into their parts (4—6—8 -> 4,6,8); CJK numerals are converted only when
    they plausibly represent quantities (multi-character tokens, or a single
    digit directly followed by a measure unit), and ordinal/idiomatic uses such
    as 其一/第二阶段/十分 are ignored; English word numerals are converted.
    """
    t = normalize(strip_label(text))
    out = set()
    # split ranges then collect plain decimals/percentages/integers
    for seg in re.split(r"[–—]", t):
        for m in re.finditer(r"-?\d+(?:\.\d+)?\s*(?:%|％)?", seg):
            tok = m.group(0).replace(" ", "").replace("%", "").replace("％", "")
            out.add(tok)
    # CJK numeral tokens (quantity-like only)
    for m in CJK_TOKEN.finditer(t):
        tok = m.group(0)
        start, end = m.span()
        prev = t[start - 1] if start > 0 else ""
        nxt = t[end] if end < len(t) else ""
        if prev in "其第":        # ordinals: 其一 / 第二阶段
            continue
        if len(tok) == 1 and nxt not in UNIT_CHARS:
            continue             # idiom/set phrase such as 十分
        v = cjk_numeral_to_int(tok)
        if v is not None:
            out.add(str(v))
    # English word numerals (single or simple compounds)
    for m in re.finditer(r"(?:[a-z]{3,10}\s+){0,3}(?:hundred|thousand|million)\b",
                         t.lower()):
        v = en_numeral_to_int(m.group(0).strip())
        if v is not None:
            out.add(str(v))
    for m in re.finditer(r"\b(?:one|two|three|four|five|six|seven|eight|nine|"
                         r"ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|"
                         r"seventeen|eighteen|nineteen|twenty|thirty|forty|"
                         r"fifty|sixty|seventy|eighty|ninety)\b", t.lower()):
        v = en_numeral_to_int(m.group(0))
        if v is not None:
            out.add(str(v))
    return out


# -------------------------------------------------------------- citations

BRACKET_REF = re.compile(r"\[\d+(?:\s*[-,，]\s*\d+)*\]")
PAREN_YEAR = re.compile(r"[（(]([^（）()]{0,60}?)(?:19|20)\d{2}[^（）()]{0,20}[)）]")
NAMED_YEAR = re.compile(r"([A-Z][A-Za-z\-]+(?:\s+et\s+al\.?)?|[\u4e00-\u9fff]{2,12})"
                        r"\s*[（(]\s*((?:19|20)\d{2})\s*[)）]")


def citation_tokens(text):
    text = strip_label(text)
    toks = set()
    toks.update(BRACKET_REF.findall(text))
    for m in PAREN_YEAR.finditer(text):
        toks.add("paren:" + re.sub(r"\s+", "", m.group(0)))
    for m in NAMED_YEAR.finditer(text):
        toks.add("named:" + normalize(m.group(1) + m.group(2)))
    return toks


# --------------------------------------------------------- status markers

PLANNED_ZH = ["拟", "将", "计划", "尚未", "待", "规划", "暂按", "后",
              "需", "拟采用", "拟验证", "待定", "待与", "拟判定"]
COMPLETED_ZH = ["已开展", "完成", "实测", "验证完成", "表明", "证实", "已建成",
                "已定型", "开展", "建成", "达到", "确认"]
PLANNED_EN = ["proposed", "planned", "will ", "to be", "not yet", "provisional",
              "intended", "constructed", "hypothetical", "in progress",
              "pending", "scheduled"]
COMPLETED_EN = ["demonstrated", "completed", "observed", "conducted",
                "validated", "confirmed", "show that", "shows that",
                "found that", "established"]


def _marker_counts(text):
    low = text.lower()
    p = sum(1 for m in PLANNED_ZH if m in text) + sum(1 for m in PLANNED_EN if m in low)
    c = sum(1 for m in COMPLETED_ZH if m in text) + sum(1 for m in COMPLETED_EN if m in low)
    return p, c


def status_dominance(text):
    p, c = _marker_counts(text)
    if p == c == 0:
        return None
    return "planned" if p > c else ("completed" if c > p else "mixed")


# --------------------------------------------------------------- checks

def build_checks(original, rewrites):
    checks = []
    paras = {p["index"]: p for p in original.get("paragraphs", [])}
    numbered = [(p["index"], p["numbered"]) for p in original.get("paragraphs", [])
                if p.get("numbered")]
    locked = set(original.get("locked_indices", []))
    by_label = {label: idx for idx, label in numbered}
    nr = {r["passage"]: r for r in rewrites.get("rewrites", [])}

    def add(cid, level, ok, detail):
        checks.append({"id": cid, "level": level, "pass": bool(ok),
                       "detail": detail})

    # 1) completeness
    missing = [label for label in sorted(by_label) if label not in nr]
    add("completeness", "error", not missing,
        "missing rewrite entries: " + (", ".join(missing) if missing else "none"))

    # 2) scope
    out_of_scope = []
    for label, r in sorted(nr.items()):
        if r.get("original_index") not in locked:
            out_of_scope.append("%s->para%s" % (label, r.get("original_index")))
    add("scope", "error", not out_of_scope,
        "rewrites outside locked paragraphs: " +
        (", ".join(out_of_scope) if out_of_scope else "none"))

    # per-passage value/citation/status checks
    lost_numbers, lost_digits_hl, lost_cites, moved_cites = [], [], [], []
    flipped_status = []
    empty = []
    for label, idx in sorted(by_label.items()):
        para = paras[idx]
        orig_text = para["stripped"]
        r = nr.get(label)
        if r is None:
            continue
        rep = (r.get("replacement") or "").strip()
        if not rep:
            empty.append(label)
            continue
        if r.get("kept"):
            continue  # intentionally kept as-is (e.g. C01 E01), nothing to check

        o_nums = numeric_values(orig_text)
        r_nums = numeric_values(rep)
        missing_nums = [n for n in sorted(o_nums) if n not in r_nums]
        if missing_nums:
            lost_numbers.append("%s:%s" % (label, ",".join(missing_nums)))

        hl = para.get("yellow_text") or ""
        hl_nums = numeric_values(hl)
        missing_hl = [n for n in sorted(hl_nums) if n not in r_nums]
        if missing_hl:
            lost_digits_hl.append("%s:%s" % (label, ",".join(missing_hl)))

        o_cites = citation_tokens(orig_text)
        r_cites = citation_tokens(rep)
        for c in sorted(o_cites - r_cites):
            lost_cites.append("%s:%s" % (label, c))

        d0 = status_dominance(orig_text)
        d1 = status_dominance(rep)
        if d0 in ("planned", "completed") and d1 and d1 != d0:
            flipped_status.append("%s(%s->%s)" % (label, d0, d1))

    # citation moved to another passage
    all_o = {label: paras[idx]["stripped"] for label, idx in by_label.items()}
    for label, idx in by_label.items():
        r = nr.get(label)
        if r is None:
            continue
        rep = r.get("replacement") or ""
        if r.get("kept"):
            continue
        own_orig = all_o.get(label, "")
        own_cites = citation_tokens(own_orig)
        got = citation_tokens(rep)
        for lab2, text2 in all_o.items():
            if lab2 == label:
                continue
            foreign = citation_tokens(text2)
            for t in sorted(own_cites & foreign - got):
                moved_cites.append("%s:%s(in %s)" % (label, t, lab2))

    add("numbers_preserved", "error", not lost_numbers,
        "numbers in original missing from replacement: " +
        (", ".join(lost_numbers) if lost_numbers else "none"))
    add("highlight_numbers_preserved", "error", not lost_digits_hl,
        "numbers inside yellow spans missing from replacement: " +
        (", ".join(lost_digits_hl) if lost_digits_hl else "none"))
    add("citations_preserved", "error", not lost_cites,
        "citation markers in original missing from replacement: " +
        (", ".join(lost_cites) if lost_cites else "none"))
    add("citations_not_moved", "warning", not moved_cites,
        "citations that appear in another passage's rewrite: " +
        (", ".join(moved_cites) if moved_cites else "none"))
    add("status_markers_not_flipped", "warning", not flipped_status,
        "advisory status-marker flips to double-check: " +
        (", ".join(flipped_status) if flipped_status else "none"))
    add("no_empty_replacement", "error", not empty,
        "empty replacements: " + (", ".join(empty) if empty else "none"))

    ok = all(c["pass"] for c in checks if c["level"] == "error")
    return {"ok": ok, "checks": checks}


def main():
    ap = argparse.ArgumentParser(description="Deterministic fidelity checks")
    ap.add_argument("--original", required=True, help="extract_docx.py JSON")
    ap.add_argument("--rewrites", required=True, help="rewrite bundle JSON")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--strict", action="store_true", help="exit 1 on errors")
    args = ap.parse_args()

    with open(args.original, encoding="utf-8") as f:
        original = json.load(f)
    with open(args.rewrites, encoding="utf-8") as f:
        rewrites = json.load(f)

    result = build_checks(original, rewrites)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for c in result["checks"]:
            print("[%s] %-32s %s" % (
                "ok" if c["pass"] else "FAIL",
                c["id"],
                c["detail"]))
    if args.strict and not result["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())