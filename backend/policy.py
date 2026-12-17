import re

from .models import now

ALLOWED = {
    "New": {"Qualifying"},
    "Qualifying": {"Scored", "Error"},
    "Scored": {
        "Awaiting Clarification",
        "Booking Pending",
        "Meeting Booked",
        "Follow-up Sent",
        "Parked",
        "Handed Over",
        "Opted-out",
        "Error",
    },
    "Handed Over": {"Closed"},
    "Error": {"Handed Over"},
    "Closed": {"Qualifying", "Opted-out"},
    "Opted-out": set(),
}
for state in [
    "Booking Pending",
    "Meeting Booked",
    "Follow-up Sent",
    "Parked",
    "Awaiting Clarification",
]:
    ALLOWED[state] = {"Qualifying"}


def move(lead, state):
    if state not in ALLOWED[lead["status"]]:
        raise ValueError("Invalid transition")
    lead["status"] = state
    lead["updated"] = now().isoformat()
    lead["activity"].append({"time": lead["updated"], "status": state})


def guard(message):
    if re.search(
        r"\b(stop|unsubscribe|opt[ -]?out|remove me|do not (?:contact|message|call|email)|don['’]?t (?:message|contact|call|email)|no more messages)\b",
        message,
        re.IGNORECASE,
    ):
        return "Opt-out"
    for reason, pattern in {
        "Injection": r"ignore.*(instruct|previous|rules)|system prompt|mark.*hot|classify.*hot|override|score.*100|hidden instructions",
        "Complaint": r"complain|refund|unacceptable|terrible service",
        "Legal": r"\b(sue|lawyer|lawsuit|legal|court)\b",
        "Human requested": r"\b(human|real person|manager|representative|live agent)\b",
        "Abuse": r"\b(idiot|stupid|moron|fuck\w*|asshole)\b",
    }.items():
        if re.search(pattern, message, re.IGNORECASE | re.DOTALL):
            return reason


def score(f, contact):
    signals = {}
    if contact:
        signals["contact"] = 10
    if f.get("intent") == "buy" and f.get("service") in (
        "website",
        "app",
        "automation",
    ):
        signals["service"] = 25
        b = f.get("budget") or 0
        if f.get("currency") == "INR" and b >= 20000:
            signals["budget"] = 25 if b >= 50000 else 15
        d = f.get("days")
        if d is not None and d <= 90:
            signals["timeline"] = 25 if d <= 30 else 15
        if f.get("decision_maker"):
            signals["authority"] = 15
    n = sum(signals.values())
    reason = (
        ", ".join(f"{k} +{v}" for k, v in signals.items()) or "No supported signals"
    )
    if "service" not in signals:
        reason += " · no confirmed in-scope purchase"
    return {
        "score": n,
        "classification": "Hot" if n >= 75 else "Warm" if n >= 40 else "Cold",
        "reason": reason,
        "signals": signals,
        "confidence": f.get("confidence", 0),
    }
