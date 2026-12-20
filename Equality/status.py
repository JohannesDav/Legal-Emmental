#!/usr/bin/env python3
"""Progress report for the Equality agent.

Usage:
    python3 status.py [project_dir]                  # one-off report
    python3 status.py [project_dir] --watch [SEC]    # refresh every SEC seconds (default 30)
    python3 status.py [project_dir] --top N          # show the N highest-ranked findings (default 10)
    python3 status.py [project_dir] --effect EFFECT  # only rank findings with this effect

Findings are ranked by impact.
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


EFFECTS = ["positive", "negative", "mixed"]


def snapshot(root):
    history, bad_h = load(root / "history.jsonl")
    findings, bad_f = load(root / "findings.jsonl")

    law_ids = {r.get("id") for r in history}
    titles = {r.get("id"): r.get("title", "") for r in history}
    valid = [
        f for f in findings
        if num(f.get("impact"), 1, 10)
        and f.get("effect") in EFFECTS
    ]
    chars = Counter()
    for f in valid:
        c = f.get("characteristics")
        if isinstance(c, list):
            chars.update(str(x) for x in c)
    in_progress = {f.get("law_id") for f in findings} - law_ids
    actual = Counter(f.get("law_id") for f in findings)

    return {
        "laws": len(history),
        "findings": len(findings),
        "laws_with_findings": sum(1 for r in history if actual.get(r.get("id"), 0) > 0),
        "in_progress": sorted(str(x) for x in in_progress),
        "high_impact": sum(1 for f in valid if f["impact"] >= 7),
        "with_basis": sum(1 for f in valid if f.get("constitutional_basis")),
        "effect": Counter(f["effect"] for f in valid),
        "characteristics": chars,
        "impact": Counter(int(f["impact"]) for f in valid),
        "valid": valid,
        "titles": titles,
        "issues": {
            "malformed lines": bad_h + bad_f,
            "duplicate law IDs": sum(n - 1 for n in Counter(r.get("id") for r in history).values() if n > 1),
            "duplicate finding IDs": sum(n - 1 for n in Counter(f.get("id") for f in findings).values() if n > 1),
            "findings with missing or invalid impact or effect": len(findings) - len(valid),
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


def report(root, s, top, effect, start=None):
    out = []
    w = out.append
    w(f"Equality: {root.resolve()}   {time.strftime('%Y-%m-%d %H:%M:%S')}")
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
    w(f"  High impact (>= 7)                    {s['high_impact']:>5}" + rate(s, start, "high_impact"))
    w(f"  Required or permitted by Constitution {s['with_basis']:>5}")
    w("  Effect       " + bar(s["effect"], EFFECTS, EFFECTS))
    w("  Impact       " + bar(s["impact"], range(1, 11), [str(k) for k in range(1, 11)]))
    if s["characteristics"]:
        w("")
        w("CHARACTERISTICS")
        for k, v in s["characteristics"].most_common():
            w(f"  {v:>5}  {k}")
    pool = [f for f in s["valid"] if effect is None or f["effect"] == effect]
    ranked = sorted(pool, key=lambda f: f["impact"], reverse=True)
    if ranked and top:
        w("")
        label = f"impact, {effect} only" if effect else "impact"
        w(f"TOP {min(top, len(ranked))}  ({label})")
        w("  imp  effect    basis  law")
        for f in ranked[:top]:
            law = str(f.get("law_id", ""))
            title = s["titles"].get(f.get("law_id"), "")
            basis = "yes" if f.get("constitutional_basis") else "-"
            w(f"  {f['impact']:>3}  {f['effect']:<8}  {basis:<5}  {law}  {title[:50]}")
            w(f"       {', '.join(map(str, f.get('characteristics') or []))[:60]}")
            w(f"       {str(f.get('summary', ''))[:110]}")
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
    p.add_argument("--effect", choices=EFFECTS)
    args = p.parse_args()
    root = Path(args.project_dir)
    if not (root / "history.jsonl").exists() and not (root / "findings.jsonl").exists():
        sys.exit(f"No history.jsonl or findings.jsonl found in {root.resolve()}")

    if args.watch is None:
        print(report(root, snapshot(root), args.top, args.effect))
        return

    start = None
    try:
        while True:
            s = snapshot(root)
            if start is None:
                start = {k: v for k, v in s.items() if isinstance(v, int)}
                start["_t"] = time.time()
            os.system("cls" if os.name == "nt" else "clear")
            print(report(root, s, args.top, args.effect, start))
            print(f"\nRefreshing every {args.watch:g}s. Rates are since this watch started. Ctrl+C to quit.")
            time.sleep(args.watch)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
