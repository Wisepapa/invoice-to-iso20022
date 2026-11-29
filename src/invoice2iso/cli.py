"""Command line: generate, extract, record, eval, pay, validate, lifecycle."""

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
    from invoice2iso.generate.synth import DEV_SET, EVAL_SET, HOLDOUT_SET, make_specs

    params = {"eval": EVAL_SET, "dev": DEV_SET, "holdout": HOLDOUT_SET}[args.set]
    out = Path(args.out) if args.out else ROOT / "data" / args.set
    path = write_corpus(make_specs(**params), out)
    print(f"wrote {params['n']} invoices and {path}")
    return 0


def _degrade(args: argparse.Namespace) -> int:
    from invoice2iso.generate import degrade

    corpus = Path(args.corpus)
    for track in ("scan", "photo") if args.track == "both" else (args.track,):
        hashes = degrade.write_track(corpus, track)
        print(f"wrote {len(hashes)} {track} images to {degrade.image_dir(corpus, track)}")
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
    labels = read_labels(corpus)
    options = {"model": args.model or DEFAULT_MODELS[args.backend]}
    if args.effort:
        options["effort"] = args.effort
    backend = get_backend(args.backend, **options)
    if args.track:
        from invoice2iso.extract.recorded import RECORDED, record_images, record_two_reads
        from invoice2iso.extract.runlock import AlreadyRunning, recording_lock
        from invoice2iso.generate.degrade import image_dir
        from invoice2iso.generate.strips import StripConfig

        images = image_dir(corpus, args.track)
        base = Path(args.base) if args.base else None
        extra = {"base": base} if base else {}
        try:
            with recording_lock():
                if args.reads == 2:
                    config = StripConfig(args.strips, args.overlap, args.scale)
                    written = record_two_reads(
                        backend,
                        images,
                        labels,
                        args.track,
                        config,
                        limit=args.limit,
                        first_base=RECORDED,
                        **extra,
                    )
                    name = "claude-cli-2reads"
                else:
                    written = record_images(backend, images, labels, args.track, limit=args.limit, **extra)
                    name = args.backend
        except AlreadyRunning as busy:
            print(busy)
            return 3
        print(f"recorded {len(written)} new")
        print(cost_line(load(f"{name}:{backend.model}", images, **extra)))
        return 0 if all(rec["ok"] for rec in written) else 1
    labels = labels[: args.limit] if args.limit else labels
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


PAIN001 = "pain.001.001.09"
OTHER_SOURCES = {"xsd": "EPC132-08 XSD", "xml": "XML"}


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def _report(findings: list) -> int:
    """Print every finding with its rule, place and source. Returns the exit code."""
    from invoice2iso.sepa import rules, schema

    checks = "the EPC XSD and" if schema.available(PAIN001) else "(XSD not fetched: python scripts/setup.py)"
    print(f"Validator: {checks} {len(rules.RULES)} SEPA rules, {_plural(len(findings), 'finding')}")
    for f in findings:
        source = rules.RULES[f.rule].source if f.rule in rules.RULES else OTHER_SOURCES[f.rule]
        print(f"  {f.rule:<15} {f.where}\n  {'':<15} {f.message} ({source})")
    return 1 if findings else 0


def _validate_bytes(xml: bytes) -> list:
    from invoice2iso.sepa import rules, schema

    return rules.validate(xml, schema_check=schema.available(PAIN001))


def _pay(args: argparse.Namespace) -> int:
    from datetime import date, datetime

    from invoice2iso.extract import get_backend
    from invoice2iso.extract.recorded import NotRecorded, lookup
    from invoice2iso.pay import invoices, pay
    from invoice2iso.pdftext import read_pdf
    from invoice2iso.sepa.pain001 import DEMO_DEBTOR

    if args.recorded:

        def extract(pdf: Path):
            return lookup(args.backend, pdf)
    else:
        backend = get_backend(args.backend)

        def extract(pdf: Path):
            return backend.extract(read_pdf(pdf), doc_id=pdf.stem)

    created = datetime.now().replace(microsecond=0)
    msg_id = args.msg_id or f"INV2ISO-{created:%Y%m%d-%H%M%S}"
    try:
        run = pay(invoices(args.invoices), extract, DEMO_DEBTOR, msg_id, created, date.today())
    except NotRecorded as missing:
        print(f"{missing}: run invoice2iso record first, or leave out --recorded")
        return 2

    for title, items in (("Refused, not euro", run.refused), ("Held for review", run.held)):
        print(f"{title} ({len(items)}):" if items else f"{title}: none")
        for invoice_id, reasons in items.items():
            print(f"  {invoice_id}: {'; '.join(reasons)}")
    if run.xml is None:
        print("Nothing to pay: no file written")
        return 1

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(run.xml)
    total = sum(t.amount for t in run.transfers)
    blocks = run.xml.count(b"<PmtInf>")
    print(
        f"Paid: {_plural(len(run.transfers), 'transfer')}, EUR {total:,.2f}, "
        f"in {_plural(blocks, 'payment block')} -> {out.as_posix()}"
    )
    return _report(_validate_bytes(run.xml))


