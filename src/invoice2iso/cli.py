"""Command line: generate, extract, record, eval."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVAL_SET_DIR = ROOT / "data" / "eval"
DEV_SET_DIR = ROOT / "data" / "dev"


def _generate(args: argparse.Namespace) -> int:
    from invoice2iso.generate.corpus import write_corpus
    from invoice2iso.generate.synth import DEV_SET, EVAL_SET, make_specs

    params = {"eval": EVAL_SET, "dev": DEV_SET}[args.set]
    out = Path(args.out) if args.out else {"eval": EVAL_SET_DIR, "dev": DEV_SET_DIR}[args.set]
    path = write_corpus(make_specs(**params), out)
    print(f"wrote {params['n']} invoices and {path}")
    return 0


def _extract(args: argparse.Namespace) -> int:
    from invoice2iso.extract import get_backend
    from invoice2iso.pdftext import read_pdf

    backend = get_backend(args.backend)
    result = backend.extract(read_pdf(args.pdf), doc_id=Path(args.pdf).stem)
    print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2))
    return 0


def _record(args: argparse.Namespace) -> int:
    from invoice2iso.extract import get_backend
    from invoice2iso.extract.recorded import DEFAULT_MODELS, cost_line, load, record
    from invoice2iso.generate.corpus import read_labels

    corpus = Path(args.corpus)
    labels = read_labels(corpus)[: args.limit] if args.limit else read_labels(corpus)
    options = {"model": args.model or DEFAULT_MODELS[args.backend]}
    if args.effort:
        options["effort"] = args.effort
    backend = get_backend(args.backend, **options)
    written = record(backend, corpus, labels)
    print(f"recorded {len(written)} new, {len(labels) - len(written)} already on disk")
    print(cost_line(load(f"{args.backend}:{backend.model}", corpus)))
    return 0 if all(rec["ok"] for rec in written) else 1


def _eval(args: argparse.Namespace) -> int:
    from invoice2iso.evaluate import run_eval

    return run_eval(
        corpus=Path(args.corpus),
        backends=args.backends.split(","),
        out_dir=Path(args.out),
        baseline_path=Path(args.baseline),
        gate=args.gate,
        update_baseline=args.update_baseline,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="invoice2iso", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="write synthetic invoice PDFs and their labels")
    g.add_argument(
        "--set",
        choices=("eval", "dev"),
        default="eval",
        help="eval: 60 invoices, 3 layouts no extractor saw; dev: 30 to write rules and prompts on",
    )
    g.add_argument("--out", help="folder (default data/<set>)")
    g.set_defaults(func=_generate)

    x = sub.add_parser("extract", help="extract payment fields from one PDF")
    x.add_argument("pdf")
    x.add_argument("--backend", default="rules")
    x.set_defaults(func=_extract)

    r = sub.add_parser("record", help="run an LLM backend on a corpus and save its outputs for offline eval")
    r.add_argument("--backend", choices=("claude-cli", "anthropic"), default="claude-cli")
    r.add_argument("--corpus", default=str(DEV_SET_DIR))
    r.add_argument("--model", help="model id (default claude-haiku-5-5)")
    r.add_argument("--effort", choices=("low", "medium", "high"))
    r.add_argument("--limit", type=int, help="only the first N invoices")
    r.set_defaults(func=_record)

    e = sub.add_parser("eval", help="score backends field by field against the labels")
    e.add_argument("--corpus", default=str(EVAL_SET_DIR))
    e.add_argument("--backends", default="rules,claude-cli")
    e.add_argument("--out", default=str(ROOT / "eval"))
    e.add_argument(
        "--baseline",
        default=str(ROOT / "eval" / "baseline.json"),
        help="floors per corpus, kept apart from --out so a scratch run still gates",
    )
    e.add_argument("--gate", action="store_true", help="fail if any field scores below its corpus baseline")
    e.add_argument("--update-baseline", action="store_true", help="write the new scores as the baseline")
    e.set_defaults(func=_eval)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
