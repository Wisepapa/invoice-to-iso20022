"""LLM backend through the Claude Code CLI in print mode (`claude -p`), billed to a Claude subscription.

Each call runs with no tools, no MCP servers, no settings files and no session saved, from an empty
working folder, so the model sees only the system prompt and the invoice (its text, or its image).
The structured output is checked against the same JSON schema the API backend uses.

An image goes in on stdin as one stream-json user message with a base64 image block
(`--input-format stream-json`); the model gets no file tool and the image is never copied to disk.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from invoice2iso.extract.prompt import (
    PROMPT_VERSION,
    SCHEMA,
    SYSTEM,
    image_user_message,
    parse_fields,
    strips_user_message,
    user_message,
)
from invoice2iso.fields import Extraction
from invoice2iso.pdftext import Document

DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_EFFORT = "medium"

Runner = Callable[[list[str], str, Path], subprocess.CompletedProcess]


def find_cli() -> str:
    """The claude executable. On Windows the npm .cmd shim mangles quoted JSON, so use the real .exe."""
    explicit = os.environ.get("CLAUDE_CLI")
    if explicit:
        return explicit
    found = shutil.which("claude")
    if not found:
        raise FileNotFoundError("claude CLI not found on PATH; set CLAUDE_CLI to its path")
    if found.lower().endswith((".cmd", ".ps1")):
        exe = Path(found).parent / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
        if exe.exists():
            return str(exe)
    return found


def command(exe: str, model: str, effort: str, system_file: Path, image: bool = False) -> list[str]:
    """The isolated `claude -p` call; an image goes in as a stream-json message and comes back as one."""
    cmd = [
        exe,
        "-p",
        "--model",
        model,
        "--effort",
        effort,
        "--output-format",
        "stream-json" if image else "json",
        "--system-prompt-file",
        str(system_file),
        "--json-schema",
        json.dumps(SCHEMA),
        "--tools",
        "",
        "--strict-mcp-config",
        "--setting-sources",
        "",
        "--disable-slash-commands",
        "--no-session-persistence",
    ]
    if image:
        cmd += ["--input-format", "stream-json", "--verbose"]
    return cmd


def image_message(path: Path) -> str:
    """One stream-json user message: the image as a base64 block, then one line of text."""
    data = base64.b64encode(Path(path).read_bytes()).decode("ascii")
    media = "image/png" if str(path).lower().endswith(".png") else "image/jpeg"
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": media, "data": data}},
        {"type": "text", "text": image_user_message()},
    ]
    return json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n"


def strips_message(strips: list[bytes]) -> str:
    """One stream-json user message: each strip as a base64 image block, in page order, then one line."""
    content = [
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": base64.b64encode(s).decode("ascii"),
            },
        }
        for s in strips
    ]
    content.append({"type": "text", "text": strips_user_message(len(strips))})
    return json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n"


def result_envelope(stdout: str) -> dict | None:
    """The last `result` event of a stream-json run, or None when the run printed none."""
    for line in reversed(stdout.splitlines()):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            return event
    return None


def _run(cmd: list[str], stdin: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd, input=stdin, capture_output=True, text=True, encoding="utf-8", cwd=cwd, timeout=300, check=False
    )


def record_from_envelope(
    envelope: dict, doc_id: str, model: str, effort: str, extra: dict | None = None
) -> dict:
    """Keep what the eval and the cost table need. Session ids, uuids and account fields are dropped."""
    usage = envelope.get("usage") or {}
    per_model = envelope.get("modelUsage") or {}
    return {
        "id": doc_id,
        "backend": "claude-cli",
        "model": model
        if model in per_model
        else next(iter(per_model), model),  # a helper model may list first
        "effort": effort,
        "prompt_version": PROMPT_VERSION,
        "ok": not envelope.get("is_error") and isinstance(envelope.get("structured_output"), dict),
        "stop_reason": envelope.get("stop_reason"),
        "fields": envelope.get("structured_output"),
        "usage": {
            "input_tokens": usage.get("input_tokens", 0),
            "cache_creation_input_tokens": usage.get("cache_creation_input_tokens", 0),
            "cache_read_input_tokens": usage.get("cache_read_input_tokens", 0),
            "output_tokens": usage.get("output_tokens", 0),
            "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens", 0),
        },
        "cost_usd_list_price": envelope.get("total_cost_usd"),
        "duration_ms": envelope.get("duration_ms"),
        **(extra or {}),
    }


class ClaudeCliBackend:
    name = "claude-cli"

    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        effort: str = DEFAULT_EFFORT,
        exe: str | None = None,
        runner: Runner = _run,
    ):
        self.model, self.effort = model, effort
        self.exe = exe
        self.runner = runner
        self.last_record: dict | None = None

    def extract(self, doc: Document, doc_id: str = "") -> Extraction:
        with tempfile.TemporaryDirectory(prefix="invoice2iso-") as folder:
            work = Path(folder)
            system_file = work / "system.txt"
            system_file.write_text(SYSTEM, encoding="utf-8")
            cmd = command(self.exe or find_cli(), self.model, self.effort, system_file)
            done = self.runner(cmd, user_message(doc.text), work)
        if done.returncode != 0 and not done.stdout.strip():
            raise RuntimeError(f"claude -p failed ({done.returncode}): {done.stderr.strip()[:300]}")
        envelope = json.loads(done.stdout)
        self.last_record = record_from_envelope(envelope, doc_id, self.model, self.effort)
        fields = self.last_record["fields"]
        return parse_fields(fields) if self.last_record["ok"] else Extraction()

    def extract_image(self, image: Path, doc_id: str, track: str) -> Extraction:
        """Read the invoice from a degraded image. The record says which track and which exact file."""
        with tempfile.TemporaryDirectory(prefix="invoice2iso-") as folder:
            work = Path(folder)
            system_file = work / "system.txt"
            system_file.write_text(SYSTEM, encoding="utf-8")
            cmd = command(self.exe or find_cli(), self.model, self.effort, system_file, image=True)
            done = self.runner(cmd, image_message(image), work)
        envelope = result_envelope(done.stdout)
        if envelope is None:
            raise RuntimeError(f"claude -p failed ({done.returncode}): {done.stderr.strip()[:300]}")
        extra = {
            "track": track,
            "input": "image",
            "input_sha256": hashlib.sha256(Path(image).read_bytes()).hexdigest(),
        }
        self.last_record = record_from_envelope(envelope, doc_id, self.model, self.effort, extra)
        fields = self.last_record["fields"]
        return parse_fields(fields) if self.last_record["ok"] else Extraction()

    def extract_strips(self, image: Path, doc_id: str, track: str, config) -> Extraction:
        """The second read: the same image cut into enlarged, overlapping strips, sent in one message."""
        from invoice2iso.generate.strips import make_strips

        data = Path(image).read_bytes()
        with tempfile.TemporaryDirectory(prefix="invoice2iso-") as folder:
            work = Path(folder)
            system_file = work / "system.txt"
            system_file.write_text(SYSTEM, encoding="utf-8")
            cmd = command(self.exe or find_cli(), self.model, self.effort, system_file, image=True)
            done = self.runner(cmd, strips_message(make_strips(data, config)), work)
        envelope = result_envelope(done.stdout)
        if envelope is None:
            raise RuntimeError(f"claude -p failed ({done.returncode}): {done.stderr.strip()[:300]}")
        extra = {
            "track": track,
            "input": "image-strips",
            "input_sha256": hashlib.sha256(data).hexdigest(),
            "strips": config.as_dict(),
        }
        self.last_record = record_from_envelope(envelope, doc_id, self.model, self.effort, extra)
        fields = self.last_record["fields"]
        return parse_fields(fields) if self.last_record["ok"] else Extraction()
