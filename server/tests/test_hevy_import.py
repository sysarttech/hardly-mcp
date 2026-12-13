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
MATCHES = [{"name": "Squat (Barbell)", "exerciseId": "ex-squat", "how": "exact", "suggestions": []},
           {"name": "Pull Up", "exerciseId": "ex-pull-up", "how": "exact", "suggestions": []},
           {"name": "Plank", "exerciseId": "ex-plank", "how": "exact", "suggestions": []},
           {"name": "Bent Over Row (Dumbbell)", "exerciseId": None, "how": None, "suggestions": ["ex-dumbbell-row"]},
           {"name": "Running", "exerciseId": "ex-running", "how": "exact", "suggestions": [], "cardio": True}]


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


def test_the_names_in_the_file_are_listed_for_matching_most_sets_first():
    assert hevy.names(hevy.parse(CSV))[0] == {"name": "Squat (Barbell)", "sets": 4}
    assert {n["name"] for n in hevy.names(hevy.parse(CSV))} == {"Squat (Barbell)", "Pull Up", "Plank", "Running", "Bent Over Row (Dumbbell)", "Zercher Carry"}


def test_rows_become_workouts_oldest_first_in_the_shape_the_tool_takes():
    items, report = hevy.convert(hevy.parse(CSV), MATCHES)
    assert [w["date"] for w in items] == ["2026-10-12", "2026-10-14"]
    mon = items[0]
    assert mon["name"] == "pondelok ☀️" and mon["key"] == "202610121026-" + __import__("hashlib").sha1("pondelok ☀️".encode()).hexdigest()[:8] and mon["notes"] == "Squat (Barbell): belt"
    assert [e["exerciseId"] for e in mon["exercises"]] == ["ex-squat", "ex-pull-up", "ex-plank", "ex-running", "ex-squat"]   # the second squat block stays its own
    assert mon["exercises"][0]["sets"] == [{"weightKg": 20.0, "reps": 8, "warmup": True}, {"weightKg": 62.5, "reps": 5}]
    assert mon["exercises"][1]["sets"] == [{"weightKg": 0.0, "reps": 7}]            # no weight in Hevy = bodyweight
    assert mon["exercises"][2]["sets"] == [{"weightKg": 0.0, "reps": 45}]           # a hold: seconds as reps
    assert mon["exercises"][3]["sets"] == [{"durationSeconds": 600, "distanceKm": 2.0}]   # cardio: a block with time and distance
    assert mon["exercises"][4]["sets"] == [{"weightKg": 60.0, "reps": 12}]          # a set to failure is still a done set
    shape.import_batch("hevy", items)                                                # and the server-side shaping accepts it


def test_the_report_names_everything_left_out_with_hardlys_suggestions():
    _, r = hevy.convert(hevy.parse(CSV), MATCHES)
    assert r["workouts"] == 2 and r["importedWorkouts"] == 2 and r["sets"] == 9 and r["importedSets"] == 7
    assert r["unmatched"] == {"Zercher Carry": {"sets": 1, "suggestions": []},
                              "Bent Over Row (Dumbbell)": {"sets": 1, "suggestions": ["ex-dumbbell-row"]}}
    assert r["noWeight"] == {"Pull Up": 1}


def test_pairs_the_user_confirmed_win_over_the_answer():
    items, r = hevy.convert(hevy.parse(CSV), MATCHES, {"Bent Over Row (Dumbbell)": "ex-dumbbell-row", "Zercher Carry": "ex-farmers-walk", "Squat (Barbell)": None})
    ids = [e["exerciseId"] for w in items for e in w["exercises"]]
    assert "ex-farmers-walk" in ids and "ex-dumbbell-row" in ids and "ex-squat" not in ids and r["unmatched"]["Squat (Barbell)"]["sets"] == 4
    assert r["importedWorkouts"] == 1 and r["skippedWorkouts"] == [{"date": "2026-10-14", "name": "streda"}]   # nothing left in it


def test_pounds_are_converted_and_keys_do_not_change_between_runs():
    text = HEAD.replace("weight_kg", "weight_lbs") + row("A", MON, "Squat (Barbell)", 0, kg=225, reps=5)
    a, _ = hevy.convert(hevy.parse(text), MATCHES)
    b, _ = hevy.convert(hevy.parse(text), MATCHES)
    assert a[0]["exercises"][0]["sets"][0]["weightKg"] == 102.06 and a[0]["key"] == b[0]["key"]


@pytest.mark.parametrize("start", ["12 Oct 2026, 10:26", "2026-10-12 10:26:00", "2026-10-12T10:26:00"])
def test_other_date_spellings_are_read(start):
    items, _ = hevy.convert(hevy.parse(HEAD + row("A", start, "Squat (Barbell)", 0, kg=50, reps=5)), MATCHES)
    assert items[0]["date"] == "2026-10-12"


