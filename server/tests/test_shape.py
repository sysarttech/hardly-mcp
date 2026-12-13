from datetime import date

import re

import pytest

from hardly_mcp.shape import ID, BadInput, flag_plan, exercise_progress, logged_workout, plan_document, plan_summary, todays_session, workout_summary

TODAY = date(2026, 12, 6)


def w(day, sets, ex="ex-squat", **over):
    return {"id": f"w-{day}", "date": day, "exercises": [{"exerciseId": ex, "sets": sets}], **over}


def s(kg, reps, **over):
    return {"weight": kg, "reps": reps, "completed": True, "type": "working", **over}


def test_summary_counts_only_real_work():
    out = workout_summary(w("2026-12-01", [s(50, 5, warmup=True), s(100, 5), s(100, 5), s(110, 3, type="failed"), s(100, 5, completed=False)], via="mcp", logged=True))
    # two working sets counted; the warm-up, the failed one and the one not done are named as such, not hidden
    assert out["exercises"] == [{"exerciseId": "ex-squat", "workingSets": 2, "otherSets": 3, "topSet": {"weightKg": 100, "reps": 5}}] and out["volumeKg"] == 1000.0
    only = workout_summary(w("2026-12-01", [s(100, 5)]))["exercises"][0]
    assert only == {"exerciseId": "ex-squat", "workingSets": 1, "topSet": {"weightKg": 100, "reps": 5}}          # nothing else: no otherSets
    assert out["writtenByAi"] is True and out["loggedAfterwards"] is True and out["fromPlan"] is False


def test_progress_has_records_by_reps_and_a_series():
    out = exercise_progress([w("2026-11-01", [s(100, 5), s(90, 8)]), w("2026-11-08", [s(110, 3), s(60, 10, warmup=True)]), w("2026-11-09", [s(60, 10)], ex="ex-bench-press")], "ex-squat")
    assert out["recordsByReps"]["1"] == {"weightKg": 110.0, "reps": 3, "date": "2026-11-08"}
    assert out["recordsByReps"]["5"]["weightKg"] == 100.0 and out["recordsByReps"]["8"]["weightKg"] == 90.0 and "10" not in out["recordsByReps"]
    assert [p["date"] for p in out["estimatedMax"]] == ["2026-11-01", "2026-11-08"] and out["trainingDays"] == 2


def test_a_plan_list_is_short_and_hides_other_peoples_progress():
    mine = plan_summary({"id": "p1", "name": "Mine", "isMine": True, "isActive": True, "weeks": [{"days": [{"isRestDay": False}, {"isRestDay": True}]}], "origin": "user"})
    assert mine["running"] is True and mine["trainingDays"] == 1 and "weeks" not in mine
    assert "running" not in plan_summary({"id": "p2", "name": "Theirs", "isMine": False, "isActive": False, "weeks": [], "origin": "community", "authorName": "X"})


def test_today_reads_the_calendar_of_the_running_plan():
    plan = {"id": "p", "name": "P", "isMine": True, "isActive": True, "weeks": [{"days": [{"name": "A", "exercises": [{"exerciseId": "ex-squat"}]}, {"isRestDay": True}, {"name": "B", "exercises": []}]}],
            "schedule": {"sessions": [{"date": "2026-12-04", "dayRef": 0}, {"date": "2026-12-06", "dayRef": 1}, {"date": "2026-12-08", "dayRef": 0}]}}
    out = todays_session([plan], "2026-12-06")
    assert out["session"]["name"] == "B" and out["missedBefore"] == ["2026-12-04"] and out["nextDate"] == "2026-12-08"
    assert todays_session([plan], "2026-12-07")["session"] is None
    assert todays_session([], "2026-12-06")["plan"] is None


