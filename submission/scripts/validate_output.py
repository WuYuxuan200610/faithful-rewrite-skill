#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate the final machine-readable deliverable (result.json).

Enforces the unified outer-field contract from common/output-requirements.md:
case_id / result / evidence / status / uncertainties.  `result` must keep the
per-passage replacement texts and the fidelity checklist; the outer fields may
not replace those artifacts.  Equivalent structured field names are allowed,
but every item must trace back to an input passage label (E01...).

Usage:
  python3 validate_output.py result.json [--expect E01,E02,E03,E04,E05,E06,E07,E08]
Exit code: 0 valid, 1 invalid (errors printed).
"""

import argparse
import json
import re
import sys

ALLOWED_STATUS = {"成功", "部分完成", "无法判断", "失败"}


def validate(data, expected):
    errors = []
    warns = []

    for key in ("case_id", "result", "evidence", "status", "uncertainties"):
        if key not in data:
            errors.append("missing outer field: %s" % key)
    if errors:
        return errors, warns

    if not isinstance(data["case_id"], str) or not data["case_id"].strip():
        errors.append("case_id must be a non-empty string")

    status = data["status"]
    if isinstance(status, str):
        if status not in ALLOWED_STATUS:
            warns.append("status %r not in %s" % (status, sorted(ALLOWED_STATUS)))
    else:
        errors.append("status must be a string (may carry a reason)")

    ev = data["evidence"]
    if isinstance(ev, str):
        ev = [ev]
    if not isinstance(ev, list) or not ev:
        errors.append("evidence must be non-empty (source/location/basis/diff)")
    else:
        for e in ev:
            if isinstance(e, str):
                if not e.strip():
                    errors.append("evidence string entry must not be empty")
            elif isinstance(e, dict):
                if not (e.get("source") or e.get("location")):
                    errors.append("evidence object needs source or location: %r" % (e,))
            else:
                errors.append("evidence entry must be a string or object")

    unc = data["uncertainties"]
    if isinstance(unc, str):
        unc = [unc]
    if not isinstance(unc, list):
        errors.append("uncertainties must be a string or list")

    result = data["result"]
    if not isinstance(result, dict):
        errors.append("result must be an object")
        return errors, warns

    deliverables = result.get("deliverables")
    checklist = result.get("checklist")
    if not isinstance(deliverables, list) or not deliverables:
        errors.append("result.deliverables must be a non-empty list")
    else:
        seen = {}
        for d in deliverables:
            label = d.get("passage")
            if not isinstance(label, str) or not re.fullmatch(r"E\d{2}", label or ""):
                errors.append("deliverable.passage must match E##: %r" % (label,))
                continue
            if label in seen:
                errors.append("duplicate deliverable: %s" % label)
            seen[label] = d
            if not isinstance(d.get("replacement"), str) or not d["replacement"].strip():
                errors.append("%s: replacement must be non-empty text" % label)
        got_labels = set(seen)
        for lab in expected:
            if lab not in got_labels:
                errors.append("missing deliverable: %s" % lab)

    if not isinstance(checklist, list) or not checklist:
        errors.append("result.checklist must be a non-empty list")
    else:
        for row in checklist:
            label = row.get("passage")
            items = row.get("items")
            if not isinstance(label, str):
                errors.append("checklist row missing passage")
            if not isinstance(items, list) or not items:
                errors.append("checklist[%s].items must be non-empty" % (label,))
            else:
                for it in items:
                    if not isinstance(it, dict):
                        errors.append("checklist item must be an object")
                        continue
                    for field in ("item", "original", "revised", "state"):
                        if field not in it:
                            errors.append("checklist item missing field %r" % field)

    return errors, warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("result", help="path to result.json")
    ap.add_argument("--expect", default="",
                    help="comma-separated expected passage labels, e.g. E01,..,E08")
    args = ap.parse_args()
    with open(args.result, encoding="utf-8") as f:
        data = json.load(f)
    expected = [x.strip() for x in args.expect.split(",") if x.strip()]
    errors, warns = validate(data, expected)
    for w in warns:
        print("warn: " + w)
    if errors:
        for e in errors:
            print("error: " + e)
        return 1
    print("valid result.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())