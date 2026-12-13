#!/usr/bin/env python3
"""Read a Hevy export (CSV, one row per set) and turn it into batches for the Hardly tool `import_workouts`.

    python3 hevy_import.py hevy_workouts.csv [--out hardly-import] [--map extra.json] [--accept-near]

Writes <out>/report.json (what goes in, what is left out and why) and <out>/batch-001.json ... (up to 50 workouts
each, oldest first; the content of a file is the `workouts` argument, `source` is "hevy"). Nothing is sent anywhere.

Exercise names are matched through hevy_names.json beside this file: an exact match is imported, a "near" match
(same movement, other implement or support) only with --accept-near, cardio and unknown names never.
--map adds or overrides matches: {"Hevy name": "ex-id"} (null = leave this exercise out).
Only the standard library is used."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from datetime import datetime
from pathlib import Path

LB = 0.45359237
BATCH = 50
DATE_FORMATS = ("%b %d, %Y, %I:%M %p", "%d %b %Y, %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M")
NEEDED = ("title", "start_time", "exercise_title", "set_type", "reps")


class NotHevy(ValueError):
    """The file is not a Hevy export this reader understands."""


def _when(text: str) -> datetime:
    for f in DATE_FORMATS:
        try:
            return datetime.strptime(text.strip(), f)
        except ValueError:
            pass
    raise NotHevy(f"cannot read the date {text!r} — export from Hevy with the app set to English")


def _num(text: str | None) -> float | None:
    try:
        return float(text) if text not in (None, "") else None
    except ValueError:
        return None


def parse(text: str) -> list[dict]:
    """Rows -> workouts as Hevy has them: [{title, start, exercises: [{name, note, sets: [{type, kg, reps, seconds}]}]}].
    A workout is title + start time; an exercise block ends when the name changes or set_index starts again."""
    rows = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    fields = rows.fieldnames or []
    missing = [c for c in NEEDED if c not in fields]
    if missing or not ("weight_kg" in fields or "weight_lbs" in fields):
        raise NotHevy(f"not a Hevy export: column {(missing or ['weight_kg'])[0]} is missing (expected exercise_title, set_type, weight_kg, reps ...)")
    pounds = "weight_kg" not in fields
    workouts: dict[tuple, dict] = {}
    for r in rows:
        key = (r["title"], r["start_time"])
        w = workouts.get(key)
        if w is None:
            w = workouts[key] = {"title": r["title"].strip(), "start": _when(r["start_time"]), "exercises": []}
        index = _num(r.get("set_index"))
        last = w["exercises"][-1] if w["exercises"] else None
        if last is None or last["name"] != r["exercise_title"] or (index is not None and index <= last["index"]):
            last = {"name": r["exercise_title"], "note": (r.get("exercise_notes") or "").strip(), "sets": [], "index": -1}
            w["exercises"].append(last)
        last["index"] = index if index is not None else last["index"] + 1
        kg = _num(r.get("weight_lbs") if pounds else r.get("weight_kg"))
        last["sets"].append({"type": (r.get("set_type") or "normal").strip().lower(), "kg": None if kg is None else round(kg * LB, 2) if pounds else kg,
                             "reps": _num(r.get("reps")), "seconds": _num(r.get("duration_seconds"))})
    return sorted(workouts.values(), key=lambda w: w["start"])


def _match(name: str, names: dict, extra: dict, accept_near: bool) -> tuple[str, str | None, bool]:
    """(kind, exercise id, hold) — kind is 'id', 'near', 'cardio' or 'unmatched'."""
    if name in extra:
        return ("id", extra[name], False) if extra[name] else ("unmatched", None, False)
    to = names.get(name)
    if isinstance(to, str):
        return "id", to, False
    if isinstance(to, dict):
        if to.get("cardio"):
            return "cardio", None, False
        if to.get("id"):
            return "id", to["id"], bool(to.get("hold"))
        if to.get("near"):
            return ("id" if accept_near else "near"), to["near"], bool(to.get("hold"))
    return "unmatched", None, False


def convert(workouts: list[dict], names: dict, accept_near: bool = False, extra: dict | None = None) -> tuple[list[dict], dict]:
    """Hevy workouts -> (items for import_workouts, report). Nothing is guessed: what has no match is counted and left out."""
    extra = extra or {}
    report = {"workouts": len(workouts), "importedWorkouts": 0, "sets": 0, "importedSets": 0, "skippedWorkouts": [],
              "unmatched": {}, "near": {}, "cardio": {}, "noWeight": {}, "skippedSets": {}}
    bump = lambda box, name, n=1: box.__setitem__(name, box.get(name, 0) + n)  # noqa: E731
    items = []
    for w in workouts:
        day, notes, out = w["start"].date().isoformat(), [], []
        for e in w["exercises"]:
            n = len(e["sets"])
            report["sets"] += n
            kind, ex_id, hold = _match(e["name"], names, extra, accept_near)
            if kind == "near":
                box = report["near"].setdefault(e["name"], {"id": ex_id, "sets": 0})
                box["sets"] += n
                continue
            if kind != "id":
                bump(report[kind], e["name"], n)
                continue
            sets = []
            for s in e["sets"]:
                reps = s["reps"] if s["reps"] else (s["seconds"] if hold else None)
                kg = s["kg"]
                if not reps or not 1 <= reps <= 200 or (kg is not None and not 0 <= kg <= 1000):
                    bump(report["skippedSets"], e["name"])           # a timed set of a non-hold, no reps, a value out of range
                    continue
                if kg is None and not hold:
                    bump(report["noWeight"], e["name"])               # imported as bodyweight (0 kg) — worth a look
                sets.append({"weightKg": float(kg or 0), "reps": int(reps), **({"warmup": True} if s["type"] == "warmup" else {})})
            if sets:
                out.append({"exerciseId": ex_id, "sets": sets})
                report["importedSets"] += len(sets)
                if e["note"]:
                    notes.append(f"{e['name']}: {e['note']}")
        if not out:
            report["skippedWorkouts"].append({"date": day, "name": w["title"]})
            continue
        key = f"hevy-{w['start']:%Y%m%d%H%M}-{hashlib.sha1(w['title'].encode()).hexdigest()[:8]}"
        items.append({"key": key, "date": day, **({"name": w["title"][:80]} if w["title"] else {}),
                      **({"notes": "\n".join(notes)[:1000]} if notes else {}), "exercises": out})
        report["importedWorkouts"] += 1
    return items, report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Hevy export -> batches for Hardly's import_workouts")
    ap.add_argument("csv")
    ap.add_argument("--out", default="hardly-import")
    ap.add_argument("--map", help='JSON file {"Hevy name": "ex-id" | null} with matches confirmed by the user')
    ap.add_argument("--accept-near", action="store_true", help="import the near matches too")
    a = ap.parse_args(argv)
    names = json.loads((Path(__file__).with_name("hevy_names.json")).read_text(encoding="utf-8"))
    extra = json.loads(Path(a.map).read_text(encoding="utf-8")) if a.map else {}
    try:
        items, report = convert(parse(Path(a.csv).read_text(encoding="utf-8")), names, a.accept_near, extra)
    except NotHevy as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("batch-*.json"):
        old.unlink()
    files = []
    for i in range(0, len(items), BATCH):
        f = out / f"batch-{i // BATCH + 1:03d}.json"
        f.write_text(json.dumps(items[i:i + BATCH], ensure_ascii=False), encoding="utf-8")
        files.append(f.name)
    (out / "report.json").write_text(json.dumps({**report, "source": "hevy", "batches": files}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{report['importedWorkouts']} of {report['workouts']} workouts, {report['importedSets']} of {report['sets']} sets -> {len(files)} batch file(s) in {out}/")
    for title, key in (("No match (left out)", "unmatched"), ("Near match (left out; --accept-near or --map)", "near"), ("Cardio (left out)", "cardio"),
                       ("No weight in Hevy -> imported as bodyweight, 0 kg", "noWeight"), ("Sets left out (timed, no reps, out of range)", "skippedSets")):
        if report[key]:
            print(f"\n{title}:")
            for name, v in sorted(report[key].items(), key=lambda kv: -(kv[1]["sets"] if isinstance(kv[1], dict) else kv[1])):
                print(f"  {name}: {v['sets']} sets -> {v['id']}" if isinstance(v, dict) else f"  {name}: {v} sets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
