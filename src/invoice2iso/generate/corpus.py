"""Write a corpus: one PDF per spec plus labels.jsonl with the ground truth."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from invoice2iso.generate.render import render
from invoice2iso.generate.synth import InvoiceSpec


def write_corpus(specs: Iterable[InvoiceSpec], out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    labels = []
    for spec in specs:
        (out_dir / f"{spec.id}.pdf").write_bytes(render(spec))
        labels.append(json.dumps(spec.label(), ensure_ascii=False))
    path = out_dir / "labels.jsonl"
    path.write_text("\n".join(labels) + "\n", encoding="utf-8")
    return path


def read_labels(corpus_dir: Path) -> list[dict]:
    path = Path(corpus_dir) / "labels.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
