"""Score extraction backends field by field against the labels, write the table, gate regressions.

A field is right when the normalised prediction equals the normalised label. Normalising only
forgives printing differences (spaces in an IBAN, an 8-character BIC, case), never a wrong value.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from invoice2iso import iban
from invoice2iso.fields import FIELDS, Extraction

FIELD_NAMES = {
    "creditor_name": "Creditor name",
    "iban": "IBAN",
    "bic": "BIC",
    "amount": "Amount",
    "currency": "Currency",
    "due_date": "Due date",
    "reference": "Remittance reference",
}


def _bic(value: str) -> str:
    value = value.strip().upper()
    return value + "XXX" if len(value) == 8 else value


_NORMALISE: dict[str, Callable[[str], object]] = {
    "creditor_name": lambda v: " ".join(unicodedata.normalize("NFKC", v).casefold().split()),
    "iban": iban.compact,
    "bic": _bic,
    "amount": lambda v: Decimal(v).quantize(Decimal("0.01")),
    "currency": lambda v: v.strip().upper(),
    "due_date": lambda v: v.strip(),
    "reference": lambda v: re.sub(r"\s+", "", unicodedata.normalize("NFKC", v)).casefold(),
}


def same(name: str, expected: str | None, predicted: str | None) -> bool:
    if expected is None or predicted is None:
        return expected is None and predicted is None
    try:
        return _NORMALISE[name](expected) == _NORMALISE[name](predicted)
    except (ArithmeticError, ValueError):
        return False


@dataclass
class Score:
    backend: str
    n: int
    correct: dict[str, int]
    all_fields: int
    decisions: int
    by_tag: dict[str, tuple[int, int]]
    misses: list[tuple[str, str, str | None, str | None]] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "backend": self.backend,
            "n": self.n,
            "correct": self.correct,
            "all_fields": self.all_fields,
            "decisions": self.decisions,
            "by_tag": {tag: list(v) for tag, v in self.by_tag.items()},
            "missing": self.missing,
            "misses": [
                dict(zip(("id", "field", "expected", "predicted"), m, strict=True)) for m in self.misses
            ],
        }


def score(backend: str, labels: list[dict], predictions: dict[str, Extraction]) -> Score:
    correct = dict.fromkeys(FIELDS, 0)
    all_fields = decisions = 0
    tag_counts: dict[str, list[int]] = {}
    misses, missing = [], []
    for label in labels:
        predicted = predictions.get(label["id"])
        if predicted is None:
            missing.append(label["id"])
            predicted = Extraction()
        values = predicted.as_dict()
        doc_ok = True
        for name in FIELDS:
            if same(name, label["fields"][name], values[name]):
                correct[name] += 1
            else:
                doc_ok = False
                if label["id"] not in missing:
                    misses.append((label["id"], name, label["fields"][name], values[name]))
        all_fields += doc_ok
        decisions += (
            (values["currency"] or "").upper() == "EUR"
            if label["pay"]
            else ((values["currency"] or "").upper() not in ("", "EUR"))
        )
        for tag in label["tags"]:
            counts = tag_counts.setdefault(tag, [0, 0])
            counts[0] += doc_ok
            counts[1] += 1
    by_tag = {tag: (ok, n) for tag, (ok, n) in sorted(tag_counts.items())}
    return Score(backend, len(labels), correct, all_fields, decisions, by_tag, misses, missing)


def gate_failures(baseline: dict, current: dict) -> list[str]:
    failures = []
    for backend, fields_now in current.items():
        for name, value in fields_now.items():
            floor = baseline.get(backend, {}).get(name)
            if floor is not None and value < floor:
                failures.append(f"{backend} {name}: {value} < baseline {floor}")
    return failures


def _cell(ok: int, n: int) -> str:
    return f"{ok}/{n} ({100 * ok / n:.0f}%)" if n else "-"


def render_table(scores: list[Score], titles: dict[str, str]) -> str:
    heads = [titles.get(s.backend, s.backend) for s in scores]
    lines = ["| Field | " + " | ".join(heads) + " |", "|---|" + "---|" * len(scores)]
    for name in FIELDS:
        lines.append(
            f"| {FIELD_NAMES[name]} | " + " | ".join(_cell(s.correct[name], s.n) for s in scores) + " |"
        )
    lines.append(
        "| **All 7 fields right** | " + " | ".join(f"**{_cell(s.all_fields, s.n)}**" for s in scores) + " |"
    )
    lines.append(
        "| Pay or refuse (euro only) | " + " | ".join(_cell(s.decisions, s.n) for s in scores) + " |"
    )
    return "\n".join(lines)


UNSEEN = "unseen_layout"


def render_split(
    predictions: dict[str, dict[str, Extraction]], labels: list[dict], titles: dict[str, str]
) -> str | None:
    """Field scores on the layouts the rules and the prompt were written on v layouts written later."""
    unseen = [label for label in labels if UNSEEN in label["tags"]]
    seen = [label for label in labels if UNSEEN not in label["tags"]]
    if not unseen:
        return None
    columns = []
    for backend, predicted in predictions.items():
        title = titles.get(backend, backend)
        columns.append((f"{title}: seen layouts ({len(seen)})", score(backend, seen, predicted)))
        columns.append((f"{title}: unseen layouts ({len(unseen)})", score(backend, unseen, predicted)))
    lines = ["| Field | " + " | ".join(head for head, _ in columns) + " |", "|---|" + "---|" * len(columns)]
    for name in FIELDS:
        cells = " | ".join(_cell(part.correct[name], part.n) for _, part in columns)
        lines.append(f"| {FIELD_NAMES[name]} | {cells} |")
    cells = " | ".join(f"**{_cell(part.all_fields, part.n)}**" for _, part in columns)
    lines.append(f"| **All 7 fields right** | {cells} |")
    return "\n".join(lines)


def render_tags(scores: list[Score], titles: dict[str, str]) -> str:
    heads = [titles.get(s.backend, s.backend) for s in scores]
    lines = ["| Hard case (invoices) | " + " | ".join(heads) + " |", "|---|" + "---|" * len(scores)]
    tags = sorted({tag for s in scores for tag in s.by_tag})
    for tag in tags:
        n = next(s.by_tag[tag][1] for s in scores if tag in s.by_tag)
        row = [f"{s.by_tag[tag][0]}/{n}" if tag in s.by_tag else "-" for s in scores]
        lines.append(f"| `{tag}` ({n}) | " + " | ".join(row) + " |")
    return "\n".join(lines)


def predictions_for(backend_name: str, corpus: Path, labels: list[dict]) -> tuple[dict[str, Extraction], str]:
    """Run or replay one backend over the corpus. Returns predictions and the column title."""
    from invoice2iso.extract import get_backend
    from invoice2iso.pdftext import read_pdf

    if backend_name == "rules":
        backend = get_backend("rules")
        return {
            label["id"]: backend.extract(read_pdf(corpus / label["file"]), label["id"]) for label in labels
        }, "rules"
    from invoice2iso.extract.recorded import replay

    return replay(backend_name, corpus, labels)


def run_eval(corpus: Path, backends: list[str], out_dir: Path, gate: bool, update_baseline: bool) -> int:
    from invoice2iso.generate.corpus import read_labels

    labels = read_labels(corpus)
    scores, titles, all_predictions = [], {}, {}
    for name in backends:
        predictions, title = predictions_for(name, corpus, labels)
        if not predictions:
            print(f"{name}: no recorded outputs for this corpus, skipped")
            continue
        scores.append(score(name, labels, predictions))
        titles[name], all_predictions[name] = title, predictions
    if not scores:
        return 1
    split = render_split(all_predictions, labels, titles)
    body = "\n\n".join(
        part for part in (render_table(scores, titles), split, render_tags(scores, titles)) if part
    )
    print(body)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.md").write_text(
        f"# Extraction eval: {len(labels)} synthetic invoices ({corpus.name} set)\n\n{body}\n",
        encoding="utf-8",
    )
    (out_dir / "results.json").write_text(
        json.dumps(
            {"corpus": corpus.name, "titles": titles, "scores": [s.as_dict() for s in scores]},
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    current = {s.backend: s.correct for s in scores}
    baseline_path = out_dir / "baseline.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8")) if baseline_path.exists() else {}
    failures = gate_failures(baseline, current)
    for failure in failures:
        print(f"GATE FAIL {failure}")
    if update_baseline and not failures:
        baseline_path.write_text(json.dumps({**baseline, **current}, indent=1) + "\n", encoding="utf-8")
        print(f"baseline written: {baseline_path}")
    if gate:
        print("GATE PASS" if not failures else "GATE FAIL")
    return 1 if (gate and failures) else 0
