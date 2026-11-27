"""The Messages API backend, against a fake client: no key and no SDK are needed to run these."""

import json
import sys
from types import SimpleNamespace

import pytest

from invoice2iso.extract import anthropic_api
from invoice2iso.extract.anthropic_api import AnthropicBackend, api_key
from invoice2iso.extract.prices import list_price
from invoice2iso.extract.prompt import PROMPT_VERSION, SCHEMA, SYSTEM, user_message
from invoice2iso.fields import Extraction
from invoice2iso.pdftext import Document

FIELDS = {
    "creditor_name": "Brightwater Tooling GmbH",
    "iban": "DE89370400440532013000",
    "bic": "COBADEFFXXX",
    "amount": "1180.00",
    "currency": "EUR",
    "due_date": "2026-12-15",
    "reference": "RF18539007547034",
}


def usage(inp=2400, out=600, thinking=450):
    return SimpleNamespace(
        input_tokens=inp,
        output_tokens=out,
        cache_creation_input_tokens=0,
        cache_read_input_tokens=0,
        output_tokens_details=SimpleNamespace(thinking_tokens=thinking),
    )


def reply(text: str | None, stop_reason: str = "end_turn"):
    content = [SimpleNamespace(type="thinking", thinking="")]
    if text is not None:
        content.append(SimpleNamespace(type="text", text=text))
    return SimpleNamespace(content=content, stop_reason=stop_reason, model="claude-haiku-5-5", usage=usage())


class FakeClient:
    def __init__(self, response):
        self.response, self.calls = response, []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


DOC = Document(rows=())


def test_sends_the_shared_prompt_and_schema_and_reads_the_fields():
    client = FakeClient(reply(json.dumps(FIELDS)))
    backend = AnthropicBackend(client=client)
    assert backend.extract(DOC, "inv-001") == Extraction(**FIELDS)
    (call,) = client.calls
    assert call["model"] == "claude-haiku-5-5"
    assert call["system"] == SYSTEM
    assert call["messages"] == [{"role": "user", "content": user_message(DOC.text)}]
    assert call["output_config"] == {"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}}


def test_records_what_the_eval_and_the_cost_line_need():
    backend = AnthropicBackend(client=FakeClient(reply(json.dumps(FIELDS))))
    backend.extract(DOC, "inv-001")
    rec = backend.last_record
    assert rec["id"] == "inv-001" and rec["backend"] == "anthropic" and rec["ok"]
    assert rec["prompt_version"] == PROMPT_VERSION
    assert rec["usage"] == {
        "input_tokens": 2400,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
        "output_tokens": 600,
        "thinking_tokens": 450,
    }
    assert rec["cost_usd_list_price"] == pytest.approx((2400 * 0.10 + 600 * 0.50) / 1e6)
    assert rec["duration_ms"] >= 0


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_a_stop_before_the_answer_is_no_extraction(stop_reason):
    backend = AnthropicBackend(client=FakeClient(reply('{"iban": "DE89', stop_reason)))
    assert backend.extract(DOC, "inv-001") == Extraction()
    assert backend.last_record["ok"] is False
    assert backend.last_record["stop_reason"] == stop_reason


def test_no_text_block_is_no_extraction():
    backend = AnthropicBackend(client=FakeClient(reply(None)))
    assert backend.extract(DOC, "inv-001") == Extraction()
    assert backend.last_record["ok"] is False


def test_list_price_has_two_tiers_and_no_guess_for_other_models():
    # $0.10 / $0.50 per million tokens up to a 100K-token prompt, $0.50 / $2.50 above it
    assert list_price("claude-haiku-5-5", 100_000, 1_000_000) == pytest.approx(0.1 * 0.10 + 0.50)
    assert list_price("claude-haiku-5-5", 200_000, 1_000_000) == pytest.approx(0.2 * 0.50 + 2.50)
    # cache writes at 1.25x the input price, reads at 0.1x
    assert list_price("claude-haiku-5-5", 0, 0, 1_000_000, 1_000_000) == pytest.approx(0.50 * 1.35)
    assert list_price("claude-some-other-model", 1, 1) is None


def test_the_key_comes_from_the_environment_or_a_dotenv_file(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    dotenv = tmp_path / ".env"
    dotenv.write_text("# local only\nANTHROPIC_API_KEY = 'test-key-from-file'\n", encoding="utf-8")
    assert api_key(dotenv) == "test-key-from-file"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-from-env")
    assert api_key(dotenv) == "test-key-from-env"


def test_no_key_says_where_to_put_one(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match=r"ANTHROPIC_API_KEY.*\.env"):
        api_key(tmp_path / ".env")


def test_no_sdk_says_how_to_install_it(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setitem(sys.modules, "anthropic", None)
    with pytest.raises(RuntimeError, match=r"pip install -e \.\[anthropic\]"):
        anthropic_api.make_client()


def test_the_real_sdk_sends_the_structured_output_request_and_parses_the_reply():
    anthropic = pytest.importorskip("anthropic")
    httpx = pytest.importorskip("httpx2")  # the 2.x SDK runs on httpx2
    sent = []

    def api(request):
        sent.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "id": "msg_test",
                "type": "message",
                "role": "assistant",
                "model": "claude-haiku-5-5",
                "content": [{"type": "text", "text": json.dumps(FIELDS)}],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {
                    "input_tokens": 2400,
                    "output_tokens": 600,
                    "cache_creation_input_tokens": 0,
                    "cache_read_input_tokens": 0,
                    "output_tokens_details": {"thinking_tokens": 450},
                },
            },
        )

    client = anthropic.Anthropic(
        api_key="test-key", http_client=httpx.Client(transport=httpx.MockTransport(api))
    )
    backend = AnthropicBackend(client=client)
    assert backend.extract(DOC, "inv-001") == Extraction(**FIELDS)
    (body,) = sent
    assert body["output_config"] == {"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}}
    assert body["system"] == SYSTEM and body["model"] == "claude-haiku-5-5"
    assert backend.last_record["usage"]["thinking_tokens"] == 450
