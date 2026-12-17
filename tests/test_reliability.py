from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.models import Incoming
from backend.qualification import Gemini, Offline
from backend.workflow import CRM


@pytest.fixture
def db(tmp_path):
    return CRM(tmp_path / "events.sqlite", Offline())


def lead(key):
    return Incoming(
        source="Instagram",
        event_id=key,
        handle="@sample",
        message="Need a website in 20 days for INR 90000",
    )


def test_parallel_replay(db):
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(db.process, [lead("same"), lead("same")]))
    assert sum(x["replay"] for x in results) == 1
    assert db.snapshot()["leads"][0]["count"] == 1


def test_retry_delivery(db, monkeypatch):
    real = db.deliver
    attempts = []

    def transient(*args):
        attempts.append(1)
        if len(attempts) == 1:
            raise OSError()
        real(*args)

    monkeypatch.setattr(db, "deliver", transient)
    assert db.process(lead("a"))["lead"]["count"] == 1
    assert len(attempts) == 2 and not db.snapshot()["errors"]


def test_contact_in_message(db):
    a = lead("a")
    a.message += " My email is TEST@example.com"
    first = db.process(a)
    second = db.process(
        Incoming(
            event_id="b",
            source="Website",
            message="Need an app",
            email="test@example.com",
        )
    )
    assert first["lead"]["id"] == second["lead"]["id"]


def test_optout_during_review(db):
    a = lead("a")
    a.message = "complaint"
    db.process(a)
    a.event_id = "b"
    a.message = "stop"
    db.process(a)
    db.review(1, "No more contact", True)
    assert db.snapshot()["leads"][0]["status"] == "Opted-out"


def test_sdk_configuration(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "local-test-only")
    model = Gemini("v2")
    model.client.close()