def test_a_logged_workout_is_what_the_api_expects():
    doc = logged_workout("2026-12-05", [{"exerciseId": "ex-squat", "sets": [{"weightKg": 50, "reps": 5, "warmup": True}, {"weightKg": 100, "reps": 5, "reserve": 2}]}], "Legs", by_reserve=True)
    assert doc["logged"] is True and doc["mode"] == "rir" and doc["date"] == "2026-12-05" and doc["name"] == "Legs"
    warm, work = doc["exercises"][0]["sets"]
    assert warm["warmup"] is True and "rir" not in warm and work == {"setNumber": 2, "type": "working", "weight": 100.0, "reps": 5, "targetWeight": 100.0, "targetReps": 5, "completed": True, "rir": 2}


@pytest.mark.parametrize("day,exercises", [("nonsense", [{"exerciseId": "x", "sets": [{"weightKg": 1, "reps": 1}]}]), ("2026-12-06", []), ("2026-12-06", [{"exerciseId": "x", "sets": []}]),
                                           ("2026-12-06", [{"exerciseId": "x", "sets": [{"weightKg": 1, "reps": 0}]}]), ("2026-12-06", [{"sets": [{"weightKg": 1, "reps": 5}]}])])
def test_a_workout_that_cannot_be_logged_is_refused_before_it_reaches_the_api(day, exercises):
    with pytest.raises(BadInput):
        logged_workout(day, exercises, None)


def test_a_plan_document_in_both_modes():
    day = lambda **e: {"name": "A", "exercises": [{"exerciseId": "ex-squat", "sets": 3, **e}]}     # noqa: E731
    weight = plan_document("W", [[day(reps="5", percentOf1rm=80), {"rest": True}]], "weight", "strength", "beginner", None)
    ex = weight["weeks"][0]["days"][0]["exercises"][0]
    assert ex["weightMode"] == "percent" and ex["targetPercent"] == 80.0 and weight["weeks"][0]["days"][1]["isRestDay"] is True
    assert weight["isActive"] is False and weight["tags"] == ["strength", "beginner"] and weight["intendedMode"] == "weight"
    rir = plan_document("R", [[day(reps="8-12", reserve=2)]], "rir", "hypertrophy", "advanced", "d")
    assert rir["weeks"][0]["days"][0]["exercises"][0] == {"exerciseId": "ex-squat", "order": 0, "targetSets": 3, "targetReps": "8-12", "restSeconds": 120, "weightMode": "rir", "targetRir": 2}
    for bad in (lambda: plan_document("W", [[day(reps="5")]], "weight", "strength", "beginner", None),                           # bez váhy
                lambda: plan_document("W", [[day(reps="5", weightKg=50)]], "weight", "fun", "beginner", None),
                lambda: plan_document("", [[day(reps="5", weightKg=50)]], "weight", "strength", "beginner", None),
                lambda: plan_document("W", [[{"name": "empty", "exercises": []}]], "weight", "strength", "beginner", None)):
        with pytest.raises(BadInput):
            bad()


@pytest.mark.parametrize("bad", ["../auth/me", "..", ".", "x/unshare?", "a b", "x#y", "x%2F..", "", "a" * 81, "x\r\ny", "/abs", "http://evil"])
def test_an_id_is_one_safe_path_segment(bad):
    assert not ID.fullmatch(bad)


def test_ordinary_ids_pass():
    for ok in ("ex-squat", "plan-1795856128604", "w-9af966701a6f", "tpl-sheiko-29", "u-caa40477a35e", "s-abc", "a.b:c_d"):
        assert ID.fullmatch(ok)


def test_other_peoples_text_is_flagged_by_where_it_came_from_not_by_who_owns_it():
    assert "textFromOtherPeople" in flag_plan({"isMine": False, "name": "theirs"})
    assert "textFromOtherPeople" in flag_plan({"isMine": True, "copiedFrom": "tpl-x"})            # kópia cudzieho plánu
    assert "textFromOtherPeople" in flag_plan({"isMine": True, "trainerId": "u-t"})               # plán od trénera
    assert "textFromOtherPeople" not in flag_plan({"isMine": True, "name": "my own"})


