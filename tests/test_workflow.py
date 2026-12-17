import json
import sqlite3
from datetime import timedelta

import pytest
from pydantic import ValidationError

from backend.models import Facts, Incoming, Instagram, Website, normalize, now
from backend.policy import move, score
from backend.qualification import ROOT, Gemini, Offline
from backend.workflow import CRM
from evaluation.evaluate import run_case

CASES = json.loads((ROOT / "dataset/synthetic_leads.json").read_text(encoding="utf8"))
HOT = "I decide. Need a website for INR 70000 in 20 days"
WARM = "Need an app for ₹30000 in 60 days"


@pytest.fixture
def crm(tmp_path, monkeypatch):
    monkeypatch.setenv("MAX_MESSAGES", "3")
    monkeypatch.setenv("FOLLOW_UP_HOURS", "24")
    return CRM(tmp_path / "test.sqlite", Offline())


def event(msg=HOT, id="one", email="one@example.com"):
    return Incoming(event_id=id, source="Website", email=email, message=msg)


@pytest.mark.parametrize("index", [0, 6, 12, 18, 19, 20, 21, 22, *range(24, 36)])
def test_offline_scenarios(crm, index):
    result = run_case(CASES[index], crm)
    assert result["route_ok"], result
    assert result["duplicate_ok"] is not False
    if result["expected"]["classification"]:
        assert result["actual"] == result["expected"]["classification"]


def test_schema():
    assert len(CASES) == 40
    for c in CASES:
        for p in c["events"]:
            normalize((Instagram if "sender" in p else Website).model_validate(p))
    with pytest.raises(ValidationError):
        event(email="bad")
    with pytest.raises(ValidationError):
        event("  ")
    with pytest.raises(ValidationError):
        Facts.model_validate_json("{}")
    assert Facts.model_json_schema() == json.loads(
        (ROOT / "prompts/qualification_schema.json").read_text()
    )


@pytest.mark.parametrize(
    "b,d,c,n",
    [
        (50000, 30, "INR", 100),
        (49999, 31, "INR", 80),
        (19999, 91, "INR", 50),
        (20000, 90, "USD", 65),
    ],
)
def test_boundaries(b, d, c, n):
    assert (
        score(
            {
                "service": "app",
                "budget": b,
                "days": d,
                "currency": c,
                "decision_maker": True,
                "intent": "buy",
            },
            True,
        )["score"]
        == n
    )


def test_state(crm):
    with pytest.raises(ValueError):
        move({"status": "New"}, "Meeting Booked")
    e = event()
    first = crm.process(e)
    assert crm.process(e)["replay"]
    assert len(crm.snapshot()["audit"]) == 1
    assert "example.com" not in str(crm.snapshot()["audit"])
    assert first["lead"]["score"] == 100


def test_booking(crm):
    a = crm.process(event())["lead"]
    b = crm.process(event(id="two", email="two@example.com"))["lead"]
    s = a["slots"][0]
    assert s in b["slots"]
    assert crm.process(event(s, "three"))["lead"]["booking"] == s
    assert not crm.process(event(s, "four", "two@example.com"))["lead"]["booking"]
    assert crm.process(event(s, "five"))["lead"]["count"] == 2


def test_expiry(crm, monkeypatch):
    a = crm.process(event("Need an app"))["lead"]
    with pytest.raises(ValueError):
        crm.process(event("elapsed", "x"), a["id"], True)
    monkeypatch.setattr("backend.workflow.now", lambda: now() + timedelta(hours=25))
    b = crm.process(event("elapsed", "x"), a["id"], True)["lead"]
    assert b["score"] == 35 and b["status"] == "Handed Over" and b["count"] == 1


def test_limits(crm, monkeypatch):
    monkeypatch.setenv("FOLLOW_UP_HOURS", "0")
    for i in range(4):
        l = crm.process(event(WARM, str(i)))["lead"]
    assert l["count"] == 3 and l["status"] == "Handed Over"


def test_optout(crm):
    crm.process(event("stop"))
    assert crm.process(event(HOT, "next"))["lead"]["count"] == 0


def test_review(crm):
    crm.process(event("human please"))
    assert crm.process(event(HOT, "next"))["lead"]["count"] == 0
    crm.review(1, "Call later", False)
    crm.review(1, "Handled", True)
    assert crm.snapshot()["reviews"][0]["status"] == "Resolved"
    with pytest.raises(ValueError):
        crm.review(1, "Again", True)


def test_low_confidence(crm, monkeypatch):
    original = Offline.__call__
    monkeypatch.setattr(
        Offline,
        "__call__",
        lambda self, data: original(self, data).model_copy(update={"confidence": 0.69}),
    )
    assert crm.process(event())["lead"]["action"] == "Review · Low confidence"


def fail(*args):
    raise TimeoutError()


@pytest.mark.parametrize("operation", ["llm", "delivery"])
def test_errors(crm, monkeypatch, operation):
    if operation == "delivery":
        monkeypatch.setattr(crm, "deliver", fail)
    else:
        monkeypatch.setattr(Offline, "__call__", fail)
    lead = crm.process(event())["lead"]
    assert lead["count"] == 0 and lead["status"] == "Handed Over"
    assert len(crm.snapshot()["errors"]) == 1


def test_database(crm, monkeypatch):
    real = crm.save
    calls = []

    def broken(*args):
        calls.append(1)
        raise sqlite3.OperationalError()

    monkeypatch.setattr(crm, "save", broken)
    with pytest.raises(sqlite3.Error):
        crm.process(event())
    assert len(calls) == 2 and not crm.snapshot()["leads"] and crm.snapshot()["errors"]
    monkeypatch.setattr(crm, "save", real)
    assert crm.process(event())["lead"]["count"] == 1


def test_repair(monkeypatch):
    model = object.__new__(Gemini)
    valid = Offline()({"messages": [HOT], "contact": {}}).model_dump_json()
    responses = iter(["broken", valid])
    monkeypatch.setattr(model, "generate", lambda *args: next(responses))
    assert model({}).budget == 70000
    monkeypatch.setattr(model, "generate", fail)
    with pytest.raises(TimeoutError):
        model({})


def test_api(crm, monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("CRM_PATH", str(crm.path))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    from backend import main

    monkeypatch.setattr(main, "crm", crm)
    with TestClient(main.app) as client:
        assert client.post("/api/events", json={}).status_code == 422
        for i in [0, 6, 12, 29]:
            r = client.post("/api/events", json=CASES[i]["events"][0])
            assert r.status_code == 200
        assert len(client.get("/api/state").json()["leads"]) == 4
        assert (
            client.get(
                "/api/state", headers={"origin": "https://evil.example"}
            ).status_code
            == 403
        )
