import json
import os
import re
import time
from pathlib import Path

from dotenv import load_dotenv

from .models import Facts

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


class Gemini:
    def __init__(self, version, *, api_key=None):
        from google import genai
        from google.genai import types

        if version not in ("v1", "v2"):
            raise ValueError("Set PROMPT_VERSION to v1 or v2")
        self.version = version
        self.model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
        self.prompt = (ROOT / f"prompts/qualification_{version}.txt").read_text(
            encoding="utf8"
        )
        self.client = genai.Client(
            api_key=api_key if api_key is not None else os.environ["GEMINI_API_KEY"],
            http_options=types.HttpOptions(
                timeout=20000, retry_options=types.HttpRetryOptions(attempts=1)
            ),
        )
        self.tokens = [0, 0]
        self.complete = True
        self.calls = 0

    def generate(self, data, repair):
        self.calls += 1
        try:
            r = self.client.models.generate_content(
                model=self.model,
                contents=json.dumps(data, ensure_ascii=False),
                config={
                    "system_instruction": self.prompt + repair,
                    "response_mime_type": "application/json",
                    "response_json_schema": Facts.model_json_schema(),
                },
            )
            u = r.usage_metadata
            self.tokens[0] += u.prompt_token_count
            self.tokens[1] += u.total_token_count - u.prompt_token_count
            return r.text
        except Exception:
            self.complete = False
            raise

    def __call__(self, data):
        for attempt in range(2):
            try:
                raw = self.generate(
                    data,
                    ""
                    if not attempt
                    else "\nRegenerate valid JSON. Include every required key, null for unknown facts and arrays for lists.",
                )
                raw = raw.strip().removeprefix("```json").removesuffix("```").strip()
                return Facts.model_validate_json(raw, strict=True)
            except Exception:
                if attempt:
                    raise
                time.sleep(0.35)


class Offline:
    model = "Offline rules"
    version = "demo"

    def __call__(self, data):
        t = " ".join(data["messages"]).lower()

        def last(pattern):
            values = re.findall(pattern, t)
            return values[-1] if values else None

        amount = last(r"(₹|inr|rs\.?|\$|usd)\s*([\d,]+)(k)?")
        days = last(r"(\d+)\s*days?")
        service = last(r"\b(website|app|automation)\b")
        intent = (
            "browse"
            if re.search("browsing|student|no purchase", t)
            else "buy"
            if service
            else None
        )
        return Facts(
            service=service,
            budget=int(amount[1].replace(",", "")) * (1000 if amount[2] else 1)
            if amount
            else None,
            currency=("USD" if amount[0] in ("$", "usd") else "INR")
            if amount
            else None,
            days=int(days) if days else None,
            decision_maker=True
            if re.search(r"i (?:decide|approve|am the owner)", t)
            else None,
            intent=intent,
            missing=[],
            evidence=[x for x in [service, days] if x],
            sensitive=[],
            confidence=0.85 if intent else 0.71,
            **{
                k: data["contact"].get(k)
                for k in ("email", "phone", "handle", "company", "location")
            },
        )
