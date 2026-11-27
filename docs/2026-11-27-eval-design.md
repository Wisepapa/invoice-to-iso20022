# Eval design: dev set, eval set, unseen layouts (27 Nov 2026)

## The problem

I wrote both the invoice templates and the rules extractor. On the 30 dev invoices the rules
scored 30/30 on every field, which measures only that I can read my own templates.

## The split

| Set | Invoices | Seed | Layouts | Used for |
|---|---|---|---|---|
| dev (`data/dev`) | 30 | 7 | classic, modern, letter, compact, greek | writing the rules and the LLM prompt |
| eval (`data/eval`) | 60 | 2026 | the same five **plus german, dutch, saas** | the README table, nothing else |

- The rules were frozen at commit `1021a5e` ("rules are frozen at this commit") **before** the three
  extra layouts existed. They live in `src/invoice2iso/generate/render_unseen.py`, written afterwards.
- The unseen layouts change what a human never notices but a parser does: labels in German and
  Dutch (`Zahlbar bis`, `Vervaldatum`, `Rechnungsbetrag`, `Totaal`), the IBAN inside a Dutch sentence
  that wraps across lines, bank details in a footer or a grid, dates as `16-02-2026` or `Jun 24, 2026`,
  a brand wordmark instead of the legal name at the top.
- Every invoice on an unseen layout carries the tag `unseen_layout`. The eval prints a second table
  that scores each backend on seen and unseen layouts apart.
- `make_specs(unseen=False)` draws exactly what it drew before the change. A test
  (`test_dev_set_is_unchanged_by_the_unseen_layouts`) compares it against the committed dev labels.

## First result (rules backend, eval set)

| Field | rules: seen layouts (37) | rules: unseen layouts (23) |
|---|---|---|
| Creditor name | 37/37 (100%) | 16/23 (70%) |
| IBAN | 37/37 (100%) | 22/23 (96%) |
| BIC | 37/37 (100%) | 17/23 (74%) |
| Amount | 37/37 (100%) | 7/23 (30%) |
| Currency | 37/37 (100%) | 23/23 (100%) |
| Due date | 37/37 (100%) | 7/23 (30%) |
| Remittance reference | 37/37 (100%) | 9/23 (39%) |
| **All 7 fields right** | **37/37 (100%)** | **0/23 (0%)** |

Pay-or-refuse (EUR only): 60/60. The checksums carry the IBAN; label-driven fields (amount, due
date, reference) break as soon as the labels change language.

## Rules for the LLM backends

- The prompt is written and tuned on the dev set only. The eval set is run once per prompt version,
  and every run's raw outputs are committed under `recorded/`.
- The gate (`eval/baseline.json`) fails any change that lowers any field's score for any backend.
