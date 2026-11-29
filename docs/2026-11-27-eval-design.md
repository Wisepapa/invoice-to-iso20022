# Eval design: dev set, eval set, unseen layouts (27 Nov 2026)

## The problem

The invoice templates and the rules extractor were written together, against the same 30 dev
invoices. The rules scored 30/30 on every field there, which measures only that a parser can read
the templates it was written against.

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

## claude-cli result (Haiku 5.5, prompt v1, eval set, one run)

`claude -p` with `claude-haiku-5-5`, the same prompt as on dev (30/30 there, so dev gave no signal to tune on).
60 invoices, 2,451 input + 627 output tokens per invoice (393 of them thinking), 5.0 s per invoice. At the
published Haiku 5.5 prices (`src/invoice2iso/extract/prices.py`) the run costs $0.030; the CLI's own figure,
kept in each recording as `cost_usd_list_price`, says $0.052. The eval prices every backend from the one table.
Outputs in `recorded/claude-cli/claude-haiku-5-5/v1/eval/`.

| | rules | Haiku 5.5 |
|---|---|---|
| All 7 fields right, all 60 | 37 | 57 |
| All 7 fields right, 23 unseen layouts | 0 | 21 |

The three misses are all the remittance reference:

| Invoice | Label | Haiku | What happens to it |
|---|---|---|---|
| inv-005 (unseen layout) | RF3871294485 | RF384471294485 | held: fails the ISO 11649 check |
| inv-030 (Greek, IBAN on two lines) | RF86940620910 | RF869406209110 | held: fails the ISO 11649 check |
| inv-045 (unseen layout) | CUST 0275 / 2026/1684 | 2026/1684 | paid, with a shortened free-text reference |

Haiku added digits inside both RF references. The prompt was not changed for them: a change tuned on the eval set
would make the eval set a dev set. The RF check digits catch exactly this, so `transfer_from` now holds a reference
that has the RF shape but fails its check, instead of paying it.

## What would reach the bank

Field scores do not say what a wrong field costs. The eval now runs every extraction through the payment checks
(`sepa/pain001.transfer_from`: euro only, IBAN, BIC shape, RF check digits, amount range) and counts the outcome:

| 60 invoices | rules | Haiku 5.5 |
|---|---|---|
| Paid, all 7 fields right | 33 | 53 |
| Paid with a wrong field | 6 | 1 |
| ... of which a wrong amount or IBAN | 0 | 0 |
| Held: a field not found | 17 | 0 |
| Held: a value failed a check | 0 | 2 |
| Not euro: refused | 4 | 4 |
| Not euro: paid anyway | 0 | 0 |

The rules backend fails by not finding the amount (16 invoices) or the IBAN (1). Haiku fails by finding a wrong value,
and on these 60 invoices the check digits stopped both cases where that value was in a check-digit field.
The rules' six wrong payments are wrong creditor names and BICs on unseen layouts: the money goes to the right
account, under the wrong name.

## Two holes this table found

1. **The IBAN check passed junk.** On inv-006 the rules read `XR006034ISSUEDJUN10` as an IBAN and the payment check
   accepted it: for a country code it did not know, `iban.is_valid` ran MOD 97-10 alone, which about one random
   string in 97 passes. The check now accepts only the 42 IBAN countries in the SEPA schemes' scope, each at its
   registry length and BBAN format (sources: `docs/2026-11-27-standards-sources.md`, section 6). `rules.py` was not
   edited and is byte-identical to the freeze at `1021a5e`; it calls the shared check, so inv-006 now gives no IBAN
   and is held. No field score changed.
2. **The gate could pass with nothing to compare.** It read `baseline.json` from the `--out` folder, so a run with a
   scratch `--out` found no baseline and printed `GATE PASS`. The baseline now has its own path (`--baseline`,
   default `eval/baseline.json`) and is kept per corpus. A gate run on a corpus with no baseline fails. Checked by hand:
   a copy of the baseline with Haiku's reference floor raised from 57 to 58 makes the gate exit 1.

## anthropic backend (Messages API): built, tested, not run

`src/invoice2iso/extract/anthropic_api.py` sends the same system prompt, schema, model (`claude-haiku-5-5`) and effort
(`medium`) as the claude-cli backend, with the schema as a structured output (`output_config.format`). It reads
`ANTHROPIC_API_KEY` from the environment or from a git-ignored `.env`. A `stop_reason` other than `end_turn`
(a refusal, a cut at `max_tokens`) is recorded as no extraction.

- Tested against a fake client, and against the real SDK (anthropic 2.14.0, the version on PyPI on 27 Nov 2026)
  through a mock HTTP transport: the test reads the request body the SDK sends and parses a reply into the
  record. That test runs only when the SDK is installed. The 2.x SDK runs on `httpx2`, not `httpx`.
- **Not run against the API**: there is no API key on this machine. No eval column comes from it.
- Price of a full eval run, before running it: about $0.03 (60 invoices at the claude-cli run's token counts and
  the published Haiku 5.5 prices), if the API counts the same tokens as the CLI did.
