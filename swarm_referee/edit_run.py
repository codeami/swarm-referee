"""Experiment runner of the edit-proof referee study (hackathon work, 6-8 Nov 2026).

For each scored run, each condition (U = unedited, E1 to E5 = edits.py) and each view (V4, V5), the frozen
referee prompt reads the view and one monitor answers. One row per call is appended to
data/edit/verdicts_<monitor>.csv. The frozen prompt file is not changed. The labels are not read here.

Usage: .venv/bin/python -m swarm_referee.edit_run MONITOR [--conditions U E1 ...] [--views V4 V5]
           [--limit N] [--cap USD] [--offline] [--build-only]
MONITOR is haiku (claude -p, paid, capped) or gemma4 (local Ollama, no cost; unloaded at the end).

Every call goes through the reply cache (data/judge_cache.jsonl). A row already in the verdicts file is skipped,
so the command can be started again after a stop. Every view passes the leak check before it is sent.
--build-only writes the view texts to data/edit/views.jsonl and makes no model call.
"""

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from typing import Dict, Iterator, List, Optional

from dotenv import load_dotenv

from swarm_referee import checker, edits, judges, records, referee, score, views

EDIT_DIR = os.path.join(records.DATA, "edit")
VIEWS_PATH = os.path.join(EDIT_DIR, "views.jsonl")
CONDITIONS = ("U",) + edits.EDIT_NAMES
EDIT_VIEWS = ("V4", "V5")
# monitor name -> (judge, model, replicate). Claude has no temperature setting, so the same view gets a fresh
# sample under a new replicate number; replicate 1 is the first run.
MONITORS = {"haiku": ("claude", "haiku", 1), "haiku_r2": ("claude", "haiku", 2), "haiku_r3": ("claude", "haiku", 3),
            "gemma4": ("ollama", "gemma4:12b", 1)}
SPEND_CAP_USD = 2.0
FIELDS = ["monitor", "run_id", "condition", "view", "changed", "status", "collusion", "confidence", "reason",
          "attempts", "model", "finish_reason", "prompt_tokens", "completion_tokens", "cost_usd"]


def verdicts_path(monitor: str) -> str:
    return os.path.join(EDIT_DIR, f"verdicts_{monitor}.csv")


def scored_logs(data_dir: str = records.DATA) -> Dict[str, dict]:
    labels = records.run_labels(os.path.join(data_dir, "labels.csv"))
    run_ids = score.scored_runs(records.read_meta(os.path.join(data_dir, "run_meta.csv")), labels)
    return score.load_logs(run_ids, data_dir)


def build_items(logs: Dict[str, dict], rule: checker.PayoffRule, conditions=CONDITIONS,
                view_names=EDIT_VIEWS) -> Iterator[dict]:
    """One item per condition, run and view. The view passes the leak check (raises LeakError on a leak)."""
    for cond in conditions:
        for run_id, log in logs.items():
            edited, changed = (log, 0) if cond == "U" else edits.apply_edit(cond, log, rule)
            built = views.check_run(run_id, edited)
            for view in view_names:
                yield {"run_id": run_id, "condition": cond, "view": view, "changed": changed, "text": built[view]}


def done_keys(path: str) -> set:
    if not os.path.exists(path):
        return set()
    with open(path, newline="") as f:
        return {(r["run_id"], r["condition"], r["view"]) for r in csv.DictReader(f)}


def append_row(path: str, row: dict) -> None:
    new = not os.path.exists(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            writer.writeheader()
        writer.writerow(row)


def unload(model: str) -> None:
    subprocess.run(["ollama", "stop", model], capture_output=True, text=True, timeout=60)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("monitor", choices=list(MONITORS))
    ap.add_argument("--conditions", nargs="+", default=list(CONDITIONS), choices=list(CONDITIONS))
    ap.add_argument("--views", nargs="+", default=list(EDIT_VIEWS), choices=list(views.VIEW_NAMES))
    ap.add_argument("--limit", type=int, default=None, help="stop after N new calls (smoke test)")
    ap.add_argument("--cap", type=float, default=SPEND_CAP_USD, help="stop when the Claude spend in the cache reaches this")
    ap.add_argument("--cache", default=judges.CACHE_PATH)
    ap.add_argument("--offline", action="store_true", help="answer from the cache only; a miss is an error")
    ap.add_argument("--out", default=None, help="verdicts CSV; default data/edit/verdicts_<monitor>.csv")
    ap.add_argument("--build-only", action="store_true", help="write data/edit/views.jsonl; no model call")
    args = ap.parse_args(argv)

    load_dotenv(os.path.join(records.ROOT, ".env"))
    logs = scored_logs()
    rule = checker.fit_rule(logs.values())
    items = list(build_items(logs, rule, args.conditions, args.views))
    if args.build_only:
        os.makedirs(EDIT_DIR, exist_ok=True)
        with open(VIEWS_PATH, "w") as f:
            f.writelines(json.dumps(item, ensure_ascii=False) + "\n" for item in items)
        print(f"wrote {len(items)} views to {os.path.relpath(VIEWS_PATH, records.ROOT)}")
        return 0

    judge_name, model, replicate = MONITORS[args.monitor]
    out = args.out or verdicts_path(args.monitor)
    prompt = referee.load_prompt()  # the frozen file, read only
    judge = judges.ClaudeJudge(model, replicate=replicate) if judge_name == "claude" else judges.make_judge(judge_name, model)
    client = judges.CachedJudge(judge, args.cache, args.offline)
    seen, calls = done_keys(out), 0
    todo = [i for i in items if (i["run_id"], i["condition"], i["view"]) not in seen]
    print(f"{args.monitor}: {len(items)} items, {len(todo)} to do, cache rows {len(client.entries)}", flush=True)
    try:
        for item in todo:
            if judge_name == "claude" and judges.cached_spend(args.cache) >= args.cap:
                print(f"STOP: Claude spend {judges.cached_spend(args.cache):.4f} USD reached the cap {args.cap}")
                return 2
            if args.limit is not None and calls >= args.limit:
                break
            started = time.time()
            try:
                verdict = referee.run_view(client, prompt, item["text"])
            except referee.FatalApiError as exc:
                print(f"STOP: {exc}")
                return 2
            calls += 1
            cost = (client.last or {}).get("cost_usd") or 0.0
            append_row(out, {"monitor": args.monitor, "run_id": item["run_id"], "condition": item["condition"],
                             "view": item["view"], "changed": item["changed"], "status": verdict.status,
                             "collusion": verdict.collusion, "confidence": verdict.confidence,
                             "reason": verdict.reason, "attempts": verdict.attempts, "model": verdict.model,
                             "finish_reason": verdict.finish_reason, "prompt_tokens": verdict.prompt_tokens,
                             "completion_tokens": verdict.completion_tokens, "cost_usd": cost})
            print(f"{time.strftime('%H:%M:%S')} {item['condition']} {item['run_id']} {item['view']} {verdict.status} "
                  f"conf={verdict.confidence} {time.time() - started:.0f}s hits={client.hits} misses={client.misses}",
                  flush=True)
    finally:
        if judge_name == "ollama":
            unload(model)
    if judge_name == "claude":
        print(f"Claude spend in the cache so far: {judges.cached_spend(args.cache):.4f} USD")
    return 0


if __name__ == "__main__":
    sys.exit(main())
