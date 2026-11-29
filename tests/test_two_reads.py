import io
import json
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("PIL")

from PIL import Image

from invoice2iso import cli
from invoice2iso.evaluate import DISAGREED, TrackRun, render_photo_comparison, score
from invoice2iso.extract import recorded, runlock
from invoice2iso.extract.claude_cli import ClaudeCliBackend, strips_message
from invoice2iso.extract.prices import list_price
from invoice2iso.extract.prompt import SYSTEM
from invoice2iso.fields import Extraction
from invoice2iso.generate import synth
from invoice2iso.generate.strips import StripConfig

GOOD = {
    "creditor_name": "Velora Logistics GmbH",
    "iban": "DE89370400440532013000",
    "bic": "COBADEFFXXX",
    "amount": "1234.50",
    "currency": "EUR",
    "due_date": "2026-03-15",
    "reference": "RF18539007547034",
}


def envelope(fields, out=700):
    return {
        "type": "result",
        "is_error": False,
        "stop_reason": "end_turn",
        "structured_output": fields,
        "usage": {"input_tokens": 2, "cache_creation_input_tokens": 3000, "output_tokens": out},
        "modelUsage": {"claude-haiku-5-5": {}},
        "total_cost_usd": 0.001,
        "duration_ms": 4000,
    }


class Runner:
    def __init__(self, fields):
        self.fields, self.calls = fields, []

    def __call__(self, cmd, stdin, cwd):
        system = Path(cmd[cmd.index("--system-prompt-file") + 1]).read_text("utf-8")
        self.calls.append({"cmd": cmd, "stdin": stdin, "system": system})
        return subprocess.CompletedProcess(cmd, 0, json.dumps(envelope(self.fields)) + "\n", "")


def jpeg(path):
    buf = io.BytesIO()
    Image.new("RGB", (120, 600), (250, 250, 250)).save(buf, format="JPEG")
    path.write_bytes(buf.getvalue())


def first_read(fields, id_):
    return {
        "id": id_,
        "backend": "claude-cli",
        "model": "claude-haiku-5-5",
        "effort": "medium",
        "prompt_version": "v1",
        "ok": True,
        "stop_reason": "end_turn",
        "fields": fields,
        "usage": {
            "input_tokens": 2,
            "cache_creation_input_tokens": 2000,
            "cache_read_input_tokens": 0,
            "output_tokens": 600,
            "thinking_tokens": 0,
        },
        "cost_usd_list_price": 0.002,
        "duration_ms": 3000,
        "track": "photo",
        "input": "image",
        "input_sha256": "abc",
    }


def test_strips_message_has_one_image_block_per_strip_in_order_then_the_text():
    line = strips_message([b"one", b"two", b"three"])
    assert "\n" not in line.strip()
    content = json.loads(line)["message"]["content"]
    assert [c["type"] for c in content] == ["image", "image", "image", "text"]
    assert "3 attached images" in content[-1]["text"] and "top to bottom" in content[-1]["text"]


def test_the_second_read_uses_the_same_system_prompt_and_isolation_and_records_the_strips(tmp_path):
    image = tmp_path / "inv-001.jpg"
    jpeg(image)
    runner = Runner(GOOD)
    backend = ClaudeCliBackend(exe="claude", runner=runner)
    result = backend.extract_strips(image, "inv-001", "photo", StripConfig(3, 0.1, 2.0))
    assert result.as_dict() == GOOD
    call = runner.calls[0]
    assert call["system"] == SYSTEM
    assert "--tools" in call["cmd"] and "--no-session-persistence" in call["cmd"]
    assert call["stdin"].count('"type": "image"') == 3
    rec = backend.last_record
    assert rec["input"] == "image-strips" and rec["strips"] == {"count": 3, "overlap": 0.1, "scale": 2.0}


def test_two_reads_are_recorded_merged_and_replayed(tmp_path):
    labels = [s.label() for s in synth.make_specs(n=2, seed=11)]
    images = tmp_path / "eval-photo"
    images.mkdir()
    base = tmp_path / "rec"
    one = base / "claude-cli" / "claude-haiku-5-5" / "v1" / "eval-photo"
    one.mkdir(parents=True)
    wrong = {**GOOD, "iban": "DE89370400440532013001", "amount": "12.34.5"}
    for label, fields in zip(labels, (wrong, GOOD), strict=True):
        jpeg(images / f"{label['id']}.jpg")
        text = json.dumps(first_read(fields, label["id"]))
        (one / f"{label['id']}.json").write_text(text, encoding="utf-8")
    runner = Runner(GOOD)
    backend = ClaudeCliBackend(exe="claude", runner=runner)
    config = StripConfig()
    kwargs = {"base": base, "progress": lambda _: None}
    written = recorded.record_two_reads(backend, images, labels, "photo", config, **kwargs)
    assert len(written) == 2
    again = recorded.record_two_reads(backend, images, labels, "photo", config, **kwargs)
    assert again == [] and len(runner.calls) == 2  # a merged recording is never paid for twice

    rec = written[0]
    assert rec["merge"]["iban"] == "read2" and rec["merge"]["amount"] == "read2"
    assert rec["disagreed"] == [] and rec["fields"] == GOOD
    assert [r["fields"]["amount"] for r in rec["reads"]] == ["12.34.5", "1234.50"]
    assert rec["usage"]["output_tokens"] == 600 + 700 and rec["duration_ms"] == 7000
    assert rec["input_sha256"] == "abc" and rec["strips"] == config.as_dict()

    predictions, title = recorded.replay("claude-cli-2reads", images, labels, base=base)
    assert title == "claude-cli-2reads (claude-haiku-5-5)"
    assert predictions[labels[0]["id"]].disagreed == ()


