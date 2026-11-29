"""Record LLM outputs once, commit them, and replay them so anyone can rerun the eval offline.

Layout: recorded/<backend>/<model>/<prompt version>/<corpus>/<invoice id>.json
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from invoice2iso.extract.prices import record_price
from invoice2iso.extract.prompt import PROMPT_VERSION
from invoice2iso.fields import Extraction

RECORDED = Path(__file__).resolve().parents[3] / "recorded"
TWO_READS = "claude-cli-2reads"  # a whole-page read and a strips read of one image, merged
DEFAULT_MODELS = {
    "claude-cli": "claude-haiku-5-5",
    "anthropic": "claude-haiku-5-5",
    TWO_READS: "claude-haiku-5-5",
}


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


def extraction_from_record(rec: dict) -> Extraction:
    """What a recording says: empty when the call failed, with any fields the two reads left disagreed."""
    if not rec["ok"]:
        return Extraction()
    return Extraction.from_dict({**rec["fields"], "disagreed": rec.get("disagreed") or ()})


_USAGE_KEYS = (
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "output_tokens",
    "thinking_tokens",
)


def _read_summary(rec: dict) -> dict:
    return {
        "ok": rec["ok"],
        "stop_reason": rec["stop_reason"],
        "fields": rec["fields"],
        "usage": rec["usage"],
        "cost_usd_list_price": rec["cost_usd_list_price"],
        "duration_ms": rec["duration_ms"],
    }


def merged_record(first: dict, second: dict, config) -> dict:
    """One record for two reads of the same image: both reads, the merge decision per field, summed cost."""
    from invoice2iso.extract import merge

    both_ok = first["ok"] and second["ok"]
    fields = decisions = None
    flagged: list[str] = []
    if both_ok:
        fields, decisions = merge.merge_reads(first["fields"], second["fields"])
        flagged = merge.disagreed(decisions)
    costs = [first["cost_usd_list_price"], second["cost_usd_list_price"]]
    return {
        "id": first["id"],
        "backend": TWO_READS,
        "model": first["model"],
        "effort": first["effort"],
        "prompt_version": first["prompt_version"],
        "ok": both_ok,
        "stop_reason": second["stop_reason"],
        "fields": fields,
        "disagreed": flagged,
        "merge": decisions,
        "reads": [_read_summary(first), _read_summary(second)],
        "strips": config.as_dict(),
        "usage": {k: first["usage"][k] + second["usage"][k] for k in _USAGE_KEYS},
        "cost_usd_list_price": None if None in costs else sum(costs),
        "duration_ms": (first["duration_ms"] or 0) + (second["duration_ms"] or 0),
        "track": first["track"],
        "input": "image+strips",
        "input_sha256": first["input_sha256"],
    }


def record_two_reads(
    backend_obj,
    images: Path,
    labels: list[dict],
    track: str,
    config,
    base: Path = RECORDED,
    progress: Callable[[str], None] = print,
    limit: int | None = None,
    first_base: Path | None = None,
) -> list[dict]:
    """Read 1 is the whole-page recording already on disk (never paid for twice); read 2 is the strips.

    Resumable: an invoice with a merged recording is skipped; a crash in read 2 leaves nothing behind.
    """
    first_dir = folder("claude-cli", backend_obj.model, images, first_base or base)
    out = folder(TWO_READS, backend_obj.model, images, base)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for label in labels:
        target = out / f"{label['id']}.json"
        if target.exists():
            continue
        if limit is not None and len(written) >= limit:
            break
        first_path = first_dir / f"{label['id']}.json"
        if not first_path.exists():
            raise FileNotFoundError(f"read 1 first: no whole-page recording at {first_path}")
        first = json.loads(first_path.read_text(encoding="utf-8"))
        backend_obj.extract_strips(images / f"{label['id']}.jpg", label["id"], track, config)
        rec = merged_record(first, backend_obj.last_record, config)
        target.write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        written.append(rec)
        held = f", disagreed on {', '.join(rec['disagreed'])}" if rec["disagreed"] else ""
        progress(f"{label['id']}: {'ok' if rec['ok'] else 'FAILED'}{held}")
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
        label["id"]: extraction_from_record(records[label["id"]])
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
    return extraction_from_record(rec)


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
