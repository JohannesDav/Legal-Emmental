#!/usr/bin/env python3
"""Progress report for the Constitution agent.

Usage:
    python3 status.py [project_dir]                    # one-off report
    python3 status.py [project_dir] --watch [SEC]      # refresh every SEC seconds (default 30)
    python3 status.py [project_dir] --top N            # show the N highest-ranked findings (default 10)
    python3 status.py [project_dir] --by probability   # rank by conflict probability alone instead
    python3 status.py [project_dir] --instrument act   # only rank findings in acts (or ordinances)

Findings are ranked by conflict probability x impact unless --by probability is given.
"""
import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path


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


def num(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi


INSTRUMENTS = ["act", "ordinance"]


def score(f):
    return f["conflict_probability"] / 100 * f["impact"]


def snapshot(root):
    history, bad_h = load(root / "history.jsonl")
    findings, bad_f = load(root / "findings.jsonl")

    law_ids = {r.get("id") for r in history}
    titles = {r.get("id"): r.get("title", "") for r in history}
    valid = [
        f for f in findings
        if num(f.get("conflict_probability"), 0, 100)
        and num(f.get("impact"), 1, 10)
        and f.get("instrument") in INSTRUMENTS
    ]
    in_progress = {f.get("law_id") for f in findings} - law_ids
    actual = Counter(f.get("law_id") for f in findings)

    return {
        "laws": len(history),
        "findings": len(findings),
        "laws_with_findings": sum(1 for r in history if actual.get(r.get("id"), 0) > 0),
        "in_progress": sorted(str(x) for x in in_progress),
        "likely": sum(1 for f in valid if f["conflict_probability"] > 50),
        "strong": sum(1 for f in valid if f["conflict_probability"] >= 70 and f["impact"] >= 5),
        "likely_by_instrument": Counter(f["instrument"] for f in valid if f["conflict_probability"] > 50),
        "instrument": Counter(f["instrument"] for f in valid),
        "probability": Counter(min(int(f["conflict_probability"]) // 10, 9) for f in valid),
        "impact": Counter(int(f["impact"]) for f in valid),
        "valid": valid,
        "titles": titles,
        "issues": {
            "malformed lines": bad_h + bad_f,
            "duplicate law IDs": sum(n - 1 for n in Counter(r.get("id") for r in history).values() if n > 1),
            "duplicate finding IDs": sum(n - 1 for n in Counter(f.get("id") for f in findings).values() if n > 1),
            "findings with missing or invalid scores or instrument": len(findings) - len(valid),
            "history counts not matching findings": sum(
                1 for r in history if r.get("findings") != actual.get(r.get("id"), 0)
            ),
        },
    }


def rate(s, start, key):
    if not start:
        return ""
    hours = (time.time() - start["_t"]) / 3600
    delta = s[key] - start[key]
    if hours < 1 / 60:
        return f"  +{delta}"
    return f"  +{delta} ({delta / hours:.1f}/h)"


def bar(counter, keys, labels):
    return "  ".join(f"{lab}:{counter.get(k, 0)}" for k, lab in zip(keys, labels))


def report(root, s, top, by, instrument, start=None):
    out = []
    w = out.append
    w(f"Constitution: {root.resolve()}   {time.strftime('%Y-%m-%d %H:%M:%S')}")
    w("")
    w("PROGRESS")
    w(f"  Laws reviewed       {s['laws']:>5}{rate(s, start, 'laws')}")
    w(f"  Laws with findings  {s['laws_with_findings']:>5}"
      + (f"   ({100 * s['laws_with_findings'] / s['laws']:.0f}%)" if s["laws"] else ""))
    w(f"  Findings            {s['findings']:>5}{rate(s, start, 'findings')}"
      + (f"   avg/law {s['findings'] / s['laws']:.1f}" if s["laws"] else ""))
    if s["in_progress"]:
        w(f"  In progress         {', '.join(s['in_progress'])}")
    w("")
    w("SCORES")
    w(f"  Likely conflict (> 50%)                       {s['likely']:>5}" + rate(s, start, "likely"))
    w(f"    in acts {s['likely_by_instrument'].get('act', 0)}, in ordinances {s['likely_by_instrument'].get('ordinance', 0)}")
    w(f"  Strong (probability >= 70% and impact >= 5)   {s['strong']:>5}" + rate(s, start, "strong"))
    w("  Instrument   " + bar(s["instrument"], INSTRUMENTS, INSTRUMENTS))
    w("  Probability  " + bar(s["probability"], range(10), [f"{10 * k}s" for k in range(10)]))
    w("  Impact       " + bar(s["impact"], range(1, 11), [str(k) for k in range(1, 11)]))
    key = (lambda f: f["conflict_probability"]) if by == "probability" else score
    pool = [f for f in s["valid"] if instrument is None or f["instrument"] == instrument]
    ranked = sorted(pool, key=key, reverse=True)
    if ranked and top:
        w("")
        label = "probability" if by == "probability" else "probability x impact"
        if instrument:
            label += f", {instrument}s only"
        w(f"TOP {min(top, len(ranked))}  ({label})")
        w("  score  prob  imp  instr      law")
        for f in ranked[:top]:
            law = str(f.get("law_id", ""))
            title = s["titles"].get(f.get("law_id"), "")
            w(f"  {score(f):5.1f}  {f['conflict_probability']:>4}  {f['impact']:>3}  {f['instrument']:<9}  {law}  {title[:45]}")
            w(f"         vs {', '.join(map(str, f.get('constitutional_provisions') or []))[:100]}")
            w(f"         {str(f.get('summary', ''))[:110]}")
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
    p.add_argument("--by", choices=["score", "probability"], default="score")
    p.add_argument("--instrument", choices=INSTRUMENTS)
    args = p.parse_args()
    root = Path(args.project_dir)
    if not (root / "history.jsonl").exists() and not (root / "findings.jsonl").exists():
        sys.exit(f"No history.jsonl or findings.jsonl found in {root.resolve()}")

    if args.watch is None:
        print(report(root, snapshot(root), args.top, args.by, args.instrument))
        return

    start = None
    try:
        while True:
            s = snapshot(root)
            if start is None:
                start = {k: v for k, v in s.items() if isinstance(v, int)}
                start["_t"] = time.time()
            os.system("cls" if os.name == "nt" else "clear")
            print(report(root, s, args.top, args.by, args.instrument, start))
            print(f"\nRefreshing every {args.watch:g}s. Rates are since this watch started. Ctrl+C to quit.")
            time.sleep(args.watch)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