def test_changing_a_plan_keeps_notes_tempo_and_warmups_when_they_are_sent_back():
    doc = plan_document("P", [[{"name": "A", "exercises": [{"exerciseId": "ex-squat", "sets": 3, "reps": "5", "weightKg": 100, "notes": "pause at the bottom", "tempoSeconds": 30, "warmups": [{"percent": 50, "reps": 5}]}]}]], "weight", "strength", "beginner", None)
    ex = doc["weeks"][0]["days"][0]["exercises"][0]
    assert ex["notes"] == "pause at the bottom" and ex["tempoSeconds"] == 30 and ex["warmups"] == [{"percent": 50, "reps": 5}]


# --- notes from an agent that used the server (2026-12-06) -----------------------------------------------------------

from hardly_mcp.shape import compact, full_plan, full_workout


def test_a_range_in_a_weight_plan_is_accepted_as_the_app_stores_it():
    """Catalogue and user plans carry '6-8' in weight mode too (the app then runs the lower number). Refusing it would
    make such a plan impossible to change."""
    doc = plan_document("P", [[{"name": "A", "exercises": [{"exerciseId": "ex-bench-press", "sets": 3, "reps": "6-8", "percentOf1rm": 75}]}]], "weight", "strength", "beginner", None)
    assert doc["weeks"][0]["days"][0]["exercises"][0]["targetReps"] == "6-8"
    for bad in ("six", "8-", "0", "12-8", "8-8-8", "500"):
        with pytest.raises(BadInput):
            plan_document("P", [[{"name": "A", "exercises": [{"exerciseId": "ex-bench-press", "sets": 3, "reps": bad, "percentOf1rm": 75}]}]], "weight", "strength", "beginner", None)


def test_a_workout_reads_the_same_in_the_list_and_in_full():
    raw = {"id": "w-1", "date": "2026-12-01", "mode": None, "name": None, "planId": None, "startedAt": "2026-12-01T17:00:00+00:00",
           "exercises": [{"exerciseId": "ex-squat", "notes": None, "sets": [{"setNumber": 1, "reps": 5, "weight": 100, "completed": True, "endedAt": 1796144400123.0, "rir": None, "targetRepsMax": None}]}]}
    full = full_workout(raw, plan_is_foreign=False)
    assert full["mode"] == "weight" == workout_summary(raw)["mode"]
    s = full["exercises"][0]["sets"][0]
    assert isinstance(s["endedAt"], str) and "rir" not in s and "targetRepsMax" not in s and "notes" not in full["exercises"][0] and "name" not in full
    assert "textFromOtherPeople" not in full                                                          # own workout, own text
    assert "textFromOtherPeople" in full_workout({**raw, "planId": "p-1"}, plan_is_foreign=True)
    assert "textFromOtherPeople" not in full_workout({**raw, "planId": "p-1"}, plan_is_foreign=False)  # from the user's own plan
    assert "textFromOtherPeople" in full_workout({**raw, "trainerNote": {"text": "x"}}, plan_is_foreign=False)


def test_compact_drops_only_what_says_nothing():
    assert compact({"a": None, "b": 0, "c": False, "d": "", "e": [], "f": [{"x": None, "y": 1}], "g": {"h": None}}) == {"b": 0, "c": False, "e": [], "f": [{"y": 1}], "g": {}}


def test_a_plan_in_full_is_small_and_can_be_read_a_round_at_a_time():
    week = lambda n: {"weekNumber": n, "days": [{"dayIndex": 0, "name": f"A{n}", "isRestDay": None, "exercises": [{"exerciseId": "ex-squat", "targetSets": 3, "targetReps": "5", "notes": None, "tempoSeconds": None, "rpe": None}]}]}  # noqa: E731
    plan = {"id": "p-1", "name": "Mine", "isMine": True, "origin": "community", "sharedAt": "2026-12-01T10:00:00Z", "description": None, "weeks": [week(1), week(2), week(3)],
            "schedule": {"startDate": "2026-12-01", "sessions": [{"date": "2026-12-01", "dayRef": 0}] * 30}, "isActive": True, "exerciseRMs": {"ex-squat": 140}}
    full = full_plan(plan)
    assert "schedule" not in full and full["calendar"] == "left out — ask with calendar=true, or use the today tool"
    assert full["shared"] is True and full["rounds"] == 3 and len(full["weeks"]) == 3 and "description" not in full
    assert "notes" not in full["weeks"][0]["days"][0]["exercises"][0] and "isRestDay" not in full["weeks"][0]["days"][0]
    assert "textFromOtherPeople" not in full                                                          # own plan, even when published
    one = full_plan(plan, round_number=2)
    assert [w["weekNumber"] for w in one["weeks"]] == [2] and one["rounds"] == 3
    assert "schedule" in full_plan(plan, calendar=True)
    with pytest.raises(BadInput):
        full_plan(plan, round_number=4)
    assert "textFromOtherPeople" in full_plan({**plan, "isMine": False}) and "shared" not in full_plan({**plan, "isMine": False})


