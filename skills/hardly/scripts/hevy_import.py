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
A workout's key is the same one the Hardly app's own import gives it, so the two can be mixed without doubling.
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


MILE = 1.609344


def _km(r: dict) -> float | None:
    """The row's distance in km; an account set to miles exports miles (column name not verified on a real export)."""
    km = _num(r.get("distance_km"))
    if km is not None:
        return km
    mi = _num(r.get("distance_miles") if r.get("distance_miles") not in (None, "") else r.get("distance_mi"))
    return None if mi is None else round(mi * MILE, 3)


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
        if r.get("title") is None or r.get("start_time") is None or r.get("exercise_title") is None:
            raise NotHevy("a row of the file is cut short (fewer columns than the header) — export the file again")
        key = (r["title"], r["start_time"])
        w = workouts.get(key)
        if w is None:
            w = workouts[key] = {"title": (r["title"] or "").strip(), "start": _when(r["start_time"]), "exercises": [],
                                 "note": (r.get("description") or "").strip()}
        index = _num(r.get("set_index"))
        last = w["exercises"][-1] if w["exercises"] else None
        if last is None or last["name"] != r["exercise_title"] or (index is not None and index <= last["index"]):
            last = {"name": r["exercise_title"], "note": (r.get("exercise_notes") or "").strip(), "sets": [], "index": -1}
            w["exercises"].append(last)
        last["index"] = index if index is not None else last["index"] + 1
        kg = _num(r.get("weight_lbs") if pounds else r.get("weight_kg"))
        last["sets"].append({"type": (r.get("set_type") or "normal").strip().lower(), "kg": None if kg is None else round(kg * LB, 2) if pounds else kg,
                             "reps": _num(r.get("reps")), "seconds": _num(r.get("duration_seconds")), "km": _km(r), "rpe": _num(r.get("rpe"))})
    out = sorted(workouts.values(), key=lambda w: w["start"])
    # The workout's stable key: the minute it started + a short hash of its title; a second workout with the same
    # key in the file gets -2, -3 ... It is given here, to every workout of the file, so it does not depend on which
    # exercises were matched. The Hardly app's own import ("Import workouts" in the profile) uses the same formula, so
    # the same file imported there and through an assistant lands on the same workouts instead of doubling them.
    seen: dict[str, int] = {}
    for w in out:
        base = f"{w['start']:%Y%m%d%H%M}-{hashlib.sha1(w['title'].encode()).hexdigest()[:8]}"
        seen[base] = seen.get(base, 0) + 1
        w["key"] = base if seen[base] == 1 else f"{base}-{seen[base]}"
    return out


HOLDS = {"ex-plank", "ex-side-plank", "ex-dead-hang", "ex-hollow-hold"}     # timed sets of these go in as seconds = reps
# Hardly's cardio exercises: their rows are blocks with a time and a distance. A match from match_exercises says so
# itself (cardio: true); this list is for a pair the user gave with --map.
CARDIO = {"ex-running", "ex-walking", "ex-treadmill", "ex-cycling", "ex-stationary-bike", "ex-rowing-machine", "ex-elliptical",
          "ex-stair-climber", "ex-jump-rope", "ex-swimming"}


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
    extra_cardio = CARDIO | {m["exerciseId"] for m in matches if m.get("cardio") and m.get("exerciseId")}
    ids = {name: (extra[name] if name in extra else (found.get(name) or {}).get("exerciseId")) for name in {e["name"] for w in workouts for e in w["exercises"]}}
    report = {"workouts": len(workouts), "importedWorkouts": 0, "sets": 0, "importedSets": 0, "skippedWorkouts": [],
              "unmatched": {}, "noWeight": {}, "skippedSets": {}, "byReserveWorkouts": 0, "distanceDropped": {}, "longHolds": {}}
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
                        far = s.get("km") is not None and not 0 < s["km"] <= 1000
                        if far and s["km"]:
                            bump(report["distanceDropped"], e["name"])       # the block goes in, its distance does not
                        sets.append({"durationSeconds": int(round(s["seconds"])), **({"distanceKm": round(s["km"], 3)} if s.get("km") and not far else {})})
                    else:
                        bump(report["skippedSets"], e["name"])
                if sets:
                    out.append({"exerciseId": ex_id, "sets": sets})
                    report["importedSets"] += len(sets)
                continue
            for s in e["sets"]:
                reps = s["reps"] if s["reps"] else (s["seconds"] if hold else None)
                kg = s["kg"]
                if hold and reps and reps > 200:
                    bump(report["longHolds"], e["name"])              # a hold over 200 s does not fit (seconds are logged as reps, 200 at most)
                    continue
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
        if w.get("note"):
            notes.insert(0, w["note"])                                # the workout's own note first, then the exercises'
        if by_reserve:
            report["byReserveWorkouts"] += 1
        items.append({"key": w["key"], "date": day, **({"name": w["title"][:80]} if w["title"] else {}),
                      **({"notes": "\n".join(notes)[:1000]} if notes else {}), **({"byReserve": True} if by_reserve else {}), "exercises": out})
        report["importedWorkouts"] += 1
    return items, report


