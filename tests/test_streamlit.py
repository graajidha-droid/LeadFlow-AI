"""Streamlit UI checks use isolated synthetic data without any API requests."""

import secrets
from concurrent.futures import ThreadPoolExecutor

from streamlit.testing.v1 import AppTest

from backend import streamlit_demo as demo
from backend.models import Incoming
from backend.qualification import ROOT, Gemini


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception


def login():
    app = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=20)
    password = secrets.token_urlsafe(24)
    app.secrets["demo"] = {"DEMO_PASSWORD": password}
    app.run()
    app.text_input[0].set_value(password)
    click(app, "Open workspace")
    return app


def page(app, name):
    app.radio(key="page").set_value(name).run()
    assert not app.exception


def sample(app, name):
    app.selectbox[0].select(name).run()
    click(app, "Process enquiry")
    return app.session_state["room"].crm.snapshot()["leads"][0]


def test_locked():
    app = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=20)
    app.secrets["demo"] = {}
    app.run()
    assert "locked" in app.error[0].value and "room" not in app.session_state
    app.secrets["demo"] = {"DEMO_PASSWORD": secrets.token_urlsafe(24)}
    app.run()
    app.text_input[0].set_value("wrong")
    click(app, "Open workspace")
    assert "room" not in app.session_state and not app.metric


def test_simulator_reply_booking_and_reruns():
    app = login()
    page(app, "Lead Simulator")
    lead = sample(app, "Incomplete")
    assert lead["status"] == "Awaiting Clarification"
    next(i for i in app.text_input if i.label == "Customer reply").set_value(
        "INR 75000 in 15 days"
    )
    click(app, "Send reply")
    room = app.session_state["room"]
    lead = room.crm.snapshot()["leads"][0]
    assert lead["classification"] == "Hot"
    click(app, lead["slots"][0])
    app.run()
    page(app, "CRM")
    app.run()
    snapshot = room.crm.snapshot()
    assert len(snapshot["audit"]) == 3 and len(snapshot["leads"]) == 1
    assert snapshot["leads"][0]["status"] == "Meeting Booked"
    assert snapshot["leads"][0]["count"] == 3


def test_sources_and_isolation():
    app = login()
    page(app, "Lead Simulator")
    lead = sample(app, "Warm")
    app.run()
    next(r for r in app.radio if r.label == "Source").set_value("Instagram").run()
    other = sample(app, "Warm")
    assert lead["id"] == other["id"] and other["count"] == 1
    assert set(other["channels"]) == {"Instagram", "Website"}
    assert sample(app, "Cold")["status"] == "Parked"
    first = app.session_state["room"]
    second = login().session_state["room"]
    assert first.crm.path != second.crm.path
    assert not second.crm.snapshot()["leads"]
    click(app, "Sign out and clear data")
    assert not first.crm.path.exists() and "room" not in app.session_state


def test_review_and_evaluation():
    app = login()
    click(app, "Launch simulator")
    assert sample(app, "Adversarial")["status"] == "Handed Over"
    page(app, "Human Review")
    app.text_area[0].set_value("Investigated")
    click(app, "Save note")
    app.text_area[0].set_value("Complete")
    click(app, "Resolve")
    assert (
        app.session_state["room"].crm.snapshot()["reviews"][0]["status"] == "Resolved"
    )
    page(app, "Evaluation")
    assert len(app.table) == 2 and len(app.metric) == 4


def test_repeated_token_and_quota(monkeypatch):
    monkeypatch.setattr(demo, "minute", demo.Window(1, 60))
    attempts = []

    def unavailable(*args):
        attempts.append(1)
        raise TimeoutError

    monkeypatch.setattr(Gemini, "generate", unavailable)
    room = demo.Workspace(secrets.token_urlsafe(24))
    event = Incoming(event_id=room.event_id, source="Website", message="Need an app")
    room.submit(event)
    room.submit(event)
    assert room.crm.extract.limited
    assert len(attempts) == 1
    assert len(room.crm.snapshot()["audit"]) == 1
    assert room.crm.snapshot()["leads"][0]["status"] == "Handed Over"
    room.close()


def test_concurrent_window():
    window = demo.Window(4, 60)
    with ThreadPoolExecutor(8) as workers:
        assert sum(workers.map(lambda _: window.allow(), range(25))) == 4