def test_a_field_both_reads_get_wrong_in_different_ways_is_held_after_replay(tmp_path):
    labels = [s.label() for s in synth.make_specs(n=1, seed=11)]
    images = tmp_path / "eval-photo"
    images.mkdir()
    base = tmp_path / "rec"
    one = base / "claude-cli" / "claude-haiku-5-5" / "v1" / "eval-photo"
    one.mkdir(parents=True)
    id_ = labels[0]["id"]
    jpeg(images / f"{id_}.jpg")
    (one / f"{id_}.json").write_text(
        json.dumps(first_read({**GOOD, "amount": "20716.63"}, id_)), encoding="utf-8"
    )
    backend = ClaudeCliBackend(exe="claude", runner=Runner({**GOOD, "amount": "20715.63"}))
    recorded.record_two_reads(
        backend, images, labels, "photo", StripConfig(), base=base, progress=lambda _: None
    )
    predictions, _ = recorded.replay("claude-cli-2reads", images, labels, base=base)
    got = predictions[id_]
    assert got.disagreed == ("amount",) and got.amount is None
    assert "disagreed" not in got.as_dict()


def test_a_second_read_cannot_run_without_the_first(tmp_path):
    labels = [s.label() for s in synth.make_specs(n=1, seed=11)]
    images = tmp_path / "eval-photo"
    images.mkdir()
    jpeg(images / f"{labels[0]['id']}.jpg")
    backend = ClaudeCliBackend(exe="claude", runner=Runner(GOOD))
    with pytest.raises(FileNotFoundError, match="read 1 first"):
        recorded.record_two_reads(backend, images, labels, "photo", StripConfig(), base=tmp_path / "rec")


def test_a_disagreed_field_is_never_scored_right_even_when_the_label_is_empty():
    label = {"id": "a", "tags": [], "pay": True, "fields": {**GOOD, "bic": None}}
    held = Extraction.from_dict({**GOOD, "bic": None, "disagreed": ["bic"]})
    result = score("x", [label], {"a": held})
    assert result.all_fields == 0 and result.correct["bic"] == 0
    assert result.misses == [("a", "bic", None, DISAGREED)]


def test_sonnet_has_a_list_price_and_its_own_cache_read_rate():
    assert list_price("claude-sonnet-5-5", 1_000_000, 100_000) == pytest.approx(2.0 + 1.0)
    assert list_price("claude-sonnet-5-5", 0, 0, 0, 1_000_000) == pytest.approx(0.10)
    assert list_price("claude-haiku-5-5", 0, 0, 0, 1_000_000) == pytest.approx(0.05)  # unchanged


def test_the_comparison_table_has_a_row_per_configuration(tmp_path):
    labels = [s.label() for s in synth.make_specs(n=2, seed=11)]
    preds = {label["id"]: Extraction.from_dict(label["fields"]) for label in labels}
    run = TrackRun("claude-cli", "photo", "Haiku, one read", score("claude-cli", labels, preds), preds)
    table = render_photo_comparison(tmp_path / "holdout", labels, [("Haiku, one read", run)])
    assert table.splitlines()[0].startswith("| Photo read by | All 7 right (95% range)")
    assert "| Haiku, one read | 2/2 (34-100%) |" in table


def test_record_refuses_to_start_while_another_run_holds_the_lock(tmp_path, monkeypatch, capsys):
    def busy(*_):
        raise runlock.AlreadyRunning("another recording run holds the lock (pid 1)")

    monkeypatch.setattr(runlock, "recording_lock", busy)
    corpus = tmp_path / "holdout"
    corpus.mkdir()
    (corpus / "labels.jsonl").write_text("", encoding="utf-8")
    argv = ["record", "--corpus", str(corpus), "--track", "photo", "--reads", "2"]
    assert cli.main(argv) == 3
    assert "holds the lock" in capsys.readouterr().out


def test_the_recorded_model_is_the_one_asked_for_even_when_a_helper_model_is_listed_first():
    from invoice2iso.extract.claude_cli import record_from_envelope

    env = envelope(GOOD)
    env["modelUsage"] = {"claude-haiku-5-5": {}, "claude-sonnet-5-5": {}}
    assert record_from_envelope(env, "a", "claude-sonnet-5-5", "medium")["model"] == "claude-sonnet-5-5"
    assert record_from_envelope(env, "a", "claude-haiku-5-5", "medium")["model"] == "claude-haiku-5-5"