def test_a_file_that_is_not_a_hevy_export_or_has_an_unreadable_date_says_so():
    with pytest.raises(hevy.NotHevy, match="exercise_title"):
        hevy.parse("a,b\n1,2\n")
    with pytest.raises(hevy.NotHevy, match="12\\. októbra"):
        hevy.parse(HEAD + row("A", "12. októbra 2026", "Squat (Barbell)", 0, kg=50, reps=5))


def test_the_script_ships_no_name_table_of_its_own():
    assert not (HERE / "hevy_names.json").exists()                                   # names are matched by Hardly, not here


def test_rpe_in_the_export_makes_an_rir_workout_with_a_reserve_per_set():
    def rpe_row(i, kg, reps, rpe, kind="normal"):
        return f'"RPE day","{MON}","{MON}","","Squat (Barbell)",,"",{i},"{kind}",{kg},{reps},,,{rpe}\n'
    text = HEAD + rpe_row(0, 40, 8, 5, "warmup") + rpe_row(1, 100, 5, 8) + rpe_row(2, 100, 5, 9.5) + rpe_row(3, 100, 4, 10) + rpe_row(4, 80, 8, 4) + rpe_row(5, 80, 8, "")
    items, _ = hevy.convert(hevy.parse(text), MATCHES)
    assert items[0]["byReserve"] is True
    assert [s.get("reserve") for s in items[0]["exercises"][0]["sets"]] == [None, 2, 1, 0, 4, None]
    body = shape.import_batch("hevy", items)
    assert body["workouts"][0]["mode"] == "rir" and [s.get("rir") for s in body["workouts"][0]["exercises"][0]["sets"]] == [None, 2, 1, 0, 4, None]
    plain, _ = hevy.convert(hevy.parse(CSV), MATCHES)
    assert "byReserve" not in plain[0] and "mode" not in shape.import_batch("hevy", plain)["workouts"][0]


def test_the_key_is_the_one_the_apps_own_import_gives_and_clashes_get_a_counter():
    text = HEAD + row("Legs", MON, "Squat (Barbell)", 0, kg=100, reps=5) + row("Legs ", MON, "Squat (Barbell)", 0, kg=90, reps=5)
    keys = [w["key"] for w in hevy.parse(text)]
    assert keys[1] == keys[0] + "-2" and not keys[0].startswith("hevy-")
    items, _ = hevy.convert(hevy.parse(text), MATCHES)
    shape.import_batch("hevy", items)                                                # two workouts, two keys: the batch is accepted


def test_a_pair_from_the_user_onto_a_cardio_exercise_keeps_the_time_and_distance():
    text = HEAD + row("Jog", MON, "Morning Jog", 0, km=5.2, secs=1800)
    items, r = hevy.convert(hevy.parse(text), [{"name": "Morning Jog", "exerciseId": None, "suggestions": []}], {"Morning Jog": "ex-running"})
    assert items[0]["exercises"][0] == {"exerciseId": "ex-running", "sets": [{"durationSeconds": 1800, "distanceKm": 5.2}]} and r["skippedSets"] == {}


def test_the_workout_note_miles_and_what_became_rir_are_not_lost():
    head = HEAD.replace('"distance_km"', '"distance_miles"')
    text = head + '"Run","' + MON + '","' + MON + '","felt great","Running",,"",0,"normal",,,3.1,1800,\n'
    items, r = hevy.convert(hevy.parse(text), MATCHES)
    assert items[0]["notes"] == "felt great" and items[0]["exercises"][0]["sets"][0]["distanceKm"] == 4.989 and r["byReserveWorkouts"] == 0
    long_hold = HEAD + row("Core", MON, "Plank", 0, secs=300)
    _, r = hevy.convert(hevy.parse(long_hold), MATCHES)
    assert r["longHolds"] == {"Plank": 1} and r["skippedWorkouts"] == [{"date": "2026-10-12", "name": "Core"}]


@pytest.mark.parametrize("data", [{"content": []}, {"result": {"matches": []}}, ["Squat (Barbell)"], [], [{"exerciseId": "ex-squat"}]])
def test_a_matches_file_in_another_shape_is_refused(data):
    with pytest.raises(ValueError, match="match_exercises"):
        hevy.read_matches(data)


def test_the_answer_of_match_exercises_is_read_with_or_without_its_envelope():
    assert hevy.read_matches({"matches": MATCHES}) == MATCHES and hevy.read_matches(MATCHES) == MATCHES


def test_a_row_cut_short_is_not_a_traceback():
    with pytest.raises(hevy.NotHevy, match="cut short"):
        hevy.parse(HEAD + '"A","' + MON + '"\n')