def _validate(args: argparse.Namespace) -> int:
    return _report(_validate_bytes(Path(args.xml).read_bytes()))


def _lifecycle(args: argparse.Namespace) -> int:
    from datetime import datetime

    from invoice2iso import lifecycle

    created = datetime.now().replace(microsecond=0)
    try:
        steps = lifecycle.run(Path(args.pain001).read_bytes(), created)
    except ValueError as problem:
        print(f"No lifecycle to run: {problem}")
        return 1
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for step in steps:
        (out / step.file).write_bytes(step.xml)
    print(lifecycle.timeline(steps))
    print()
    print(f"Wrote {_plural(len(steps), 'file')} to {out.as_posix()}")
    return 1 if any(step.errors for step in steps) else 0


def main(argv: list[str] | None = None) -> int:
    # Results hold Greek names; a Windows console's cp1252 cannot encode them and would end the run.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(prog="invoice2iso", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="write synthetic invoice PDFs and their labels")
    g.add_argument(
        "--set",
        choices=("eval", "dev", "holdout"),
        default="eval",
        help="eval: 60 invoices, 3 layouts no extractor saw; dev: 30 to write rules and prompts on; "
        "holdout: 60 more, the eval recipe with a new seed, kept unread until the settings are frozen",
    )
    g.add_argument("--out", help="folder (default data/<set>)")
    g.set_defaults(func=_generate)

    d = sub.add_parser("degrade", help="render a corpus as degraded images (needs the `images` extra)")
    d.add_argument("--corpus", default=str(EVAL_SET_DIR))
    d.add_argument("--track", choices=("scan", "photo", "both"), default="both")
    d.set_defaults(func=_degrade)

    x = sub.add_parser("extract", help="extract payment fields from one PDF")
    x.add_argument("pdf")
    x.add_argument("--backend", default="rules")
    x.set_defaults(func=_extract)

    r = sub.add_parser("record", help="run an LLM backend on a corpus and save its outputs for offline eval")
    r.add_argument("--backend", choices=("claude-cli", "anthropic"), default="claude-cli")
    r.add_argument("--corpus", default=str(DEV_SET_DIR))
    r.add_argument("--model", help="model id (default claude-haiku-5-5)")
    r.add_argument("--effort", choices=("low", "medium", "high"))
    r.add_argument("--limit", type=int, help="only the first N invoices (with --track: N new calls)")
    r.add_argument(
        "--track",
        choices=("scan", "photo"),
        help="read the degraded images of the corpus (claude-cli only; run `degrade` first)",
    )
    r.add_argument(
        "--reads",
        type=int,
        choices=(1, 2),
        default=1,
        help="with --track: 2 adds a read of the same image as enlarged overlapping strips, "
        "merged field by field with the whole-page read already recorded (agree, a check decides, or hold)",
    )
    r.add_argument("--strips", type=int, default=4, help="with --reads 2: strips per page")
    r.add_argument("--overlap", type=float, default=0.15, help="with --reads 2: share of a strip it repeats")
    r.add_argument("--scale", type=float, default=1.5, help="with --reads 2: enlargement of each strip")
    r.add_argument("--base", help="record into this folder instead of recorded/ (scratch tuning runs)")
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

    p = sub.add_parser("pay", help="extract invoices, check them and write one validated pain.001")
    p.add_argument("invoices", nargs="+", help="PDF files or folders of them")
    p.add_argument("--backend", default="rules", help="rules, claude-cli or anthropic")
    p.add_argument(
        "--recorded",
        action="store_true",
        help="use the committed outputs in recorded/ instead of calling the model",
    )
    p.add_argument("--out", default="out/pain.001.xml")
    p.add_argument("--msg-id", help="message id (default INV2ISO-<date>-<time>)")
    p.set_defaults(func=_pay)

    v = sub.add_parser("validate", help="check a pain.001.001.09 file against the EPC XSD and the SEPA rules")
    v.add_argument("xml")
    v.set_defaults(func=_validate)

    c = sub.add_parser("lifecycle", help="walk a pain.001 through the interbank messages and R-transactions")
    c.add_argument("pain001")
    c.add_argument("--out", default="out/lifecycle", help="folder for the numbered message files")
    c.set_defaults(func=_lifecycle)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
