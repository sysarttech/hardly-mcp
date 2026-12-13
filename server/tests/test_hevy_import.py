"""The Hevy export reader that ships with the skill (skills/hardly/scripts/hevy_import.py): rows -> workouts in the
shape import_workouts takes, plus a report of everything that was left out and why."""
import importlib.util
import json
from pathlib import Path

import pytest

from hardly_mcp import shape

HERE = Path(__file__).resolve().parents[2] / "skills" / "hardly" / "scripts"
spec = importlib.util.spec_from_file_location("hevy_import", HERE / "hevy_import.py")
hevy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hevy)

HEAD = '"title","start_time","end_time","description","exercise_title","superset_id","exercise_notes","set_index","set_type","weight_kg","reps","distance_km","duration_seconds","rpe"\n'
NAMES = {"Squat (Barbell)": "ex-squat", "Pull Up": "ex-pull-up", "Plank": {"id": "ex-plank", "hold": True},
         "Bent Over Row (Dumbbell)": {"near": "ex-dumbbell-row"}, "Running": {"cardio": True}}


def row(title, start, exercise, i, kind="normal", kg="", reps="", km="", secs="", note=""):
    return f'"{title}","{start}","{start}","","{exercise}",,"{note}",{i},"{kind}",{kg},{reps},{km},{secs},\n'


MON, WED = "Oct 12, 2026, 10:26 AM", "Oct 14, 2026, 6:05 PM"
CSV = HEAD + "".join([
    row("streda", WED, "Squat (Barbell)", 0, kg=100, reps=5),
    row("pondelok ☀️", MON, "Squat (Barbell)", 0, "warmup", 20, 8, note="belt"),
    row("pondelok ☀️", MON, "Squat (Barbell)", 1, kg=62.5, reps=5, note="belt"),
    row("pondelok ☀️", MON, "Pull Up", 0, reps=7),
    row("pondelok ☀️", MON, "Plank", 0, secs=45),
    row("pondelok ☀️", MON, "Running", 0, km=2, secs=600),
    row("pondelok ☀️", MON, "Bent Over Row (Dumbbell)", 0, kg=20, reps=10),
    row("pondelok ☀️", MON, "Zercher Carry", 0, kg=50, reps=3),
    row("pondelok ☀️", MON, "Squat (Barbell)", 0, "failure", 60, 12),
])


def test_rows_become_workouts_oldest_first_in_the_shape_the_tool_takes():
    items, report = hevy.convert(hevy.parse(CSV), NAMES)
    assert [w["date"] for w in items] == ["2026-10-12", "2026-10-14"]
    mon = items[0]
    assert mon["name"] == "pondelok ☀️" and mon["key"].startswith("hevy-202610121026-") and mon["notes"] == "Squat (Barbell): belt"
    assert [e["exerciseId"] for e in mon["exercises"]] == ["ex-squat", "ex-pull-up", "ex-plank", "ex-squat"]   # the second squat block stays its own
    assert mon["exercises"][0]["sets"] == [{"weightKg": 20.0, "reps": 8, "warmup": True}, {"weightKg": 62.5, "reps": 5}]
    assert mon["exercises"][1]["sets"] == [{"weightKg": 0.0, "reps": 7}]            # no weight in Hevy = bodyweight
    assert mon["exercises"][2]["sets"] == [{"weightKg": 0.0, "reps": 45}]           # a hold: seconds as reps
    assert mon["exercises"][3]["sets"] == [{"weightKg": 60.0, "reps": 12}]          # a set to failure is still a done set
    shape.import_batch("hevy", items)                                                # and the server-side shaping accepts it


def test_the_report_names_everything_left_out():
    _, r = hevy.convert(hevy.parse(CSV), NAMES)
    assert r["workouts"] == 2 and r["importedWorkouts"] == 2 and r["sets"] == 9 and r["importedSets"] == 6
    assert r["unmatched"] == {"Zercher Carry": 1} and r["cardio"] == {"Running": 1}
    assert r["near"] == {"Bent Over Row (Dumbbell)": {"id": "ex-dumbbell-row", "sets": 1}}
    assert r["noWeight"] == {"Pull Up": 1}


def test_a_near_match_goes_in_only_when_accepted_and_an_extra_map_wins():
    items, r = hevy.convert(hevy.parse(CSV), NAMES, accept_near=True)
    assert "ex-dumbbell-row" in [e["exerciseId"] for e in items[0]["exercises"]] and r["near"] == {}
    items, r = hevy.convert(hevy.parse(CSV), NAMES, extra={"Zercher Carry": "ex-farmers-walk", "Squat (Barbell)": None})
    ids = [e["exerciseId"] for w in items for e in w["exercises"]]
    assert "ex-farmers-walk" in ids and "ex-squat" not in ids and r["unmatched"] == {"Squat (Barbell)": 4}
    assert r["importedWorkouts"] == 1 and r["skippedWorkouts"] == [{"date": "2026-10-14", "name": "streda"}]   # nothing left in it


def test_pounds_are_converted_and_keys_do_not_change_between_runs():
    text = HEAD.replace("weight_kg", "weight_lbs") + row("A", MON, "Squat (Barbell)", 0, kg=225, reps=5)
    a, _ = hevy.convert(hevy.parse(text), NAMES)
    b, _ = hevy.convert(hevy.parse(text), NAMES)
    assert a[0]["exercises"][0]["sets"][0]["weightKg"] == 102.06 and a[0]["key"] == b[0]["key"]


@pytest.mark.parametrize("start", ["12 Oct 2026, 10:26", "2026-10-12 10:26:00", "2026-10-12T10:26:00"])
def test_other_date_spellings_are_read(start):
    items, _ = hevy.convert(hevy.parse(HEAD + row("A", start, "Squat (Barbell)", 0, kg=50, reps=5)), NAMES)
    assert items[0]["date"] == "2026-10-12"


def test_a_file_that_is_not_a_hevy_export_or_has_an_unreadable_date_says_so():
    with pytest.raises(hevy.NotHevy, match="exercise_title"):
        hevy.parse("a,b\n1,2\n")
    with pytest.raises(hevy.NotHevy, match="12\\. októbra"):
        hevy.parse(HEAD + row("A", "12. októbra 2026", "Squat (Barbell)", 0, kg=50, reps=5))


def test_the_shipped_name_table_is_well_formed():
    table = json.loads((HERE / "hevy_names.json").read_text())
    assert len(table) >= 100
    for name, to in table.items():
        if isinstance(to, str):
            assert shape.ID.fullmatch(to) and to.startswith("ex-"), name
        else:
            assert to is None or set(to) <= {"id", "hold", "near", "cardio"} and len({"id", "near", "cardio"} & set(to)) == 1, name
