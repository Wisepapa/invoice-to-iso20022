"""LLM backend through the Claude Messages API, for anyone with an API key (ANTHROPIC_API_KEY or .env).

The same system prompt, JSON schema, model and effort as the claude-cli backend, so the two compare like
for like. The schema is sent as a structured output (`output_config.format`): the answer is JSON that
fits it, unless the model stops first. A refusal or a cut at max_tokens is recorded as no extraction.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from invoice2iso.extract.prices import record_price
from invoice2iso.extract.prompt import PROMPT_VERSION, SCHEMA, SYSTEM, parse_fields, user_message
from invoice2iso.fields import Extraction
from invoice2iso.pdftext import Document

DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_EFFORT = "medium"
MAX_TOKENS = (
    8000  # thinking shares this budget; the recorded Haiku runs used about 630 output tokens an invoice
)
DOTENV = Path(__file__).resolve().parents[3] / ".env"  # git-ignored


def api_key(dotenv: Path = DOTENV) -> str:
    if key := os.environ.get("ANTHROPIC_API_KEY"):
        return key
    if dotenv.exists():
        for line in dotenv.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() == "ANTHROPIC_API_KEY" and value.strip():
                return value.strip().strip("'\"")
    raise RuntimeError(f"no API key: set ANTHROPIC_API_KEY, or write ANTHROPIC_API_KEY=... in {dotenv}")


def make_client(dotenv: Path = DOTENV):
    key = api_key(dotenv)
    try:
        import anthropic
    except ImportError as missing:
        raise RuntimeError("the anthropic SDK is not installed: pip install -e .[anthropic]") from missing
    return anthropic.Anthropic(api_key=key)


def _fields(response) -> dict | None:
    if response.stop_reason != "end_turn":
        return None
    text = next((block.text for block in response.content if block.type == "text"), None)
    try:
        data = json.loads(text) if text is not None else None
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def record_from_response(response, doc_id: str, effort: str, duration_ms: float) -> dict:
    """The same record the claude-cli backend keeps, so both replay and price the same way."""
    usage = response.usage
    details = getattr(usage, "output_tokens_details", None)
    fields = _fields(response)
    rec = {
        "id": doc_id,
        "backend": "anthropic",
        "model": response.model,
        "effort": effort,
        "prompt_version": PROMPT_VERSION,
        "ok": fields is not None,
        "stop_reason": response.stop_reason,
        "fields": fields,
        "usage": {
            "input_tokens": usage.input_tokens,
            "cache_creation_input_tokens": usage.cache_creation_input_tokens or 0,
            "cache_read_input_tokens": usage.cache_read_input_tokens or 0,
            "output_tokens": usage.output_tokens,
            "thinking_tokens": getattr(details, "thinking_tokens", 0) or 0,
        },
        "duration_ms": round(duration_ms),
    }
    return {**rec, "cost_usd_list_price": record_price(rec)}


class AnthropicBackend:
    name = "anthropic"

    def __init__(self, model: str = DEFAULT_MODEL, effort: str = DEFAULT_EFFORT, client=None):
        self.model, self.effort = model, effort
        self._client = client
        self.last_record: dict | None = None

    def extract(self, doc: Document, doc_id: str = "") -> Extraction:
        if self._client is None:
            self._client = make_client()
        started = time.monotonic()
        response = self._client.messages.create(
            model=self.model,
            max_tokens=MAX_TOKENS,
            system=SYSTEM,
            messages=[{"role": "user", "content": user_message(doc.text)}],
            output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": SCHEMA}},
        )
        elapsed = (time.monotonic() - started) * 1000
        self.last_record = record_from_response(response, doc_id, self.effort, elapsed)
        return parse_fields(self.last_record["fields"]) if self.last_record["ok"] else Extraction()
