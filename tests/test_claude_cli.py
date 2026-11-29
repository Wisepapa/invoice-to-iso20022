import base64
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from docs import make_doc
from invoice2iso.extract import recorded
from invoice2iso.extract.claude_cli import ClaudeCliBackend, command, find_cli
from invoice2iso.extract.prompt import SCHEMA, SYSTEM
from invoice2iso.fields import FIELDS
from invoice2iso.generate import synth
from invoice2iso.generate.corpus import write_corpus

FIELDS_OUT = {
    "creditor_name": "Velora Logistics GmbH",
    "iban": "DE89370400440532013000",
    "bic": None,
    "amount": "1234.50",
    "currency": "EUR",
    "due_date": "2026-03-15",
    "reference": "RF18539007547034",
}
ENVELOPE = {
    "type": "result",
    "is_error": False,
    "stop_reason": "end_turn",
    "structured_output": FIELDS_OUT,
    "usage": {"input_tokens": 2, "cache_creation_input_tokens": 2400, "output_tokens": 700},
    "modelUsage": {"claude-haiku-5-5": {"costUSD": 0.001}},
    "total_cost_usd": 0.001,
    "duration_ms": 4000,
    "session_id": "should-not-be-kept",
    "uuid": "should-not-be-kept",
    "credential_expires_at": "should-not-be-kept",
}


class FakeRunner:
    def __init__(self, envelope=ENVELOPE, returncode=0):
        self.envelope, self.returncode, self.calls = envelope, returncode, []

    def __call__(self, cmd, stdin, cwd):
        system_file = Path(cmd[cmd.index("--system-prompt-file") + 1])
        self.calls.append({"cmd": cmd, "stdin": stdin, "cwd": cwd, "system": system_file.read_text("utf-8")})
        stdout = json.dumps(self.envelope) if self.envelope is not None else ""
        return subprocess.CompletedProcess(cmd, self.returncode, stdout, "boom")


def test_command_gives_the_model_no_tools_settings_mcp_or_session():
    cmd = command("claude", "claude-haiku-5-5", "medium", Path("system.txt"))
    assert cmd[cmd.index("--tools") + 1] == ""
    assert cmd[cmd.index("--setting-sources") + 1] == ""
    assert "--strict-mcp-config" in cmd
    assert "--no-session-persistence" in cmd
    assert "--disable-slash-commands" in cmd
    assert cmd[cmd.index("--model") + 1] == "claude-haiku-5-5"
    assert json.loads(cmd[cmd.index("--json-schema") + 1]) == SCHEMA


def test_schema_requires_every_field_and_nothing_else():
    assert SCHEMA["required"] == list(FIELDS)
    assert SCHEMA["additionalProperties"] is False


def test_extract_sends_the_invoice_text_and_the_shared_system_prompt():
    runner = FakeRunner()
    backend = ClaudeCliBackend(exe="claude", runner=runner)
    result = backend.extract(make_doc(["Rechnung"], ["IBAN DE89 3704 0044 0532 0130 00"]), "inv-x")
    assert result.as_dict() == FIELDS_OUT
    call = runner.calls[0]
    assert "IBAN DE89 3704 0044 0532 0130 00" in call["stdin"]
    assert call["system"] == SYSTEM
    assert not call["cwd"].exists()  # the empty working folder is removed after the call


def test_record_keeps_usage_and_drops_account_fields():
    backend = ClaudeCliBackend(exe="claude", runner=FakeRunner())
    backend.extract(make_doc(["x"]), "inv-x")
    rec = backend.last_record
    assert rec["model"] == "claude-haiku-5-5"
    assert rec["usage"]["output_tokens"] == 700
    assert not {"session_id", "uuid", "credential_expires_at"} & set(rec)