def test_the_plan_list_says_which_of_my_plans_are_published():
    assert plan_summary({"id": "p", "name": "n", "isMine": True, "origin": "community", "sharedAt": "2026-12-01T10:00:00Z", "weeks": []})["shared"] is True
    assert plan_summary({"id": "p", "name": "n", "isMine": True, "origin": "user", "weeks": []})["shared"] is False
    assert "shared" not in plan_summary({"id": "p", "name": "n", "isMine": False, "origin": "community", "weeks": []})


def test_today_flags_other_peoples_text_only_when_the_plan_has_some():
    own = {"id": "p", "name": "Mine", "isMine": True, "isActive": True, "weeks": [], "schedule": {"sessions": []}}
    assert "textFromOtherPeople" not in todays_session([own], "2026-12-06")
    assert "textFromOtherPeople" in todays_session([{**own, "sourceTemplateId": "tpl-x"}], "2026-12-06")
    assert "textFromOtherPeople" in todays_session([{**own, "trainerId": "u-t"}], "2026-12-06")


def test_today_leaves_out_empty_fields_like_the_other_tools():
    plan = {"id": "p", "name": "Mine", "isMine": True, "isActive": True, "schedule": {"sessions": [{"date": "2026-12-06", "dayRef": 0, "outcome": None}]},
            "weeks": [{"days": [{"name": "A", "exercises": [{"exerciseId": "ex-squat", "targetSets": 3, "targetReps": "5", "warmups": None, "targetWeight": None, "tempoSeconds": None, "notes": None}]}]}]}
    out = todays_session([plan], "2026-12-06")
    assert out["session"]["exercises"] == [{"exerciseId": "ex-squat", "targetSets": 3, "targetReps": "5"}]
    assert "null" not in __import__("json").dumps(out) and out["session"]["outcome"] == "open"


def test_every_time_is_written_the_way_the_app_writes_it():
    raw = {"id": "w", "date": "2026-12-01", "startedAt": "2026-12-01T17:00:00.000Z",
           "exercises": [{"exerciseId": "ex-squat", "sets": [{"setNumber": 1, "reps": 5, "weight": 100, "completed": True, "endedAt": 1796144400123.0}]}]}
    ended = full_workout(raw, plan_is_foreign=False)["exercises"][0]["sets"][0]["endedAt"]
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", ended), ended          # milliseconds and Z, like startedAt
    assert ended.endswith(".123Z")


def test_server_stamps_are_written_like_the_apps_times():
    got = compact({"sharedAt": "2026-12-01T10:00:00.123456+00:00", "createdAt": "2026-12-01T12:00:00+02:00", "startedAt": "2026-12-01T17:00:00.000Z",
                   "date": "2026-12-01", "name": "2026-12-01T10:00:00 is not a stamp", "nested": [{"updatedAt": "2026-12-06T08:09:10+00:00"}]})
    assert got == {"sharedAt": "2026-12-01T10:00:00.123Z", "createdAt": "2026-12-01T10:00:00.000Z", "startedAt": "2026-12-01T17:00:00.000Z",
                   "date": "2026-12-01", "name": "2026-12-01T10:00:00 is not a stamp", "nested": [{"updatedAt": "2026-12-06T08:09:10.000Z"}]}


from hardly_mcp import shape  # noqa: E402

