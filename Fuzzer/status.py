#!/usr/bin/env python3
"""Progress report for the Fuzzer agent.

Usage:
    python3 status.py [project_dir]                 # one-off report
    python3 status.py [project_dir] --watch [SEC]   # refresh every SEC seconds (default 30)
    python3 status.py [project_dir] --top N         # show the N highest-ranked discrepancies (default 10)
    python3 status.py [project_dir] --by impact     # rank by impact alone (or --by likelihood)

Discrepancies are ranked by impact x likelihood unless --by is given.
"""
import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

CLEAR = ("yes", "no")


def load(path):
    """Return (rows, malformed_count). Ignores a trailing line still being written."""
    if not path.exists():
        return [], 0
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.split("\n")
    rows, bad = [], 0
    for i, line in enumerate(lines):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            if i == len(lines) - 1 and not text.endswith("\n"):
                continue
            bad += 1
            continue
        if isinstance(obj, dict):
            rows.append(obj)
        else:
            bad += 1
    return rows, bad


def dupes(values):
    return sum(n - 1 for n in Counter(values).values() if n > 1)


def is_score(v):
    return isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 10


def score(f):
    return f["impact"] * f["likelihood"]


def snapshot(root):
    history, bad_h = load(root / "history.jsonl")
    cases, bad_c = load(root / "cases.jsonl")
    findings, bad_f = load(root / "findings.jsonl")

    law_ids = {r.get("id") for r in history}
    titles = {r.get("id"): r.get("title", "") for r in history}
    case_ids = {r.get("id") for r in cases}
    checked_ids = {r.get("case_id") for r in findings}
    case_by_id = {r.get("id"): r for r in cases}

    discrepancies = [
        f for f in findings
        if f.get("intended_outcome") in CLEAR
        and f.get("legal_outcome") in CLEAR
        and f.get("intended_outcome") != f.get("legal_outcome")
    ]
    agree = sum(
        1 for f in findings
        if f.get("intended_outcome") in CLEAR
        and f.get("intended_outcome") == f.get("legal_outcome")
    )
    unclear = sum(
        1 for f in findings
        if "unclear" in (f.get("intended_outcome"), f.get("legal_outcome"))
    )
    scored = [f for f in discrepancies if is_score(f.get("impact")) and is_score(f.get("likelihood"))]

    cases_per_law = Counter(r.get("law_id") for r in cases)
    in_progress = sorted(str(x) for x in set(cases_per_law) - law_ids)
    finished_cases = sum(n for law, n in cases_per_law.items() if law in law_ids)

    return {
        "laws": len(history),
        "cases": len(cases),
        "checked": len(findings),
        "unchecked": len(case_ids - checked_ids),
        "finished_cases": finished_cases,
        "zero_case_laws": sum(1 for r in history if cases_per_law.get(r.get("id"), 0) == 0),
        "in_progress": in_progress,
        "agree": agree,
        "unclear": unclear,
        "discrepancies": len(discrepancies),
        "impact": Counter(f["impact"] for f in scored),
        "likelihood": Counter(f["likelihood"] for f in scored),
        "scored": scored,
        "titles": titles,
        "case_by_id": case_by_id,
        "issues": {
            "malformed lines": bad_h + bad_c + bad_f,
            "duplicate law IDs": dupes([r.get("id") for r in history]),
            "duplicate case IDs": dupes([r.get("id") for r in cases]),
            "scenarios checked more than once": dupes([r.get("case_id") for r in findings]),
            "findings with unknown case_id": sum(1 for r in findings if r.get("case_id") not in case_ids),
            "discrepancies without valid impact and likelihood": len(discrepancies) - len(scored),
            "history counts not matching cases": sum(
                1 for r in history if r.get("scenarios") != cases_per_law.get(r.get("id"), 0)
            ),
        },
    }


def pct(part, whole):
    return f"{100 * part / whole:.0f}%" if whole else "-"


