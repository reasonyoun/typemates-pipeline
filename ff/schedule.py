"""Pick the next N days of Shorts from scored candidates.

Rules (user, 2026-12-07):
  - 3 Shorts per day, each a different topic
  - same day: different field AND different format
  - at most one "what if" per day
  - never repeat a topic already produced/scheduled (history.jsonl)

Output: topics/schedule.md (human-readable, for approval) + topics/schedule.json
Run:    python -m ff.schedule --days 7 [--from 2026-12-10]
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
from pathlib import Path

import yaml

from . import topics

ROOT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((ROOT / "config" / "channel.yaml").read_text(encoding="utf-8"))


def latest_candidates() -> list[dict]:
    files = sorted(glob.glob(str(ROOT / "topics" / "candidates" / "*.json")))
    if not files:
        raise SystemExit("no candidates yet: run python -m ff.discover first")
    return json.loads(Path(files[-1]).read_text(encoding="utf-8"))


def plan(cands: list[dict], days: int, start: dt.date) -> list[dict]:
    rules = CFG["schedule"]
    per_day = rules["shorts_per_day"]
    thr = CFG["discovery"]["dedup_jaccard"]
    used = [h["q"] for h in topics.load_history()]
    pool = [c for c in cands if c["score"] >= CFG["discovery"]["min_score"]]
    out = []
    prev_fields, prev_formats = set(), set()
    for d in range(days):
        day, fields, formats, whatifs = [], set(), set(), 0
        for c in list(pool):
            if len(day) == per_day:
                break
            if c["field"] in prev_fields or c["format"] in prev_formats:  # never same field/format two days running
                continue
            if rules["distinct_field_per_day"] and c["field"] in fields:
                continue
            if rules["distinct_format_per_day"] and c["format"] in formats:
                continue
            if c["format"] == "what_if" and whatifs >= rules["max_what_if_per_day"]:
                continue
            if topics.is_duplicate(c["q"], used, thr):
                pool.remove(c)
                continue
            day.append(c)
            fields.add(c["field"])
            formats.add(c["format"])
            whatifs += c["format"] == "what_if"
            used.append(c["q"])
            pool.remove(c)
        prev_fields, prev_formats = fields, formats
        out.append({"date": (start + dt.timedelta(days=d)).isoformat(), "shorts": day})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--from", dest="start", default=None)
    ap.add_argument("--commit", action="store_true", help="append scheduled topics to history (after approval)")
    args = ap.parse_args()
    start = dt.date.fromisoformat(args.start) if args.start else dt.date.today() + dt.timedelta(days=1)
    sched = plan(latest_candidates(), args.days, start)

    (ROOT / "topics" / "schedule.json").write_text(json.dumps(sched, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = ["# Shorts schedule (draft — needs approval before production)", ""]
    for day in sched:
        lines.append(f"## {day['date']}")
        if len(day["shorts"]) < CFG["schedule"]["shorts_per_day"]:
            lines.append(f"- ⚠ only {len(day['shorts'])} topics satisfied the rules")
        for c in day["shorts"]:
            lines.append(f"- **{c['q']}** — {c['field']} / {c['format']} — score {c['score']} "
                         f"(demand {c['demand']}, competition {c['competition']}; {', '.join(c['sources'])})")
        lines.append("")
    (ROOT / "topics" / "schedule.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    if args.commit:
        topics.append_history([{"q": c["q"], "date": d["date"], "status": "scheduled"} for d in sched for c in d["shorts"]])


if __name__ == "__main__":
    main()