# --- import of a history from another app ----------------------------------------------------------------------------

def _item(key="h-1", day="2024-03-05", **over):
    return {"key": key, "date": day, "name": "Legs", "exercises": [{"exerciseId": "ex-squat", "sets": [{"weightKg": 100, "reps": 5}, {"weightKg": 60, "reps": 8, "warmup": True}]}], **over}


def test_an_import_batch_is_shaped_like_logged_workouts_with_their_keys():
    body = shape.import_batch("hevy", [_item(), _item("h-2", "2021-01-02", notes="felt fine")])
    assert body["source"] == "hevy" and [w["key"] for w in body["workouts"]] == ["h-1", "h-2"]
    first = body["workouts"][0]
    assert first["date"] == "2024-03-05" and first["name"] == "Legs" and "id" not in first and "logged" not in first
    assert [s["type"] for s in first["exercises"][0]["sets"]] == ["working", "warmup"] and first["exercises"][0]["sets"][0]["weight"] == 100.0
    assert body["workouts"][1]["notes"] == "felt fine"


@pytest.mark.parametrize("source, items, says", [
    ("hevy", [], "at least one"),
    ("hevy", [_item() for _ in range(51)], "50"),
    ("hevy", [_item(), _item()], "twice"),
    ("hevy", [_item(key="")], "key"),
    ("hevy", [_item(day="5.3.2024")], "YYYY-MM-DD"),
    ("Hevy App!", [_item()], "source"),
    ("hevy", [{**_item(), "exercises": [{"exerciseId": "ex-squat", "sets": [{"reps": 5}]}]}], "weightKg"),
])
def test_a_bad_import_batch_is_refused_with_the_reason(source, items, says):
    with pytest.raises(shape.BadInput) as e:
        shape.import_batch(source, items)
    assert says in str(e.value)


def test_a_cardio_block_is_logged_with_time_and_distance_and_nothing_else():
    doc = logged_workout("2026-12-13", [{"exerciseId": "ex-running", "sets": [{"durationSeconds": 752, "distanceKm": 2.4}, {"durationSeconds": 300}]}], "Run")
    a, b = doc["exercises"][0]["sets"]
    assert a == {"setNumber": 1, "type": "working", "cardio": True, "weight": 0.0, "reps": 0, "duration": 752.0, "distance": 2.4, "completed": True}
    assert "distance" not in b and b["duration"] == 300.0
    for bad in ({"durationSeconds": 0}, {"durationSeconds": 600, "distanceKm": 0}, {"durationSeconds": 600, "reps": 5}, {"durationSeconds": 600, "weightKg": 0}):
        with pytest.raises(BadInput):
            logged_workout("2026-12-13", [{"exerciseId": "ex-running", "sets": [bad]}], None)


def test_a_plan_takes_a_cardio_block_with_a_goal_time_and_heart_rate():
    days = [{"name": "A", "exercises": [{"exerciseId": "ex-squat", "sets": 3, "reps": "5", "percentOf1rm": 80},
                                         {"exerciseId": "ex-running", "cardio": True, "targetSeconds": 1800, "targetHr": 140, "restSeconds": 60, "notes": "easy"}]}]
    for mode in ("weight", "rir"):
        strength = dict(days[0]["exercises"][0]) if mode == "weight" else {"exerciseId": "ex-squat", "sets": 3, "reps": "5", "reserve": 2}
        doc = plan_document("P", [[{"name": "A", "exercises": [strength, days[0]["exercises"][1]]}]], mode, "strength", "beginner", None)
        run = doc["weeks"][0]["days"][0]["exercises"][1]
        assert run == {"exerciseId": "ex-running", "order": 1, "targetSets": 1, "weightMode": "absolute", "targetWeight": 0, "restSeconds": 60,
                       "cardio": True, "targetSeconds": 1800, "targetHr": 140, "notes": "easy"}
    bare = plan_document("P", [[{"name": "A", "exercises": [{"exerciseId": "ex-walking", "cardio": True}]}]], "weight", "conditioning", "beginner", None)
    assert bare["weeks"][0]["days"][0]["exercises"][0] == {"exerciseId": "ex-walking", "order": 0, "targetSets": 1, "weightMode": "absolute", "targetWeight": 0, "restSeconds": 120, "cardio": True}


