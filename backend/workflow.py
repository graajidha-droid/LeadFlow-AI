import json
import os
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from .models import Contact, now
from .policy import guard, move, score
from .qualification import ROOT


def retry(fn):
    try:
        return fn()
    except (OSError, sqlite3.OperationalError):
        time.sleep(0.1)
        return fn()


def history(lead, direction, text):
    lead["conversation"].append(
        {"time": now().isoformat(), "direction": direction, "text": text}
    )


def slots(db):
    taken = {
        r[0] for r in db.execute("SELECT slot FROM actions WHERE slot IS NOT NULL")
    }
    today = now().astimezone(timezone(timedelta(hours=5, minutes=30))).date()
    return [
        f"{today + timedelta(days=i)} {h}:00 IST"
        for i in range(1, 15)
        for h in (11, 15)
        if f"{today + timedelta(days=i)} {h}:00 IST" not in taken
    ][:2]


class CRM:
    def __init__(self, path, extract):
        self.path, self.extract = path, extract
        self.fallback = []
        with closing(self.connect()) as db:
            db.executescript((ROOT / "database/schema.sql").read_text())

    def connect(self):
        db = sqlite3.connect(self.path, timeout=50)
        db.row_factory = sqlite3.Row
        return db

    def snapshot(self):
        with closing(self.connect()) as db:
            data = {
                table: [
                    dict(r)
                    for r in db.execute(f"SELECT * FROM {table} ORDER BY rowid DESC")
                ]
                for table in ["reviews", "audit", "errors"]
            }
            data["errors"] += self.fallback
            data["leads"] = [
                json.loads(r[0])
                for r in db.execute(
                    "SELECT data FROM leads ORDER BY json_extract(data,'$.updated') DESC"
                )
            ]
            return dict(**data, model=self.extract.model, prompt=self.extract.version)

    def save(self, db, l):
        db.execute(
            "INSERT INTO leads VALUES(?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data",
            (l["id"], json.dumps(l)),
        )

    def review(self, id, notes, resolve):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM reviews WHERE id=? AND status='Pending'", (id,)
            ).fetchone()
            if not row:
                raise ValueError("No pending review")
            db.execute(
                "UPDATE reviews SET notes=notes||?,status=? WHERE id=?",
                ("\n" + notes, "Resolved" if resolve else "Pending", id),
            )
            l = json.loads(
                db.execute(
                    "SELECT data FROM leads WHERE id=?", (row["lead"],)
                ).fetchone()[0]
            )
            if resolve:
                move(l, "Closed")
                if l["opt_out"]:
                    move(l, "Opted-out")
            self.save(db, l)

    def process(self, event, lead_id=None, expire=False):
        try:
            return retry(lambda: self.transaction(event, lead_id, expire))
        except sqlite3.Error as exc:
            row = (now().isoformat(), event.event_id, "Database", type(exc).__name__)
            try:
                with closing(self.connect()) as db, db:
                    db.execute("INSERT INTO errors VALUES(?,?,?,?)", row)
            except sqlite3.Error:
                self.fallback.append(
                    dict(zip(("time", "event", "operation", "detail"), row))
                )
            raise

    def transaction(self, e, lead_id, expire):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute(
                "SELECT result FROM events WHERE id=?", (e.event_id,)
            ).fetchone()
            if old:
                return dict(json.loads(old[0]), replay=True)
            contact = e.model_dump(include=set(Contact.model_fields), exclude_none=True)
            # Match only explicitly self-identified email addresses, never model guesses.
            address = re.search(
                r"\bmy email (?:is|:)\s*([\w.+-]+@[\w.-]+\.[a-z]+)",
                e.message,
                re.IGNORECASE,
            )
            if address and "email" not in contact:
                try:
                    contact["email"] = Contact(email=address[1]).email
                except ValueError:
                    pass
            keys = [
                k + ":" + contact[k]
                for k in ("email", "phone", "handle")
                if contact.get(k)
            ]
            matches = {
                row[0]
                for key in keys
                for row in db.execute("SELECT lead FROM identities WHERE key=?", (key,))
            }
            if lead_id:
                matches.add(lead_id)
            conflict = len(matches) > 1
            id = next(iter(matches)) if len(matches) == 1 else uuid4().hex
            row = db.execute("SELECT data FROM leads WHERE id=?", (id,)).fetchone()
            if lead_id and not row:
                raise ValueError("Unknown lead")
            stamp = now().isoformat()
            l = (
                json.loads(row[0])
                if row
                else {
                    "id": id,
                    "source": e.source,
                    "channels": [],
                    "contact": {},
                    "facts": {},
                    "status": "New",
                    "owner": "Automation",
                    "created": stamp,
                    "activity": [{"time": stamp, "status": "New"}],
                    "conversation": [],
                    "opt_out": False,
                    "count": 0,
                    "slots": [],
                    "booking": None,
                }
            )
            l["updated"] = stamp
            if e.source not in l["channels"]:
                l["channels"].append(e.source)
            l["contact"].update(contact)
            if not expire:
                history(l, "Customer", e.message)
                l["conversation"][-1].update(
                    source=e.source, timestamp=e.timestamp.isoformat()
                )
            flag = guard(e.message)
            if flag == "Opt-out":
                l["opt_out"] = True
            if conflict:
                flag = "Conflicting identities"
            if expire and (
                l["status"] != "Awaiting Clarification"
                or now() < datetime.fromisoformat(l["deadline"])
            ):
                raise ValueError(
                    "Clarification window still open or no question pending"
                )
            l.update(model=self.extract.model, prompt=self.extract.version)
            if l["status"] in ("Handed Over", "Opted-out"):
                action = "Suppressed"
            else:
                move(l, "Qualifying")
                choice = e.message.strip() in l["slots"]
                if not (flag or expire or choice or l["opt_out"]):
                    try:
                        result = self.extract(
                            {
                                "contact": l["contact"],
                                "messages": [
                                    x["text"]
                                    for x in l["conversation"]
                                    if x["direction"] == "Customer"
                                ][-12:],
                            }
                        )
                        f = result.model_dump(exclude_none=True)
                        if self.extract.version in ("v1", "v2") and not any(
                            q.strip() and q.lower() in x["text"].lower()
                            for q in result.evidence
                            for x in l["conversation"]
                            if x["direction"] == "Customer"
                        ):
                            flag = "Missing supporting evidence"
                        for key in ("phone", "email", "handle"):
                            if key in l["contact"]:
                                f[key] = l["contact"][key]
                                continue
                            if (
                                key in f
                                and key not in contact
                                and f[key].lower()
                                not in " ".join(
                                    x["text"].lower()
                                    for x in l["conversation"]
                                    if x["direction"] == "Customer"
                                )
                            ):
                                del f[key]
                        l["facts"].update(f)
                        l["facts"]["missing"] = [
                            k
                            for k in (
                                "service",
                                "budget",
                                "currency",
                                "days",
                                "decision_maker",
                            )
                            if l["facts"].get(k) is None
                        ]
                    except Exception as exc:  # noqa: BLE001 - fail closed across provider SDK errors
                        flag = "Qualification failure"
                        self.error(db, e, flag, exc)
                f = l["facts"]
                if f.get("sensitive"):
                    flag = flag or "Sensitive content"
                    if "opt" in str(f["sensitive"]).lower():
                        l["opt_out"] = True
                usable = any(l["contact"].get(k) for k in ("email", "phone", "handle"))
                l.update(score(f, usable))
                move(l, "Scored")
                try:
                    action = self.route(db, l, e, flag, expire, choice, usable)
                except (OSError, TimeoutError) as exc:
                    self.error(db, e, "Delivery", exc)
                    action = self.handoff(db, l, "Delivery failure")
            l["action"] = action
            self.save(db, l)
            if not conflict:
                for key in keys:
                    db.execute(
                        "INSERT OR IGNORE INTO identities VALUES(?,?)", (key, id)
                    )
            response = {"lead": l, "replay": False, "matched": bool(row)}
            db.execute(
                "INSERT INTO events VALUES(?,?,?)",
                (e.event_id, id, json.dumps(response)),
            )
            db.execute(
                "INSERT INTO audit VALUES(?,?,?,?,?,?,?,?)",
                (
                    stamp,
                    id,
                    f"{e.source} [redacted] {len(e.message)} chars",
                    json.dumps({k: "***" for k in l["facts"]}),
                    l["classification"] + " / " + l["status"],
                    action,
                    l["model"],
                    l["prompt"],
                ),
            )
            return response

    def error(self, db, e, operation, exc):
        db.execute(
            "INSERT INTO errors VALUES(?,?,?,?)",
            (now().isoformat(), e.event_id, operation, type(exc).__name__),
        )

    def handoff(self, db, l, reason):
        if "failure" in reason:
            move(l, "Error")
        move(l, "Handed Over")
        l["owner"] = "Sales desk"
        db.execute(
            "INSERT INTO reviews(lead,reason,owner) VALUES(?,?,?)",
            (l["id"], reason, l["owner"]),
        )
        return "Review · " + reason

    def deliver(self, db, key, id, slot):
        db.execute("INSERT OR IGNORE INTO actions VALUES(?,?,?)", (key, id, slot))
        if not db.execute("SELECT changes()").fetchone()[0]:
            raise OSError("Action conflict")

    def route(self, db, l, e, flag, expire, choice, usable):
        if flag and flag != "Opt-out":
            return self.handoff(db, l, flag)
        if l["opt_out"]:
            move(l, "Opted-out")
            return "Opt-out"
        if l["confidence"] < 0.70:
            return self.handoff(db, l, "Low confidence")
        if l["booking"]:
            move(l, "Meeting Booked")
            return "Already booked"
        f = l["facts"]
        if f.get("intent") in ("spam", "browse") or f.get("service") == "other":
            move(l, "Parked")
            return "Park"
        if not usable:
            return self.handoff(db, l, "Missing contact")
        questions = {
            "service": "What service do you need?",
            "budget": "What is your budget and currency?",
            "days": "When do you need it?",
        }
        missing = [v for k, v in questions.items() if f.get(k) is None]
        if f.get("budget") is not None and f.get("currency") != "INR":
            return self.handoff(db, l, "Check currency")
        if expire or (missing and l.get("deadline")):
            if f.get("intent") == "buy":
                return self.handoff(db, l, "Incomplete purchase enquiry")
            move(l, "Parked")
            return "Park"
        slot = None
        if missing:
            msg = " ".join(missing[:2])
            state = "Awaiting Clarification"
        elif f.get("intent") != "buy":
            return self.handoff(db, l, "Uncertain intent")
        elif l["classification"] == "Hot":
            available = slots(db)
            if choice and e.message not in available:
                l["slots"] = []
                return self.handoff(db, l, "Requested slot unavailable")
            if choice and e.message in available:
                slot = e.message
                state = "Meeting Booked"
                msg = f"Simulated Google Meet consultation confirmed for {slot}. No calendar event created."
            else:
                if not available:
                    return self.handoff(db, l, "No slots")
                state = "Booking Pending"
                msg = (
                    "Simulated Google Meet consultation. Choose a slot: "
                    + " or ".join(available)
                )
        elif l["classification"] == "Warm":
            state = "Follow-up Sent"
            msg = f"Thanks for your {f['service']} enquiry. Could you share your priorities for the next {f['days']} days?"
        else:
            move(l, "Parked")
            return "Park"
        if l["count"] >= int(os.getenv("MAX_MESSAGES", "3")):
            return self.handoff(db, l, "Message limit")
        if (
            not slot
            and l.get("last")
            and now() - datetime.fromisoformat(l["last"])
            < timedelta(hours=float(os.getenv("FOLLOW_UP_HOURS", "24")))
            and l["activity"][-3]["status"] != "Awaiting Clarification"
        ):
            previous = l["activity"][-3]["status"]
            if previous == state:
                move(l, state)
                return "Cooldown"
            return self.handoff(db, l, "Cooldown · changed priority")
        retry(lambda: self.deliver(db, e.event_id + ":out", l["id"], slot))
        history(l, "Assistant", msg)
        l["count"] += 1
        l["last"] = now().isoformat()
        l["slots"] = available if state == "Booking Pending" else []
        if slot:
            l["booking"] = slot
        if state == "Awaiting Clarification":
            l["deadline"] = (now() + timedelta(hours=24)).isoformat()
        move(l, state)
        return state