def test_an_error_reply_scores_as_empty_fields():
    backend = ClaudeCliBackend(exe="claude", runner=FakeRunner({**ENVELOPE, "is_error": True}))
    assert backend.extract(make_doc(["x"]), "inv-x").as_dict() == dict.fromkeys(FIELDS)
    assert backend.last_record["ok"] is False


def test_a_crash_without_output_raises():
    backend = ClaudeCliBackend(exe="claude", runner=FakeRunner(None, returncode=1))
    with pytest.raises(RuntimeError, match="boom"):
        backend.extract(make_doc(["x"]), "inv-x")


def test_cli_path_can_be_set_explicitly(monkeypatch):
    monkeypatch.setenv("CLAUDE_CLI", "C:/tools/claude.exe")
    assert find_cli() == "C:/tools/claude.exe"


def test_record_then_replay_offline(tmp_path):
    specs = synth.make_specs(n=3, seed=11)
    corpus = tmp_path / "corpus"
    write_corpus(specs, corpus)
    labels = [s.label() for s in specs]
    runner = FakeRunner()
    backend = ClaudeCliBackend(exe="claude", runner=runner)
    written = recorded.record(backend, corpus, labels, base=tmp_path / "rec", progress=lambda _: None)
    assert len(written) == 3
    again = recorded.record(backend, corpus, labels, base=tmp_path / "rec", progress=lambda _: None)
    assert again == [] and len(runner.calls) == 3  # recorded invoices are never paid for twice
    predictions, title = recorded.replay("claude-cli", corpus, labels, base=tmp_path / "rec")
    assert title == "claude-cli (claude-haiku-5-5)"
    assert predictions[labels[0]["id"]].as_dict() == FIELDS_OUT


ALLOWED_KEYS = {
    "id",
    "backend",
    "model",
    "effort",
    "prompt_version",
    "ok",
    "stop_reason",
    "fields",
    "usage",
    "cost_usd_list_price",
    "duration_ms",
    "track",
    "input",
    "input_sha256",
    "disagreed",
    "merge",
    "reads",
    "strips",
}


def test_committed_recordings_hold_no_account_or_machine_data():
    for path in recorded.RECORDED.rglob("*.json"):
        text = path.read_text(encoding="utf-8")
        assert set(json.loads(text)) <= ALLOWED_KEYS, path
        assert ":\\\\" not in text and "/Users/" not in text and "/home/" not in text, path


# --- image input -----------------------------------------------------------------------------

STREAM = (
    json.dumps({"type": "system", "subtype": "init", "session_id": "should-not-be-kept"})
    + "\n"
    + json.dumps({"type": "assistant", "message": {"content": []}})
    + "\n"
    + json.dumps({**ENVELOPE, "type": "result"})
    + "\n"
)


class FakeStreamRunner:
    def __init__(self, stdout=STREAM, returncode=0):
        self.stdout, self.returncode, self.calls = stdout, returncode, []

    def __call__(self, cmd, stdin, cwd):
        system_file = Path(cmd[cmd.index("--system-prompt-file") + 1])
        self.calls.append({"cmd": cmd, "stdin": stdin, "cwd": cwd, "system": system_file.read_text("utf-8")})
        return subprocess.CompletedProcess(cmd, self.returncode, self.stdout, "boom")


def test_image_command_keeps_every_isolation_flag_and_adds_only_stream_input():
    text = command("claude", "claude-haiku-5-5", "medium", Path("system.txt"))
    image = command("claude", "claude-haiku-5-5", "medium", Path("system.txt"), image=True)
    assert cmd_flag(image, "--tools") == "" and cmd_flag(image, "--setting-sources") == ""
    for flag in ("--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands"):
        assert flag in image
    assert cmd_flag(image, "--input-format") == "stream-json"
    assert cmd_flag(image, "--output-format") == "stream-json" and "--verbose" in image
    assert "--allowedTools" not in image and "--add-dir" not in image  # no file access for the model
    assert [a for a in image if a not in text] == [
        "stream-json",
        "--input-format",
        "stream-json",
        "--verbose",
    ]


