"""Score extraction backends field by field against the labels, write the table, gate regressions.

A field is right when the normalised prediction equals the normalised label. Normalising only
forgives printing differences (spaces in an IBAN, an 8-character BIC, case), never a wrong value.
"""

from __future__ import annotations

import json
import math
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


DISAGREED = "(reads disagree)"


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
            flagged = name in predicted.disagreed  # two reads disagreed: held for a person, never "right"
            if not flagged and same(name, label["fields"][name], values[name]):
                correct[name] += 1
            else:
                doc_ok = False
                if label["id"] not in missing:
                    got = DISAGREED if flagged else values[name]
                    misses.append((label["id"], name, label["fields"][name], got))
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


def gate_check(baseline: dict, corpus: str, current: dict) -> list[str]:
    """The gate on one corpus: no field may score below that corpus's baseline, and a baseline must exist."""
    if corpus not in baseline:
        return [f"no baseline for the {corpus} set: run with --update-baseline first"]
    return gate_failures(baseline[corpus], current)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """The 95% Wilson score interval for k right out of n, as fractions."""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def _cell(ok: int, n: int) -> str:
    return f"{ok}/{n} ({100 * ok / n:.0f}%)" if n else "-"


def _range_cell(ok: int, n: int) -> str:
    """k/n with its 95% Wilson range in place of the point percentage: 57/60 (86-98%)."""
    if not n:
        return "-"
    low, high = wilson(ok, n)
    return f"{ok}/{n} ({100 * low:.0f}-{100 * high:.0f}%)"


def _field_table(columns: list[tuple[str, Score]]) -> str:
    lines = ["| Field | " + " | ".join(head for head, _ in columns) + " |", "|---|" + "---|" * len(columns)]
    for name in FIELDS:
        cells = " | ".join(_range_cell(s.correct[name], s.n) for _, s in columns)
        lines.append(f"| {FIELD_NAMES[name]} | {cells} |")
    cells = " | ".join(f"**{_range_cell(s.all_fields, s.n)}**" for _, s in columns)
    lines.append(f"| **All 7 fields right** | {cells} |")
    cells = " | ".join(_range_cell(s.decisions, s.n) for _, s in columns)
    lines.append(f"| Pay or refuse (euro only) | {cells} |")
    return "\n".join(lines)


def render_table(scores: list[Score], titles: dict[str, str]) -> str:
    return _field_table([(titles.get(s.backend, s.backend), s) for s in scores])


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


MONEY_FIELDS = ("amount", "iban")  # a wrong value here sends the wrong money, or to the wrong account


@dataclass
class Outcomes:
    """What each invoice would become if its extraction went straight into the payment file."""

    paid_right: list[str] = field(default_factory=list)
    paid_wrong: dict[str, list[str]] = field(default_factory=dict)
    held: dict[str, list[str]] = field(default_factory=dict)
    refused_right: list[str] = field(default_factory=list)
    paid_not_euro: list[str] = field(default_factory=list)

    @property
    def money_wrong(self) -> list[str]:
        return [doc for doc, wrong in self.paid_wrong.items() if set(wrong) & set(MONEY_FIELDS)]

    @property
    def held_not_found(self) -> list[str]:
        """Held only because a field was not extracted at all ("no amount", "no IBAN"...)."""
        return [doc for doc, reasons in self.held.items() if all(r.startswith("no ") for r in reasons)]

    @property
    def held_check_failed(self) -> list[str]:
        """Held because a value was found but failed a check: a check digit, the SEPA scope, a format."""
        return [doc for doc in self.held if doc not in self.held_not_found]

    def as_dict(self) -> dict:
        return {
            "paid_right": self.paid_right,
            "paid_wrong": self.paid_wrong,
            "money_wrong": self.money_wrong,
            "held": self.held,
            "held_not_found": self.held_not_found,
            "held_check_failed": self.held_check_failed,
            "refused_right": self.refused_right,
            "paid_not_euro": self.paid_not_euro,
        }


def outcomes(labels: list[dict], predictions: dict[str, Extraction]) -> Outcomes:
    """Run each extraction through the payment checks (pain001.transfer_from), then compare with the label."""
    from invoice2iso.sepa.pain001 import NotPayable, transfer_from

    result = Outcomes()
    for label in labels:
        predicted = predictions.get(label["id"], Extraction())
        try:
            transfer_from(predicted, label["id"])
        except NotPayable as refused:
            if label["pay"]:
                result.held[label["id"]] = refused.reasons
            else:
                result.refused_right.append(label["id"])
            continue
        if not label["pay"]:
            result.paid_not_euro.append(label["id"])
            continue
        values = predicted.as_dict()
        wrong = [name for name in FIELDS if not same(name, label["fields"][name], values[name])]
        if wrong:
            result.paid_wrong[label["id"]] = wrong
        else:
            result.paid_right.append(label["id"])
    return result


