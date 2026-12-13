#!/usr/bin/env python3
"""Read a Hevy export (CSV, one row per set) and turn it into batches for the Hardly tool `import_workouts`.

    1.  python3 hevy_import.py workouts.csv                      -> <out>/names.json: the exercise names in the file
    2.  ask Hardly which exercises they are: the tool `match_exercises` with those names; save its answer as a file
    3.  python3 hevy_import.py workouts.csv --matches answer.json [--map pairs.json]
                                                                 -> <out>/report.json and <out>/batch-001.json ...

A batch file is the `workouts` argument of one `import_workouts` call (`source` is "hevy"), up to 50 workouts,
oldest first. Nothing is sent anywhere by this script.

Only what Hardly matched by name (or the user paired before) goes in. For the rest the answer carries suggestions:
show them to the user, and put what they confirm into --map: {"Hevy name": "ex-id"} (null = leave this exercise out).
Timed sets go in for cardio exercises (time and distance) and for holds (plank, dead hang ...: seconds = reps).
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
                             "reps": _num(r.get("reps")), "seconds": _num(r.get("duration_seconds")), "km": _num(r.get("distance_km")), "rpe": _num(r.get("rpe"))})
    return sorted(workouts.values(), key=lambda w: w["start"])


HOLDS = {"ex-plank", "ex-side-plank", "ex-dead-hang", "ex-hollow-hold"}     # timed sets of these go in as seconds = reps


def names(workouts: list[dict]) -> list[dict]:
    """The exercise names in the file, most sets first: [{name, sets}] — what to ask `match_exercises` about."""
    seen: dict[str, int] = {}
    for w in workouts:
        for e in w["exercises"]:
            seen[e["name"]] = seen.get(e["name"], 0) + len(e["sets"])
    return [{"name": n, "sets": k} for n, k in sorted(seen.items(), key=lambda kv: (-kv[1], kv[0]))]


def convert(workouts: list[dict], matches: list[dict], extra: dict | None = None) -> tuple[list[dict], dict]:
    """Hevy workouts -> (items for import_workouts, report). `matches` is the answer of `match_exercises`
    ([{name, exerciseId, suggestions}]); `extra` are pairs the user confirmed ({name: id | None}) and win.
    Nothing is guessed: a name without an exercise is counted and left out, with Hardly's suggestions beside it."""
    extra = extra or {}
    found = {m["name"]: m for m in matches}
    extra_cardio = {m["exerciseId"] for m in matches if m.get("cardio") and m.get("exerciseId")}     # a --map pair onto a cardio exercise
    ids = {name: (extra[name] if name in extra else (found.get(name) or {}).get("exerciseId")) for name in {e["name"] for w in workouts for e in w["exercises"]}}
    report = {"workouts": len(workouts), "importedWorkouts": 0, "sets": 0, "importedSets": 0, "skippedWorkouts": [],
              "unmatched": {}, "noWeight": {}, "skippedSets": {}}
    bump = lambda box, name, n=1: box.__setitem__(name, box.get(name, 0) + n)  # noqa: E731
    items = []
    for w in workouts:
        day, notes, out, by_reserve = w["start"].date().isoformat(), [], [], False
        for e in w["exercises"]:
            n = len(e["sets"])
            report["sets"] += n
            ex_id = ids.get(e["name"])
            if not ex_id:
                box = report["unmatched"].setdefault(e["name"], {"sets": 0, "suggestions": (found.get(e["name"]) or {}).get("suggestions") or []})
                box["sets"] += n
                continue
            hold, sets = ex_id in HOLDS, []
            if (found.get(e["name"]) or {}).get("cardio") or ex_id in extra_cardio:
                # cardio: every row with a time is one block (seconds, and kilometres when Hevy has them)
                for s in e["sets"]:
                    if s["seconds"] and 0 < s["seconds"] <= 86400:
                        sets.append({"durationSeconds": int(round(s["seconds"])), **({"distanceKm": round(s["km"], 3)} if s.get("km") and 0 < s["km"] <= 1000 else {})})
                    else:
                        bump(report["skippedSets"], e["name"])
                if sets:
                    out.append({"exerciseId": ex_id, "sets": sets})
                    report["importedSets"] += len(sets)
                continue
            for s in e["sets"]:
                reps = s["reps"] if s["reps"] else (s["seconds"] if hold else None)
                kg = s["kg"]
                if not reps or not 1 <= reps <= 200 or (kg is not None and not 0 <= kg <= 1000):
                    bump(report["skippedSets"], e["name"])           # a timed set of a non-hold, no reps, a value out of range
                    continue
                if kg is None and not hold:
                    bump(report["noWeight"], e["name"])               # imported as bodyweight (0 kg) — worth a look
                # Hevy gave an RPE: the set carries the reserve (10 - RPE, halves up, 0-4) and the workout is an RIR workout
                rpe = s.get("rpe") if s["type"] != "warmup" else None
                rir = max(0, min(4, int(10 - rpe + 0.5))) if rpe is not None and 1 <= rpe <= 10 else None
                by_reserve = by_reserve or rir is not None
                sets.append({"weightKg": float(kg or 0), "reps": int(reps), **({"warmup": True} if s["type"] == "warmup" else {}), **({"reserve": rir} if rir is not None else {})})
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
                      **({"notes": "\n".join(notes)[:1000]} if notes else {}), **({"byReserve": True} if by_reserve else {}), "exercises": out})
        report["importedWorkouts"] += 1
    return items, report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Hevy export -> batches for Hardly's import_workouts")
    ap.add_argument("csv")
    ap.add_argument("--out", default="hardly-import")
    ap.add_argument("--matches", help="the answer of the Hardly tool match_exercises, saved as JSON")
    ap.add_argument("--map", help='JSON file {"Hevy name": "ex-id" | null} with pairs confirmed by the user')
    a = ap.parse_args(argv)
    try:
        workouts = parse(Path(a.csv).read_text(encoding="utf-8"))
    except NotHevy as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if not a.matches:
        listed = names(workouts)
        (out / "names.json").write_text(json.dumps([n["name"] for n in listed], ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(workouts)} workouts, {len(listed)} different exercises. Names written to {out}/names.json.")
        print("Next: call the Hardly tool match_exercises with those names, save its answer to a file and run again with --matches <file>.")
        return 0
    matches = json.loads(Path(a.matches).read_text(encoding="utf-8"))
    if isinstance(matches, dict):
        matches = matches.get("matches") or []
    extra = json.loads(Path(a.map).read_text(encoding="utf-8")) if a.map else {}
    items, report = convert(workouts, matches, extra)
    for old in out.glob("batch-*.json"):
        old.unlink()
    files = []
    for i in range(0, len(items), BATCH):
        f = out / f"batch-{i // BATCH + 1:03d}.json"
        f.write_text(json.dumps(items[i:i + BATCH], ensure_ascii=False), encoding="utf-8")
        files.append(f.name)
    (out / "report.json").write_text(json.dumps({**report, "source": "hevy", "batches": files}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{report['importedWorkouts']} of {report['workouts']} workouts, {report['importedSets']} of {report['sets']} sets -> {len(files)} batch file(s) in {out}/")
    if report["unmatched"]:
        print("\nNo exercise (left out; ask the user, then --map):")
        for name, v in sorted(report["unmatched"].items(), key=lambda kv: -kv[1]["sets"]):
            print(f"  {name}: {v['sets']} sets" + (f" - suggestions: {', '.join(v['suggestions'])}" if v["suggestions"] else ""))
    for title, key in (("No weight in Hevy -> imported as bodyweight, 0 kg", "noWeight"), ("Sets left out (timed, no reps, out of range)", "skippedSets")):
        if report[key]:
            print(f"\n{title}:")
            for name, v in sorted(report[key].items(), key=lambda kv: -kv[1]):
                print(f"  {name}: {v} sets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
