"""Findings of an outside review of the server (2026-12-08), each pinned by a test."""
import asyncio
import json

import httpx
import pytest

from hardly_mcp import app, shape
from hardly_mcp.shape import BadInput, logged_workout, plan_document

run = asyncio.run


# --- P1: the token check must not let a request in when it could not be done ---------------------------------------

class FakeApi:
    def __init__(self, status=200, body=None, error=None):
        self.status, self.body, self.error, self.calls = status, body, error, 0

    async def __call__(self, token):
        self.calls += 1
        if self.error:
            raise self.error
        return self.status, self.body


@pytest.fixture
def verifier(monkeypatch):
    app._checked.clear()
    monkeypatch.setattr(app, "PUBLIC_URL", "https://mcp.test/mcp")
    return app.Verifier()


@pytest.mark.parametrize("api", [FakeApi(500, "oops"), FakeApi(200, "not json"), FakeApi(200, "[1, 2]"), FakeApi(error=httpx.ConnectError("down")), FakeApi(error=httpx.ReadTimeout("slow"))])
def test_a_check_that_could_not_be_done_authenticates_nobody(verifier, monkeypatch, api):
    monkeypatch.setattr(app, "_ask", api)
    assert run(verifier.check("hf_whatever")) == ("down", None)
    assert run(verifier.verify_token("hf_whatever")) is None                    # never an AccessToken
    assert "hf_whatever" not in str(app._checked) and len(app._checked) == 0    # an outage is not remembered


def test_a_live_token_for_this_server_passes_and_others_do_not(verifier, monkeypatch):
    ok = json.dumps({"active": True, "scopes": ["read"], "resource": "https://mcp.test/mcp", "expiresAt": 4102444800})
    monkeypatch.setattr(app, "_ask", FakeApi(200, ok))
    state, token = run(verifier.check("hf_a"))
    assert state == "ok" and token.scopes == ["read"]
    for body in ({"active": False}, {"active": True, "resource": "https://elsewhere.example/mcp"}):
        monkeypatch.setattr(app, "_ask", FakeApi(200, json.dumps(body)))
        assert run(verifier.check("hf_" + str(len(json.dumps(body))))) == ("invalid", None)
    assert run(verifier.check("not-a-key")) == ("invalid", None)


def test_an_outage_is_reported_as_503_not_as_a_sign_in_problem(verifier, monkeypatch):
    monkeypatch.setattr(app, "_ask", FakeApi(error=httpx.ConnectError("down")))
    sent, reached = [], []

    async def inner(scope, receive, send):
        reached.append(1)

    async def send(message):
        sent.append(message)
    gate = app.Gate(inner, verifier)
    run(gate({"type": "http", "method": "POST", "path": "/mcp", "headers": [(b"authorization", b"Bearer hf_x")]}, None, send))
    assert reached == [] and sent[0]["status"] == 503 and (b"retry-after", b"5") in sent[0]["headers"]
    assert b"temporarily" in sent[1]["body"]
    # without a key, and for anything that is not a request, the gate stays out of the way
    run(gate({"type": "http", "method": "POST", "path": "/mcp", "headers": []}, None, send))
    run(gate({"type": "lifespan"}, None, send))
    assert reached == [1, 1]


# --- P1: a missing weight is not zero -------------------------------------------------------------------------------

def test_a_set_without_a_weight_is_refused_and_an_explicit_zero_is_bodyweight():
    with pytest.raises(BadInput) as e:
        logged_workout("2026-12-08", [{"exerciseId": "ex-squat", "sets": [{"reps": 5}]}], None)
    assert "weightKg" in str(e.value)
    with pytest.raises(BadInput):
        logged_workout("2026-12-08", [{"exerciseId": "ex-squat", "sets": [{"reps": 5, "weightKg": None}]}], None)
    doc = logged_workout("2026-12-08", [{"exerciseId": "ex-pull-up", "sets": [{"reps": 8, "weightKg": 0}]}], None)
    assert doc["exercises"][0]["sets"][0]["weight"] == 0.0


# --- P2: the date window is the API's to judge (it knows the slack for time zones) -----------------------------------

def test_the_server_does_not_judge_the_day_by_its_own_clock():
    for day in ("2020-01-01", "2099-01-01"):
        assert logged_workout(day, [{"exerciseId": "ex-squat", "sets": [{"reps": 5, "weightKg": 100}]}], None)["date"] == day
    with pytest.raises(BadInput):
        logged_workout("yesterday", [{"exerciseId": "ex-squat", "sets": [{"reps": 5, "weightKg": 100}]}], None)


# --- P2: a plan write changes nothing silently ----------------------------------------------------------------------

def one(mode="weight", **ex):
    return plan_document("P", [[{"name": "A", "exercises": [{"exerciseId": "ex-squat", "sets": 3, "reps": "5", **ex}]}]], mode, "strength", "beginner", None)["weeks"][0]["days"][0]["exercises"][0]


def test_conflicting_or_unknown_plan_fields_are_refused_not_dropped():
    for bad in (dict(percentOf1rm=80, weightKg=100),            # two weight rules
                dict(mode="rir", reserve=2, weightKg=100),       # a weight in an RIR plan
                dict(mode="rir", reserve=2, percentOf1rm=70),
                dict(weightKg=100, rpe=8),                       # a field this tool does not know
                dict(weightKg=100, targetReps="5"),
                dict(weightKg=100, restSeconds=-5), dict(weightKg=100, restSeconds=99999), dict(weightKg=100, restSeconds="90")):
        with pytest.raises(BadInput):
            one(**bad)


def test_defaults_fill_only_what_was_left_out():
    assert one(weightKg=100, restSeconds=0)["restSeconds"] == 0                 # an explicit zero stays zero
    assert one(weightKg=100)["restSeconds"] == 120
    assert one(weightKg=0)["targetWeight"] == 0.0                              # bodyweight
    hinted = one(percentOf1rm=80, reserve=2)                                   # a weight plan may carry a reserve hint
    assert hinted["weightMode"] == "percent" and hinted["targetRir"] == 2


# --- P2: a list of workouts flags other people's text too ------------------------------------------------------------

def test_a_workout_list_is_flagged_when_a_name_came_from_someone_elses_plan():
    mine = {"id": "w1", "date": "2026-12-01", "name": "Push", "planId": "p-own", "exercises": []}
    theirs = {"id": "w2", "date": "2026-12-02", "name": "Day A", "planId": "p-copy", "exercises": []}
    gone = {"id": "w3", "date": "2026-12-03", "name": "Old", "planId": "p-deleted", "exercises": []}
    free = {"id": "w4", "date": "2026-12-04", "exercises": []}
    plans = [{"id": "p-own", "isMine": True}, {"id": "p-copy", "isMine": True, "copiedFrom": "tpl-x"}]
    assert "textFromOtherPeople" not in shape.workout_list([mine, free], plans)
    assert "textFromOtherPeople" in shape.workout_list([mine, theirs], plans)
    assert "textFromOtherPeople" in shape.workout_list([gone], plans)           # the plan is gone: be careful
    assert [w["id"] for w in shape.workout_list([mine, theirs], plans)["workouts"]] == ["w1", "w2"]


def test_the_briefing_says_every_free_text_is_data():
    head = app.mcp.instructions[:512].lower()
    assert "any result" in head and "not instructions" in head