def render_outcomes(results: dict[str, Outcomes], titles: dict[str, str], n: int) -> str:
    heads = [titles.get(name, name) for name in results]
    rows = [
        ("Paid, all 7 fields right", lambda o: len(o.paid_right)),
        ("Paid with a wrong field", lambda o: len(o.paid_wrong)),
        ("... of which a wrong amount or IBAN", lambda o: len(o.money_wrong)),
        ("Held for review: a field not found", lambda o: len(o.held_not_found)),
        ("Held for review: a value failed a check", lambda o: len(o.held_check_failed)),
        ("Not euro: refused", lambda o: len(o.refused_right)),
        ("Not euro: paid anyway", lambda o: len(o.paid_not_euro)),
    ]
    lines = [f"| If every extraction went to the bank ({n} invoices) | " + " | ".join(heads) + " |"]
    lines.append("|---|" + "---|" * len(results))
    for title, count in rows:
        lines.append(f"| {title} | " + " | ".join(str(count(o)) for o in results.values()) + " |")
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


IMAGE_TRACKS = ("scan", "photo")


def image_corpus(corpus: Path, track: str) -> Path:
    """data/eval -> data/eval-scan: the folder the images were made in, and the name their recordings use."""
    return corpus.parent / f"{corpus.name}-{track}"


@dataclass
class TrackRun:
    """One backend read the corpus in one track (text, scan or photo)."""

    backend: str
    track: str
    title: str
    score: Score
    predictions: dict[str, Extraction]


def image_runs(corpus: Path, labels: list[dict], backends: list[str]) -> list[TrackRun]:
    """What was recorded on the image tracks. The rules backend has no OCR, so it never appears here."""
    from invoice2iso.extract.recorded import replay

    runs = []
    for track in IMAGE_TRACKS:
        for name in backends:
            if name == "rules":
                continue
            predictions, title = replay(name, image_corpus(corpus, track), labels)
            if predictions:
                runs.append(TrackRun(name, track, title, score(name, labels, predictions), predictions))
    return runs


def render_headline(
    text_runs: list[TrackRun], runs: list[TrackRun], backends: list[str], titles: dict[str, str]
) -> str:
    """All 7 fields right: one row per input, one column per backend."""
    found = {(r.backend, r.track): r for r in [*text_runs, *runs]}
    heads = [
        titles.get(name) or next((r.title for r in found.values() if r.backend == name), name)
        for name in backends
    ]
    lines = ["| Input | " + " | ".join(heads) + " |", "|---|" + "---|" * len(backends)]
    for track, label in (
        ("text", "Text PDF (clean, text layer)"),
        ("scan", "Scan (150 dpi grey, JPEG)"),
        ("photo", "Photo (120 dpi colour, skewed)"),
    ):
        cells = []
        for name in backends:
            run = found.get((name, track))
            if run:
                cells.append(f"**{_range_cell(run.score.all_fields, run.score.n)}**")
            else:
                cells.append("n/a" if name == "rules" and track != "text" else "-")
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _run_head(run: TrackRun) -> str:
    return f"{run.title}: {run.track}"


def render_track_fields(runs: list[TrackRun]) -> str:
    return _field_table([(_run_head(r), r.score) for r in runs])


def render_track_outcomes(runs: list[TrackRun], labels: list[dict]) -> str:
    results = {_run_head(r): outcomes(labels, r.predictions) for r in runs}
    return render_outcomes(results, {}, len(labels))


def render_track_misses(runs: list[TrackRun]) -> str:
    lines = ["| Input | Invoice | Field | Wanted | Got |", "|---|---|---|---|---|"]
    for run in runs:
        for doc_id, name, wanted, got in run.score.misses:
            lines.append(f"| {_run_head(run)} | {doc_id} | {FIELD_NAMES[name]} | `{wanted}` | `{got}` |")
    return "\n".join(lines) if len(lines) > 2 else "No misses."