def rate(s, start, key):
    if not start:
        return ""
    hours = (time.time() - start["_t"]) / 3600
    delta = s[key] - start[key]
    if hours < 1 / 60:
        return f"  +{delta}"
    return f"  +{delta} ({delta / hours:.1f}/h)"


def report(root, s, top, by, start=None):
    out = []
    w = out.append
    w(f"Fuzzer: {root.resolve()}   {time.strftime('%Y-%m-%d %H:%M:%S')}")
    w("")
    w("PROGRESS")
    w(f"  Laws finished       {s['laws']:>5}{rate(s, start, 'laws')}"
      + (f"   avg scenarios/law {s['finished_cases'] / s['laws']:.1f}" if s["laws"] else ""))
    w(f"  Scenarios written   {s['cases']:>5}{rate(s, start, 'cases')}")
    w(f"  Scenarios checked   {s['checked']:>5}{rate(s, start, 'checked')}")
    w(f"  Not yet checked     {s['unchecked']:>5}")
    if s["zero_case_laws"]:
        w(f"  Laws with no scenarios {s['zero_case_laws']}")
    if s["in_progress"]:
        w(f"  In progress         {', '.join(s['in_progress'])}")
    w("")
    w("RESULTS")
    c = s["checked"]
    w(f"  Agree           {s['agree']:>5}  {pct(s['agree'], c):>4}")
    w(f"  Unclear         {s['unclear']:>5}  {pct(s['unclear'], c):>4}")
    w(f"  Discrepancies   {s['discrepancies']:>5}  {pct(s['discrepancies'], c):>4}"
      + rate(s, start, "discrepancies"))
    w("  Impact          " + "  ".join(f"{k}:{s['impact'].get(k, 0)}" for k in range(1, 11)))
    w("  Likelihood      " + "  ".join(f"{k}:{s['likelihood'].get(k, 0)}" for k in range(1, 11)))
    key = score if by == "score" else (lambda f: f[by])
    ranked = sorted(s["scored"], key=key, reverse=True)
    if ranked and top:
        w("")
        label = "impact x likelihood" if by == "score" else by
        w(f"TOP {min(top, len(ranked))}  ({label})")
        w("  score  imp  lik  case / law")
        for f in ranked[:top]:
            law = str(f.get("law_id", ""))
            title = s["titles"].get(f.get("law_id"), "")
            case = s["case_by_id"].get(f.get("case_id"), {})
            w(f"  {score(f):>5}  {f['impact']:>3}  {f['likelihood']:>3}  {f.get('case_id')}  {law}  {title[:45]}")
            w(f"                    {str(case.get('question', ''))[:100]}")
    problems = {k: v for k, v in s["issues"].items() if v}
    if problems:
        w("")
        w("DATA ISSUES")
        for k, v in problems.items():
            w(f"  {k}: {v}")
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("project_dir", nargs="?", default=".")
    p.add_argument("--watch", nargs="?", const=30, type=float, metavar="SEC")
    p.add_argument("--top", type=int, default=10, metavar="N")
    p.add_argument("--by", choices=["score", "impact", "likelihood"], default="score")
    args = p.parse_args()
    root = Path(args.project_dir)
    if not any((root / f).exists() for f in ("history.jsonl", "cases.jsonl", "findings.jsonl")):
        sys.exit(f"No history.jsonl, cases.jsonl or findings.jsonl found in {root.resolve()}")

    if args.watch is None:
        print(report(root, snapshot(root), args.top, args.by))
        return

    start = None
    try:
        while True:
            s = snapshot(root)
            if start is None:
                start = {k: v for k, v in s.items() if isinstance(v, int)}
                start["_t"] = time.time()
            os.system("cls" if os.name == "nt" else "clear")
            print(report(root, s, args.top, args.by, start))
            print(f"\nRefreshing every {args.watch:g}s. Rates are since this watch started. Ctrl+C to quit.")
            time.sleep(args.watch)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