def cmd_flag(cmd, flag):
    return cmd[cmd.index(flag) + 1]


def test_image_message_is_one_json_line_with_a_base64_image_block(tmp_path):
    from invoice2iso.extract.claude_cli import image_message

    jpg = tmp_path / "x.jpg"
    jpg.write_bytes(b"\xff\xd8\xff\xe0fake")
    line = image_message(jpg)
    assert "\n" not in line.strip()
    message = json.loads(line)["message"]
    block, text = message["content"]
    assert block["type"] == "image" and block["source"]["media_type"] == "image/jpeg"
    assert base64.b64decode(block["source"]["data"]) == jpg.read_bytes()
    assert "image" in text["text"] and "Invoice text" not in text["text"]


def test_extract_image_records_track_input_hash_and_usage(tmp_path):
    jpg = tmp_path / "inv-x.jpg"
    jpg.write_bytes(b"\xff\xd8\xff\xe0fake")
    runner = FakeStreamRunner()
    backend = ClaudeCliBackend(exe="claude", runner=runner)
    result = backend.extract_image(jpg, "inv-x", "scan")
    assert result.as_dict() == FIELDS_OUT
    rec = backend.last_record
    assert (rec["track"], rec["input"], rec["model"]) == ("scan", "image", "claude-haiku-5-5")
    assert rec["input_sha256"] == hashlib.sha256(jpg.read_bytes()).hexdigest()
    assert rec["usage"]["output_tokens"] == 700 and rec["duration_ms"] == 4000
    assert not {"session_id", "uuid", "credential_expires_at"} & set(rec)
    call = runner.calls[0]
    assert call["system"] == SYSTEM  # the same system prompt as the text track
    assert (
        not call["cwd"].exists() and call["cwd"] != jpg.parent
    )  # empty temp folder, image not copied into it


def test_extract_image_with_an_error_result_scores_empty(tmp_path):
    jpg = tmp_path / "inv-x.jpg"
    jpg.write_bytes(b"x")
    stream = json.dumps({**ENVELOPE, "type": "result", "is_error": True}) + "\n"
    backend = ClaudeCliBackend(exe="claude", runner=FakeStreamRunner(stream))
    assert backend.extract_image(jpg, "inv-x", "photo").as_dict() == dict.fromkeys(FIELDS)
    assert backend.last_record["ok"] is False


def test_extract_image_without_a_result_line_raises(tmp_path):
    jpg = tmp_path / "inv-x.jpg"
    jpg.write_bytes(b"x")
    backend = ClaudeCliBackend(exe="claude", runner=FakeStreamRunner("", returncode=1))
    with pytest.raises(RuntimeError, match="boom"):
        backend.extract_image(jpg, "inv-x", "scan")


def test_record_images_writes_once_and_replays_from_the_track_folder(tmp_path):
    specs = synth.make_specs(n=2, seed=11)
    labels = [s.label() for s in specs]
    images = tmp_path / "eval-scan"
    images.mkdir()
    for label in labels:
        (images / f"{label['id']}.jpg").write_bytes(b"jpg " + label["id"].encode())
    runner = FakeStreamRunner()
    backend = ClaudeCliBackend(exe="claude", runner=runner)
    base = tmp_path / "rec"
    written = recorded.record_images(backend, images, labels, "scan", base=base, progress=lambda _: None)
    assert len(written) == 2
    assert recorded.record_images(backend, images, labels, "scan", base=base, progress=lambda _: None) == []
    assert len(runner.calls) == 2
    assert (
        base / "claude-cli" / "claude-haiku-5-5" / "v1" / "eval-scan" / f"{labels[0]['id']}.json"
    ).exists()
    predictions, _ = recorded.replay("claude-cli", images, labels, base=base)
    assert predictions[labels[0]["id"]].as_dict() == FIELDS_OUT