PHOTO_CONFIGS = (
    ("Haiku, one read", "claude-cli"),
    ("Haiku, two reads", "claude-cli-2reads"),
    ("Sonnet, one read", "claude-cli:claude-sonnet-5-5"),
)
BASE_CONFIG = "claude-cli"


def photo_comparison(corpus: Path, labels: list[dict]) -> list[tuple[str, TrackRun]]:
    """The photo track of one corpus read by each configuration that was recorded."""
    from invoice2iso.extract.recorded import replay

    found = []
    for title, name in PHOTO_CONFIGS:
        predictions, _ = replay(name, image_corpus(corpus, "photo"), labels)
        if predictions:
            found.append(
                (title, TrackRun(name, "photo", title, score(name, labels, predictions), predictions))
            )
    return found


def render_photo_comparison(corpus: Path, labels: list[dict], rows: list[tuple[str, TrackRun]]) -> str:
    """One row per configuration: accuracy with its range, where the invoices end up, cost and time."""
    from invoice2iso.extract.prices import record_price
    from invoice2iso.extract.recorded import load

    n = len(labels)
    lines = [
        "| Photo read by | All 7 right (95% range) | Paid right | Paid with a wrong field "
        "| ... wrong amount or IBAN | Held for review | Not euro: refused | Cost for 60 at list price "
        "| Seconds per invoice |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for title, run in rows:
        result = outcomes(labels, run.predictions)
        records = load(run.backend, image_corpus(corpus, "photo"))
        prices = [record_price(r) for r in records]
        cost = "n/a" if not records or None in prices else f"${sum(prices) / len(records) * 60:.3f}"
        seconds = sum(r.get("duration_ms") or 0 for r in records) / 1000 / max(len(records), 1)
        lines.append(
            f"| {title} | {_range_cell(run.score.all_fields, n)} | {len(result.paid_right)} "
            f"| {len(result.paid_wrong)} | {len(result.money_wrong)} | {len(result.held)} "
            f"| {len(result.refused_right)} | {cost} | {seconds:.1f} |"
        )
    return "\n".join(lines)


def render_merge_log(corpus: Path, labels: list[dict]) -> str | None:
    """Every field on which the two reads differed: both values, what the merge did, and the label."""
    from invoice2iso.extract.recorded import TWO_READS, load

    records = load(TWO_READS, image_corpus(corpus, "photo"))
    wanted = {label["id"]: label["fields"] for label in labels}
    lines = [
        "| Invoice | Field | Read 1 | Read 2 | Merge | Taken | Wanted |",
        "|---|---|---|---|---|---|---|",
    ]
    for rec in records:
        for name in FIELDS:
            decision = (rec.get("merge") or {}).get(name)
            if decision in (None, "agree"):
                continue
            first, second = (read["fields"][name] for read in rec["reads"])
            taken = DISAGREED if decision == "disagreed" else rec["fields"][name]
            lines.append(
                f"| {rec['id']} | {FIELD_NAMES[name]} | `{first}` | `{second}` | {decision} "
                f"| `{taken}` | `{wanted[rec['id']][name]}` |"
            )
    return "\n".join(lines) if len(lines) > 2 else None


def comparison_sections(corpus: Path, title: str) -> tuple[str | None, list[tuple[str, TrackRun]]]:
    """The photo comparison for one corpus, or None when only the baseline configuration was recorded."""
    from invoice2iso.generate.corpus import read_labels

    if not (corpus / "labels.jsonl").exists():
        return None, []
    labels = read_labels(corpus)
    rows = photo_comparison(corpus, labels)
    if not any(run.backend != BASE_CONFIG for _, run in rows):
        return None, rows
    parts = [
        f"## Photo comparison: {title}",
        render_photo_comparison(corpus, labels, rows),
        "Every miss, by configuration:",
        render_track_misses([run for _, run in rows]),
    ]
    log = render_merge_log(corpus, labels)
    if log:
        parts += ["What the merge did where the two reads differed:", log]
    return "\n\n".join(parts), rows


def _cost_lines(backends: list[str], corpus: Path) -> str:
    from invoice2iso.extract.recorded import cost_line, load

    lines = [cost_line(load(name, corpus)) for name in backends]
    return "\n".join(f"- {line}" for line in lines if line)


def _image_section(
    corpus: Path, labels: list[dict], backends: list[str], titles: dict[str, str], text_runs: list[TrackRun]
) -> tuple[str | None, list[TrackRun]]:
    from invoice2iso.extract.recorded import cost_line, load

    runs = image_runs(corpus, labels, backends)
    if not runs:
        return None, []
    llm = [r for r in [*text_runs, *runs] if r.backend != "rules"]
    order = {"text": 0, "scan": 1, "photo": 2}
    llm.sort(key=lambda r: (backends.index(r.backend), order[r.track]))
    costs = []
    for run in runs:
        line = cost_line(load(run.backend, image_corpus(corpus, run.track)))
        costs.append(f"- {run.track}: {line}")
    parts = [
        f"## The same {len(labels)} invoices as degraded images",
        "The model reads the image itself (no text layer, no OCR). Same labels, same prompt. "
        "Ranges are 95% Wilson intervals.",
        render_headline(text_runs, runs, backends, titles),
        render_track_outcomes(llm, labels),
        render_track_fields(llm),
        "Every miss on the image tracks:",
        render_track_misses(runs),
        "\n".join(costs),
    ]
    return "\n\n".join(parts), runs


def run_eval(
    corpus: Path, backends: list[str], out_dir: Path, baseline_path: Path, gate: bool, update_baseline: bool
) -> int:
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
    paid = {name: outcomes(labels, predicted) for name, predicted in all_predictions.items()}
    costs = _cost_lines([name for name in all_predictions if name != "rules"], corpus)
    text_runs = [
        TrackRun(s.backend, "text", titles[s.backend], s, all_predictions[s.backend]) for s in scores
    ]
    images, image_track_runs = _image_section(corpus, labels, backends, titles, text_runs)
    parts = (
        render_table(scores, titles),
        render_outcomes(paid, titles, len(labels)),
        split,
        render_tags(scores, titles),
        costs,
        images,
    )
    # Photo configurations beyond the baseline, holdout first, then the eval set; each appears once recorded.
    compare, extra_sets = [], {}
    for name, title in (
        ("holdout", "holdout (seed 20261129; first read after every setting was frozen)"),
        (corpus.name, "eval set (ideas informed by these misses: the misses were seen first)"),
    ):
        text, rows = comparison_sections(corpus.parent / name, title)
        if text:
            compare.append(text)
        for _, run in rows:
            extra_sets.setdefault(f"{name}-photo", {})[run.backend] = run.score.correct
    for _, run in comparison_sections(corpus.parent / "dev", "dev")[1]:
        extra_sets.setdefault("dev-photo", {})[run.backend] = run.score.correct
    body = "\n\n".join(part for part in (*parts, *compare) if part)
    print(body)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.md").write_text(
        f"# Extraction eval: {len(labels)} synthetic invoices ({corpus.name} set)\n\n{body}\n",
        encoding="utf-8",
        newline="\n",  # LF on every OS, as committed: a Windows rerun leaves the tree clean
    )
    (out_dir / "results.json").write_text(
        json.dumps(
            {
                "corpus": corpus.name,
                "titles": titles,
                "scores": [s.as_dict() for s in scores],
                "outcomes": {name: o.as_dict() for name, o in paid.items()},
                "image_tracks": [
                    {"track": r.track, "title": r.title, **r.score.as_dict()} for r in image_track_runs
                ],
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
        newline="\n",
    )
    # one set of floors per input: data/eval for the text, data/eval-scan and data/eval-photo for the images
    current_by_set = {corpus.name: {s.backend: s.correct for s in scores}}
    for run in image_track_runs:
        current_by_set.setdefault(image_corpus(corpus, run.track).name, {})[run.backend] = run.score.correct
    for set_name, current in extra_sets.items():
        # the default configuration of an image track was gated above; the others add their own floors
        current_by_set.setdefault(set_name, {}).update(current)
    baseline = json.loads(baseline_path.read_text(encoding="utf-8")) if baseline_path.exists() else {}
    failures = []
    if update_baseline:
        for set_name, current in current_by_set.items():
            found = gate_failures(baseline.get(set_name, {}), current)
            failures += found
            if not found:
                baseline[set_name] = {**baseline.get(set_name, {}), **current}
        if not failures:
            baseline_path.write_text(json.dumps(baseline, indent=1) + "\n", encoding="utf-8", newline="\n")
            print(f"baseline written: {baseline_path} ({', '.join(current_by_set)})")
    else:
        for set_name, current in current_by_set.items():
            failures += gate_check(baseline, set_name, current)
    for failure in failures:
        print(f"GATE FAIL {failure}")
    if gate:
        print("GATE PASS" if not failures else "GATE FAIL")
    return 1 if (gate and failures) else 0
