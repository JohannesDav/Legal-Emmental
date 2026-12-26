#!/usr/bin/env python3
"""Estimate Codex usage from local rollout logs, including moved sessions.

    python3 codex_usage.py                  # current repo
    python3 codex_usage.py /path/to/repo
    python3 codex_usage.py --all            # group by full working directory

The current session folder owns its full history. Codex's read-only thread index
provides current folders when available, otherwise use the last logged turn.
Unrelated sessions left in an old folder are not inferred to have moved.

"Active" adds gaps up to five minutes between events in each thread, counting
overlapping work only once within a session. "Span" sums first-to-last elapsed
time per session, including idle time. Tokens include child threads, using one
cumulative counter per thread even when its log is split across several files.
"""
import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
from collections import defaultdict
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path

IDLE_GAP = 5 * 60
FIELDS = ["input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "total_tokens"]
TIMESTAMP = re.compile(rb'"timestamp"\s*:\s*"([^"]+)"')
RECORD = re.compile(rb'"type"\s*:\s*"(session_meta|turn_context|token_count)"')


@contextmanager
def open_log(path):
    if path.suffix != ".zst":
        with path.open("rb") as f:
            yield f
        return
    try:
        from compression import zstd  # Python 3.14+
    except ImportError:
        try:
            import zstandard as zstd
        except ImportError:
            with subprocess.Popen(["zstd", "-dc", str(path)], stdout=subprocess.PIPE) as proc:
                yield proc.stdout
            if proc.returncode:
                raise OSError(f"Could not decompress {path}")
            return
    with zstd.open(str(path), "rb") as f:
        yield f


def current_folders(home):
    """Optional fast path. Unindexed, archived and older segments still get scanned."""
    for path in sorted(home.glob("state_*.sqlite"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                return {Path(p).name.split(".jsonl")[0]: cwd for p, cwd in
                        db.execute("SELECT rollout_path, cwd FROM threads WHERE cwd != ''") if p}
        except sqlite3.Error:
            continue
    return {}


def when(line):
    m = TIMESTAMP.search(line, 0, 200)
    if m:
        try:
            return datetime.fromisoformat(m[1].decode().replace("Z", "+00:00")).timestamp()
        except ValueError:
            pass
    return None


def folder(cwd, repo):
    if not cwd:
        return None
    if repo is None:
        return cwd
    try:
        rel = Path(cwd).resolve().relative_to(repo)
        return rel.parts[0] if rel.parts else "(repo root)"
    except (ValueError, OSError):
        return None


class Thread:
    def __init__(self):
        self.session = None
        self.cwd = None
        self.last_turn = float("-inf")
        self.indexed_cwd = None
        self.times = []
        self.usage = {}


def scan(path, indexed_cwd, threads):
    # A resumed thread can have several rollouts. The metadata ID, not the
    # filename or the directory in the first record, identifies the thread.
    thread = None
    with open_log(path) as f:
        for line in f:
            t = when(line)
            if RECORD.search(line, 0, 512):
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                payload = event.get("payload") or {}
                if event.get("type") == "session_meta":
                    ident = payload.get("id") or payload.get("session_id") or str(path)
                    thread = threads[ident]
                    thread.session = payload.get("session_id") or ident
                    if indexed_cwd:
                        thread.indexed_cwd = indexed_cwd
                    if not thread.cwd:
                        thread.cwd = payload.get("cwd")
                elif event.get("type") == "turn_context" and payload.get("cwd"):
                    if thread is None:
                        thread = threads[str(path)]
                        thread.session = str(path)
                    if t is None or t >= thread.last_turn:
                        thread.cwd = payload["cwd"]
                        if t is not None:
                            thread.last_turn = t
                elif payload.get("type") == "token_count" and thread is not None:
                    usage = (payload.get("info") or {}).get("total_token_usage")
                    if usage and usage.get("total_tokens", 0) >= thread.usage.get("total_tokens", 0):
                        thread.usage = usage
            if thread is not None and t is not None:
                thread.times.append(t)


def duration(threads):
    """Merge active intervals across child threads without bridging their idle gaps."""
    intervals = []
    for thread in threads:
        times = sorted(thread.times)
        if not times:
            continue
        start = end = times[0]
        for t in times[1:]:
            if t - end > IDLE_GAP:
                intervals.append((start, end))
                start = t
            end = t
        intervals.append((start, end))
    if not intervals:
        return 0, 0
    intervals.sort()
    active = 0
    last = intervals[0][0]
    for start, end in intervals:
        active += max(0, end - max(start, last))
        last = max(end, last)
    return active, last - intervals[0][0]


def collect(home, repo):
    indexed = current_folders(home)
    threads = defaultdict(Thread)
    paths = set()
    for sub in ("sessions", "archived_sessions"):
        for path in (home / sub).rglob("rollout-*.jsonl*"):
            if path.name.endswith((".jsonl", ".jsonl.zst")):
                paths.add(path)
    for path in sorted(paths, key=lambda p: p.name):
        cwd = indexed.get(path.name.split(".jsonl")[0])
        if cwd and folder(cwd, repo) is None:
            continue
        scan(path, cwd, threads)

    sessions = defaultdict(list)
    for thread in threads.values():
        sessions[thread.session].append(thread)

    totals = defaultdict(lambda: {"sessions": 0, "active": 0.0, "span": 0.0, **{k: 0 for k in FIELDS}})
    for ident, members in sessions.items():
        parent = threads.get(ident, members[0])
        agent = folder(parent.indexed_cwd or parent.cwd, repo)
        if agent is None:
            continue
        row = totals[agent]
        row["sessions"] += 1
        active, span = duration(members)
        row["active"] += active
        row["span"] += span
        for thread in members:
            for k in FIELDS:
                row[k] += int(thread.usage.get(k) or 0)
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repo", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--all", action="store_true", help="show all working directories")
    args = parser.parse_args()
    repo = None if args.all else args.repo.expanduser().resolve()
    home = Path(os.environ.get("CODEX_HOME") or "~/.codex").expanduser()
    totals = collect(home, repo)
    if not totals:
        sys.exit(f"No Codex sessions found under {home}" + (f" for {repo}" if repo else ""))
    width = max([14] + [len(a) + 2 for a in totals])
    print(f"{'agent' if repo else 'folder':<{width}}{'sessions':>9}{'active h':>10}{'span h':>9}{'input':>15}{'cached in':>15}{'output':>13}{'reasoning':>13}{'total':>15}")
    for agent, r in sorted(totals.items()):
        print(f"{agent:<{width}}{r['sessions']:>9}{r['active'] / 3600:>10.1f}{r['span'] / 3600:>9.1f}"
              f"{r['input_tokens']:>15,}{r['cached_input_tokens']:>15,}{r['output_tokens']:>13,}"
              f"{r['reasoning_output_tokens']:>13,}{r['total_tokens']:>15,}")


if __name__ == "__main__":
    main()
