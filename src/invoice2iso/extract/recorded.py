"""Record LLM outputs once, commit them, and replay them so anyone can rerun the eval offline.

Layout: recorded/<backend>/<model>/<prompt version>/<corpus>/<invoice id>.json
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from invoice2iso.extract.prices import record_price
from invoice2iso.extract.prompt import PROMPT_VERSION, parse_fields
from invoice2iso.fields import Extraction

RECORDED = Path(__file__).resolve().parents[3] / "recorded"
DEFAULT_MODELS = {"claude-cli": "claude-haiku-5-5", "anthropic": "claude-haiku-5-5"}


def split_name(backend_name: str) -> tuple[str, str]:
    """'claude-cli' or 'claude-cli:claude-sonnet-5-5' -> (backend, model)."""
    backend, _, model = backend_name.partition(":")
    return backend, model or DEFAULT_MODELS.get(backend, "")


def folder(
    backend: str, model: str, corpus: Path, base: Path = RECORDED, version: str = PROMPT_VERSION
) -> Path:
    return base / backend / model / version / corpus.name


def record(
    backend_obj,
    corpus: Path,
    labels: list[dict],
    base: Path = RECORDED,
    progress: Callable[[str], None] = print,
) -> list[dict]:
    """Run the backend on every invoice not yet recorded; returns the records written this call."""
    from invoice2iso.pdftext import read_pdf

    out = folder(backend_obj.name, backend_obj.model, corpus, base)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for label in labels:
        target = out / f"{label['id']}.json"
        if target.exists():
            continue
        backend_obj.extract(read_pdf(corpus / label["file"]), label["id"])
        rec = backend_obj.last_record
        target.write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        written.append(rec)
        progress(f"{label['id']}: {'ok' if rec['ok'] else 'FAILED'} {rec['usage']['output_tokens']} out")
    return written


def record_images(
    backend_obj,
    images: Path,
    labels: list[dict],
    track: str,
    base: Path = RECORDED,
    progress: Callable[[str], None] = print,
    limit: int | None = None,
) -> list[dict]:
    """Like record(), for a folder of <id>.jpg images. Resumable: an id already on disk is skipped."""
    out = folder(backend_obj.name, backend_obj.model, images, base)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for label in labels:
        target = out / f"{label['id']}.json"
        if target.exists():
            continue
        if limit is not None and len(written) >= limit:
            break
        backend_obj.extract_image(images / f"{label['id']}.jpg", label["id"], track)
        rec = backend_obj.last_record
        target.write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        written.append(rec)
        progress(f"{label['id']}: {'ok' if rec['ok'] else 'FAILED'} {rec['usage']['output_tokens']} out")
    return written


def load(backend_name: str, corpus: Path, base: Path = RECORDED) -> list[dict]:
    backend, model = split_name(backend_name)
    path = folder(backend, model, corpus, base)
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(path.glob("*.json"))]


def replay(
    backend_name: str, corpus: Path, labels: list[dict], base: Path = RECORDED
) -> tuple[dict[str, Extraction], str]:
    backend, model = split_name(backend_name)
    records = {rec["id"]: rec for rec in load(backend_name, corpus, base)}
    predictions = {
        label["id"]: parse_fields(records[label["id"]]["fields"])
        if records[label["id"]]["ok"]
        else Extraction()
        for label in labels
        if label["id"] in records
    }
    return predictions, f"{backend} ({model})"


class NotRecorded(LookupError):
    pass


def lookup(backend_name: str, pdf: Path, base: Path = RECORDED) -> Extraction:
    """The recorded output for one invoice: its folder name is the corpus, its file stem the invoice id."""
    path = folder(*split_name(backend_name), Path(pdf).parent, base) / f"{Path(pdf).stem}.json"
    if not path.exists():
        raise NotRecorded(f"no recorded {backend_name} output for {Path(pdf).stem} (looked in {path.parent})")
    rec = json.loads(path.read_text(encoding="utf-8"))
    return parse_fields(rec["fields"]) if rec["ok"] else Extraction()


def cost_line(records: list[dict]) -> str:
    """One line for the results: tokens and list-price dollars per invoice."""
    if not records:
        return ""
    n = len(records)
    tokens_in = sum(
        r["usage"]["input_tokens"]
        + r["usage"]["cache_creation_input_tokens"]
        + r["usage"]["cache_read_input_tokens"]
        for r in records
    )
    tokens_out = sum(r["usage"]["output_tokens"] for r in records)
    prices = [record_price(r) for r in records]
    dollars = "no list price for this model" if None in prices else f"${sum(prices):.3f} at list price in all"
    seconds = sum(r.get("duration_ms") or 0 for r in records) / 1000
    return (
        f"{records[0]['model']}: {n} invoices, {tokens_in / n:,.0f} input + {tokens_out / n:,.0f} "
        f"output tokens per invoice, {dollars}, {seconds / n:.1f} s per invoice"
    )