def read_matches(data) -> list[dict]:
    """The answer of match_exercises as a list of {name, exerciseId, suggestions}. Anything else is refused by name —
    a file in another shape would otherwise read as "nothing matched"."""
    if isinstance(data, dict) and isinstance(data.get("matches"), list):
        data = data["matches"]
    if not isinstance(data, list) or not data or not all(isinstance(m, dict) and isinstance(m.get("name"), str) and "exerciseId" in m for m in data):
        raise ValueError('this is not the answer of match_exercises — expected {"matches": [{"name": ..., "exerciseId": ..., "suggestions": [...]}]}')
    return data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Hevy export -> batches for Hardly's import_workouts")
    ap.add_argument("csv")
    ap.add_argument("--out", default="hardly-import")
    ap.add_argument("--matches", nargs="+", help="the answer(s) of the Hardly tool match_exercises, saved as JSON")
    ap.add_argument("--map", help='JSON file {"Hevy name": "ex-id" | null} with pairs confirmed by the user')
    a = ap.parse_args(argv)
    try:
        workouts = parse(Path(a.csv).read_text(encoding="utf-8"))
    except NotHevy as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.map and not a.matches:
        print("error: --map goes with --matches (the answer of match_exercises); run the first step, ask Hardly, then run again with both", file=sys.stderr)
        return 2
    if not a.matches:
        listed = names(workouts)
        (out / "names.json").write_text(json.dumps([n["name"] for n in listed], ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(workouts)} workouts, {len(listed)} different exercises. Names written to {out}/names.json.")
        print("Next: call the Hardly tool match_exercises with those names (at most 300 a call — split a longer list), save each answer to a file and run again with --matches <file> [<file> ...].")
        return 0
    matches = []
    for f in a.matches:
        try:
            matches += read_matches(json.loads(Path(f).read_text(encoding="utf-8")))
        except (ValueError, OSError) as e:
            print(f"error: {f}: {e}", file=sys.stderr)
            return 2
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
            shown = [f"{x.get('name') or x.get('id')} ({x.get('id')})" if isinstance(x, dict) else str(x) for x in v["suggestions"]]
            print(f"  {name}: {v['sets']} sets" + (f" - suggestions: {', '.join(shown)}" if shown else ""))
    if report["skippedWorkouts"]:
        print(f"\nWorkouts with nothing to import (left out): {len(report['skippedWorkouts'])}")
        for w in report["skippedWorkouts"][:20]:
            print(f"  {w['date']} {w['name']}")
    if report["byReserveWorkouts"]:
        print(f"\nWorkouts with RPE in Hevy -> imported as trained by reserve (reserve = 10 - RPE): {report['byReserveWorkouts']}")
    for title, key in (("No weight in Hevy -> imported as bodyweight, 0 kg", "noWeight"), ("Sets left out (timed, no reps, out of range)", "skippedSets"),
                       ("Holds longer than 200 s (left out: seconds are logged as reps, 200 at most)", "longHolds"),
                       ("Cardio blocks imported without their distance (over 1000 km)", "distanceDropped")):
        if report[key]:
            print(f"\n{title}:")
            for name, v in sorted(report[key].items(), key=lambda kv: -kv[1]):
                print(f"  {name}: {v} sets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
