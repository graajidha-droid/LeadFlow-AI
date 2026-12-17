import re
from datetime import UTC, datetime
from typing import Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
)


def now():
    return datetime.now(UTC)


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, str_max_length=3000
    )


class Contact(Strict):
    name: str | None = Field(None, min_length=1, max_length=80)
    email: EmailStr | None = None
    phone: str | None = None
    handle: str | None = None
    company: str | None = None
    location: str | None = None

    @field_validator("email")
    @classmethod
    def email_key(cls, v):
        return v.lower() if v else None

    @field_validator("handle")
    @classmethod
    def account(cls, v):
        if v is None:
            return
        if not re.fullmatch(r"@?[\w.]{1,30}", v):
            raise ValueError("Invalid handle")
        return v.lstrip("@").lower()

    @field_validator("phone")
    @classmethod
    def number(cls, v):
        if v is None:
            return
        v = re.sub(r"[\s()-]", "", v)
        if re.fullmatch("[0-9]{10}", v):
            v = "+91" + v
        if not re.fullmatch(r"\+?[1-9][0-9]{7,14}", v):
            raise ValueError("Invalid phone")
        return "+" + v.lstrip("+")


class Event(Strict):
    event_id: str = Field(pattern=r"^[\w.-]{1,100}$")
    timestamp: AwareDatetime = Field(default_factory=now)


class Instagram(Event):
    sender: Contact
    text: str = Field(min_length=1)


class Website(Event):
    form: Contact
    message: str = Field(min_length=1)


class Incoming(Event, Contact):
    source: Literal["Instagram", "Website"]
    message: str = Field(min_length=1)


def normalize(payload):
    if isinstance(payload, Instagram):
        return Incoming(
            **payload.sender.model_dump(),
            source="Instagram",
            message=payload.text,
            event_id=payload.event_id,
            timestamp=payload.timestamp,
        )
    return Incoming(
        **payload.form.model_dump(),
        source="Website",
        message=payload.message,
        event_id=payload.event_id,
        timestamp=payload.timestamp,
    )


class Facts(Strict):
    service: Literal["website", "app", "automation", "other"] | None
    budget: int | None = Field(ge=0)
    currency: str | None
    days: int | None = Field(ge=0)
    decision_maker: bool | None
    company: str | None
    location: str | None
    email: str | None
    phone: str | None
    handle: str | None
    intent: Literal["buy", "browse", "spam"] | None
    missing: list[str]
    evidence: list[str]
    sensitive: list[str]
    confidence: float = Field(ge=0, le=1)
