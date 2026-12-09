#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extract a .docx manuscript into JSON for faithful-rewrite tasks.

Standard-library only (zipfile + xml.etree), so it runs in any Python 3
environment without python-docx. It reports, in document order:

  * every paragraph (body text and table cells) with its 0-based index, text,
    E-label (`E01`... detected from a leading label), and yellow-highlight
    spans (the editor's precise target expressions);
  * comments (word/comments.xml) with the paragraph index they anchor to, when
    the anchor is found;
  * the list of paragraph indices that carry an E-label (the edit scope).

Usage:
  python3 extract_docx.py <input.docx> [--out out.json]
  python3 extract_docx.py <input.docx>            # prints JSON to stdout
"""

import argparse
import io
import json
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}

LEADING_LABEL = re.compile(r"^\s*[（(【\[]?\s*[Ee](\d{2})\s*[)）】\]]?\s*[:：、.\-]?\s*")
ANY_LABEL = re.compile(r"(?<![A-Za-z0-9])[Ee](\d{2})(?![A-Za-z0-9])")
YELLOW_VALS = {"yellow", "YELLOW", "f3e46b"}


def _text_of(parent):
    parts = []
    for t in parent.iter("{%s}t" % W):
        if t.text:
            parts.append(t.text)
    return "".join(parts)


def _run_yellow(run_el):
    rpr = run_el.find("w:rPr", NS)
    if rpr is None:
        return False
    hl = rpr.find("w:highlight", NS)
    if hl is None:
        return False
    val = (hl.get("{%s}val" % W) or "").strip()
    return val in YELLOW_VALS


def _process_paragraph(p_el, index):
    text_parts = []
    yellow_spans = []
    current_yellow = []
    comment_ids = []
    for child in p_el:
        tag = child.tag
        if tag == "{%s}r" % W:
            run_text = _text_of(child)
            if not run_text:
                continue
            text_parts.append(run_text)
            if _run_yellow(child):
                current_yellow.append(run_text)
            else:
                if current_yellow:
                    yellow_spans.append("".join(current_yellow))
                    current_yellow = []
        elif tag == "{%s}commentRangeStart" % W:
            cid = child.get("{%s}id" % W)
            if cid is not None:
                comment_ids.append(cid)
        elif tag == "{%s}t" % W and child.text:
            text_parts.append(child.text)
    if current_yellow:
        yellow_spans.append("".join(current_yellow))
    text = "".join(text_parts)
    stripped = text.strip()
    numbered = None
    m = LEADING_LABEL.match(stripped)
    if m:
        numbered = "E%s" % m.group(1)
    else:
        labels = sorted({m2.group(1) for m2 in ANY_LABEL.finditer(stripped)})
        if len(labels) == 1:
            numbered = "E%s" % labels[0]
    return {
        "index": index,
        "text": text,
        "stripped": stripped,
        "numbered": numbered,
        "has_yellow": bool(yellow_spans),
        "yellow_spans": yellow_spans,
        "yellow_text": "".join(yellow_spans),
        "comment_ids": comment_ids,
    }


def extract(docx_path):
    with zipfile.ZipFile(docx_path) as zf:
        xml_bytes = zf.read("word/document.xml")
        comments_xml = b""
        if "word/comments.xml" in zf.namelist():
            comments_xml = zf.read("word/comments.xml")

    root = ET.fromstring(xml_bytes)
    body = root.find("w:body", NS)
    if body is None:
        raise ValueError("no w:body in document.xml")

    paragraphs = []
    para_index = 0

    def visit(parent, in_table):
        nonlocal para_index
        for el in parent:
            tag = el.tag
            if tag == "{%s}p" % W:
                paragraphs.append(_process_paragraph(el, para_index))
                para_index += 1
            elif tag == "{%s}tbl" % W:
                for p_el in el.iter("{%s}p" % W):
                    paragraphs.append(_process_paragraph(p_el, para_index))
                    para_index += 1

    visit(body, False)

    comments = []
    if comments_xml:
        c_root = ET.fromstring(comments_xml)
        for c_el in c_root.iter("{%s}comment" % W):
            cid = c_el.get("{%s}id" % W)
            author = c_el.get("{%s}author" % W) or ""
            ctext = _text_of(c_el).strip()
            comments.append({"id": cid, "author": author, "text": ctext})

    anchor_index = {}
    for para in paragraphs:
        for cid in para.get("comment_ids", []):
            anchor_index.setdefault(cid, para["index"])
    for c in comments:
        c["index"] = anchor_index.get(c["id"], -1)

    locked = [p["index"] for p in paragraphs if p.get("numbered")]
    return {
        "file": docx_path,
        "paragraph_count": len(paragraphs),
        "paragraphs": paragraphs,
        "comments": comments,
        "locked_indices": locked,
        "numbered_count": len(locked),
    }


def main():
    ap = argparse.ArgumentParser(description="Extract .docx text/highlight/labels to JSON")
    ap.add_argument("input", help="path to .docx")
    ap.add_argument("--out", help="write JSON to this file instead of stdout")
    args = ap.parse_args()
    data = extract(args.input)
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(payload)
    else:
        sys.stdout.write(payload + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())