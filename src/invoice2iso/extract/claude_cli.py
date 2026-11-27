"""LLM backend through the Claude Code CLI in print mode (`claude -p`), billed to a Claude subscription.

Each call runs with no tools, no MCP servers, no settings files and no session saved, from an empty
working folder, so the model sees only the system prompt and the invoice text. The structured
output is checked against the same JSON schema the API backend uses.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from invoice2iso.extract.prompt import PROMPT_VERSION, SCHEMA, SYSTEM, parse_fields, user_message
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


def command(exe: str, model: str, effort: str, system_file: Path) -> list[str]:
    return [
        exe,
        "-p",
        "--model",
        model,
        "--effort",
        effort,
        "--output-format",
        "json",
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


def _run(cmd: list[str], stdin: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd, input=stdin, capture_output=True, text=True, encoding="utf-8", cwd=cwd, timeout=300, check=False
    )


def record_from_envelope(envelope: dict, doc_id: str, model: str, effort: str) -> dict:
    """Keep what the eval and the cost table need. Session ids, uuids and account fields are dropped."""
    usage = envelope.get("usage") or {}
    per_model = envelope.get("modelUsage") or {}
    return {
        "id": doc_id,
        "backend": "claude-cli",
        "model": next(iter(per_model), model),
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