@pytest.mark.parametrize("bad", [
    {"cardio": True, "sets": 3}, {"cardio": True, "reps": "5"}, {"cardio": True, "weightKg": 0}, {"cardio": True, "percentOf1rm": 60}, {"cardio": True, "reserve": 2},
    {"cardio": True, "targetSeconds": 30}, {"cardio": True, "targetSeconds": 30000}, {"cardio": True, "targetHr": 20}, {"cardio": True, "targetHr": 300},
    {"cardio": "yes"}, {"sets": 3, "reps": "5", "weightKg": 20, "targetSeconds": 600}, {"sets": 3, "reps": "5", "weightKg": 20, "targetHr": 140},
])
def test_a_cardio_block_in_a_plan_takes_only_its_own_fields(bad):
    with pytest.raises(BadInput):
        plan_document("P", [[{"name": "A", "exercises": [{"exerciseId": "ex-running", **bad}]}]], "weight", "strength", "beginner", None)


def test_a_set_with_a_field_that_would_be_dropped_is_refused():
    ok = {"exerciseId": "ex-squat", "sets": [{"weightKg": 100, "reps": 5, "reserve": 2}]}
    assert logged_workout("2026-12-13", [ok], None, True)["exercises"][0]["sets"][0]["rir"] == 2
    for sets in ([{"weightKg": 100, "reps": 5, "reserve": 2}],            # a reserve, but the workout is not by reserve
                 [{"weightKg": 100, "reps": 5, "rpe": 8}],                # a field the tool does not know
                 [{"distanceKm": 3}]):                                    # a distance without a time
        with pytest.raises(BadInput):
            logged_workout("2026-12-13", [{"exerciseId": "ex-squat", "sets": sets}], None, False)
    with pytest.raises(BadInput):
        logged_workout("2026-12-13", [{"exerciseId": "ex-squat", "sets": [{"weightKg": 100, "reps": 5, "reserve": 7}]}], None, True)


def test_a_summary_shows_a_cardio_block_as_time_and_distance_not_as_a_set():
    w = {"id": "w", "date": "2026-12-13", "exercises": [
        {"exerciseId": "ex-running", "sets": [{"cardio": True, "weight": 0, "reps": 0, "duration": 752, "distance": 2.4, "completed": True}]},
        {"exerciseId": "ex-squat", "sets": [{"type": "working", "weight": 100, "reps": 5, "completed": True}]}]}
    s = workout_summary(w)
    assert s["exercises"][0] == {"exerciseId": "ex-running", "cardio": {"blocks": 1, "seconds": 752, "distanceKm": 2.4}}
    assert s["exercises"][1]["workingSets"] == 1 and s["volumeKg"] == 500.0


def test_percent_of_another_exercise_survives_a_plan_round_trip_and_the_copied_mark_flags_a_plan():
    day = {"name": "A", "exercises": [{"exerciseId": "ex-pause-squat", "sets": 3, "reps": "3", "percentOf1rm": 70, "percentOf": "ex-squat"}]}
    x = plan_document("P", [[day]], "weight", "strength", "advanced", None)["weeks"][0]["days"][0]["exercises"][0]
    assert x["percentOf"] == "ex-squat" and x["targetPercent"] == 70.0
    for bad in ({"percentOf": "ex-squat", "weightKg": 50}, {"percentOf": "ex-pause-squat", "percentOf1rm": 70}):
        with pytest.raises(BadInput):
            plan_document("P", [[{"name": "A", "exercises": [{"exerciseId": "ex-pause-squat", "sets": 3, "reps": "3", **bad}]}]], "weight", "strength", "advanced", None)
    assert "textFromOtherPeople" in flag_plan({"id": "p", "isMine": True, "copied": True})
    assert "textFromOtherPeople" not in flag_plan({"id": "p", "isMine": True, "copied": False})
