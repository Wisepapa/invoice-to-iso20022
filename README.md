# invoice-to-iso20022

Supplier invoices in, SEPA payment files out, and an eval that counts what would reach the bank.

A learning project, not production banking software. Every invoice, company and account in it is invented.

## What it does, and why

Accounts-payable teams still copy payment details from invoice PDFs into their bank. A language model can read an
invoice, but a payment needs more than a good reading: one wrong digit in an IBAN or an amount sends money to the
wrong place. So this project scores the extraction field by field, puts every result through the checks a payment
needs, and writes ISO 20022 messages that pass the European Payments Council's own schemas.

```mermaid
flowchart LR
    G["Generator<br/>synthetic invoice PDFs<br/>with exact labels"] --> X{"Extractor<br/>rules · claude-cli · anthropic"}
    X --> E["Eval<br/>field by field, and a gate"]
    X --> C{"Payment checks<br/>euro · IBAN · RF · BIC · amount"}
    C -- "fails a check" --> H["Held for review<br/>or refused"]
    C -- "passes" --> P["pain.001.001.09"]
    P --> V["Validator<br/>EPC XSD + 12 SEPA rules"]
    P --> L["Interbank lifecycle<br/>pacs.008 · pacs.002 · pacs.004<br/>camt.056 · camt.029"]
```

## Results

60 synthetic invoices, 23 of them on three layouts no extractor was written or tuned on. *Rules* is a hand-written
parser. *Haiku* is Claude Haiku 5.5 through `claude -p`: one prompt, one run, outputs committed under `recorded/`.

| All 7 payment fields right | Rules | Haiku |
|---|---|---|
| 60 invoices | 37 | 57 |
| 23 unseen layouts | 0 | 21 |

Field accuracy does not say what a mistake costs. So the eval also sends every extraction through the payment checks
and counts where each invoice would end up:

| If every extraction went to the bank | Rules | Haiku |
|---|---|---|
| Paid, all 7 fields right | 33 | 53 |
| Paid with a wrong field | 6 | 1 |
| ... of which a wrong amount or IBAN | 0 | 0 |
| Held for review: a field not found | 17 | 0 |
| Held for review: a value failed a check | 0 | 2 |
| Not in euro: refused | 4 | 4 |
| Not in euro: paid anyway | 0 | 0 |

The two backends fail differently. The rules miss what they cannot find, so their invoices wait for a person. Haiku
finds everything and is sometimes wrong: twice it added a digit inside an RF creditor reference. The ISO 11649 check
digits caught both and held them. The third miss went out with a shortened free-text reference. The rules' six
wrong payments carry a wrong creditor name or BIC from the unseen layouts: the right account under the wrong name.

Haiku used 2,451 input and 627 output tokens per invoice: $0.030 for all 60 at list price, 5.0 seconds an invoice.
Per-field, per-layout and per-hard-case tables: [eval/results.md](eval/results.md).

## From clean text to scans and photos

Clean PDFs with a text layer are the easy case. So the same 60 invoices, with the same labels and the same prompt,
were also turned into a 150 dpi grey scan and a 120 dpi colour phone photo (tilted, warped, unevenly lit, blurred).
Haiku read the image itself: no text layer, no OCR. Every image was checked to stay readable by a person, because
an invoice a clerk couldn't read would be an unfair test. The images are made by `invoice2iso degrade`, from a seed
per invoice, so they are not in the repo.

| All 7 payment fields right (95% range) | Rules | Haiku |
|---|---|---|
| Text PDF | 37/60 (49-73%) | 57/60 (86-98%) |
| Scan | n/a | 59/60 (91-100%) |
| Phone photo | n/a | 53/60 (78-94%) |

| If every extraction went to the bank | Text | Scan | Photo |
|---|---|---|---|
| Paid, all 7 fields right | 53 | 55 | 49 |
| Paid with a wrong field | 1 | 0 | 4 |
| ... of which a wrong amount or IBAN | 0 | 0 | **1** |
| Held for review | 2 | 1 | 3 |
| Not in euro: refused | 4 | 4 | 4 |

- **The scan cost nothing.** 59 against 57 is inside the ranges: reading the image did as well as reading the text.
- **The photo got 7 of 60 wrong.** Three BICs were misread in small footer print (Q read as G, B12 as 812), two
  references were shortened or re-punctuated, one IBAN was not found and one lost a digit. The checks held both IBANs
  and one BIC that came out 9 characters long. The other two BICs went out wrong: a BIC has no check digit, so a
  misread letter that keeps the format passes.
- **One photo miss is the dangerous kind.** On inv-056 Haiku read EUR 20,716.63 as EUR 20,715.63. That passes every
  check and would be paid wrong. Field accuracy alone would have hidden that this is the error that matters.
  The next guard is to read the amount in two places (the total line, and the sentence asking for payment) and hold
  the invoice when they disagree. It isn't built yet.
- Images cost more than text but are still cheap: about 4,000-5,000 input and ~700 output tokens an invoice, $0.042 for
  the 60 scans and $0.045 for the 60 photos at list price, 4.2-4.4 seconds each.

## Run it

Python 3.11 or later.

```sh
pip install -e .
python scripts/setup.py
invoice2iso pay data/eval --backend claude-cli --recorded
```

`setup.py` downloads the EPC's XSDs and character-set table into `vendor/`. `pay` reads the 60 invoices with Haiku's
recorded answers (no model call, no API key), holds or refuses what cannot be paid, writes `out/pain.001.xml` and
validates it:

```text
Refused, not euro (4):
  inv-004: currency GBP: SEPA credit transfers are in euro only (IG 2.95)
  inv-034: currency GBP: SEPA credit transfers are in euro only (IG 2.95)
  inv-035: currency CHF: SEPA credit transfers are in euro only (IG 2.95)
  inv-041: currency CHF: SEPA credit transfers are in euro only (IG 2.95)
Held for review (2):
  inv-005: reference RF384471294485 fails the ISO 11649 check
  inv-030: reference RF869406209110 fails the ISO 11649 check
Paid: 54 transfers, EUR 1,014,309.24, in 9 payment blocks -> out/pain.001.xml
Validator: the EPC XSD and 12 SEPA rules, 0 findings
```

That run was on 27 November 2026. Each block is one execution date: an invoice's due date, or today once it has
passed. A later run puts more transfers in the first block.

More:

- `invoice2iso eval --gate` rescores both backends on the text, scan and photo tracks, and fails if any field
  falls below its baseline.
- `invoice2iso degrade --track both` remakes the scan and photo images (`pip install -e ".[images]"`).
- `invoice2iso lifecycle out/pain.001.xml --out out/lifecycle` runs the interbank story below.
- `invoice2iso validate <file>` checks any pain.001.001.09 file.
- `--backend rules` needs nothing. Without `--recorded`, `claude-cli` calls Haiku through Claude Code, and
  `anthropic` calls the Messages API with `ANTHROPIC_API_KEY` (or a git-ignored `.env`; `pip install -e ".[anthropic]"`).
- Tests: `pip install -e ".[dev]"`, then `pytest`.

## What is inside

1. **Generator** (`generate/`). Text PDFs with exact labels: 60 for the eval, 30 for development. Hard cases are
   tagged: decimal commas, Greek suppliers, an IBAN broken across two lines, two bank accounts, a balance due after a
   deposit, payment terms instead of a date, the invoice number as the reference, invoices in pounds and francs.
2. **Extractors** (`extract/`), one interface, three backends: *rules*, *claude-cli* and *anthropic*. The two model
   backends share one system prompt and one JSON schema, and every output is recorded so the eval reruns offline.
3. **Eval** (`evaluate.py`). Field by field against the labels, seen against unseen layouts, per hard case, and the
   table of what would reach the bank. The gate keeps a baseline for each invoice set and fails any change that
   lowers a field.
4. **pain.001.001.09 builder** (`sepa/pain001.py`), to the EPC's SCT Customer-to-PSP Implementation Guidelines
   (EPC132-08, 2025). One payment block per execution date. Greek names are converted to the Latin character set
   every bank must accept (EPC217-08).
5. **Validator** (`sepa/rules.py`). The EPC XSD first, then 12 rules the XSD does not carry, each citing its
   section of the guidelines: character set, identifiers, empty elements, euro only, transaction count and control
   sum, IBAN country and format (EPC409-09), debtor agent, structured or unstructured remittance, the 140-character
   limit, RF issuer, addresses. Each rule has a test that breaks a valid file so that this rule fires, and no other.
6. **Interbank lifecycle** (`lifecycle.py`, `sepa/pacs008.py`, `sepa/rtx.py`), to the EPC's SCT Inter-PSP
   Implementation Guidelines (EPC115-06, 2025). The debtor's bank turns the first payment block into a pacs.008, and
   five of its transactions then take the five paths a SEPA credit transfer can take. Every message passes its EPC
   XSD. Every reason code is checked against the guidelines' table for that message before any XML is written.
   Every deadline is counted in TARGET business days from the SCT Rulebook's time limits. From the run above:

   | Step | Message | From → to | Invoice | Reason | Deadline |
   |---|---|---|---|---|---|
   | 1 | pacs.008 credit transfer | debtor's bank → clearing | 42 transfers, EUR 777,135.64 | | |
   | 2 | pacs.002 reject | clearing → debtor's bank | inv-003 | CNOR, payee's bank not registered | next business day |
   | 3 | pacs.004 return | payee's bank → debtor's bank | inv-006 | AC04, account closed | 3 business days after settlement |
   | 4 | camt.056 recall | debtor's bank → payee's bank | inv-007 | DUPL, duplicate payment | 10 business days after execution |
   | 5 | camt.029 recall refused | payee's bank → debtor's bank | inv-007 | CUST, the payee's decision | 15 business days after the recall |
   | 6 | camt.056 recall | debtor's bank → payee's bank | inv-008 | TECH, technical problem | 10 business days after execution |
   | 7 | pacs.004 recall accepted | payee's bank → debtor's bank | inv-008 | FOCR, return after a recall | 15 business days after the recall |

   Inv-002 settles with no R-message. Four invoices in the first block printed no BIC. The guidelines make the
   payee's bank mandatory in a pacs.008, and finding a BIC from an IBAN needs a bank directory this project does not
   have, so those four are reported and left out.

## How it was built

I wrote a one-page brief: what to build, which sources to trust, and the gates. Claude Code built it test-first,
milestone by milestone. The brief's rules, and what they caught:

- **Standards from the documents, never from memory.** Every SEPA rule cites the EPC document and section it comes
  from. [docs/2026-11-27-standards-sources.md](docs/2026-11-27-standards-sources.md) records what was read, where,
  and how each open point was interpreted. Where a source could not be reached (iso20022.org and swift.com return
  403 here), it says so and names what was used instead.
- **An eval set no one tuned on.** The rules scored 30 of 30 on the development set, which showed only that a
  parser can read the templates it was written against. So the rules were frozen in a commit, and only then were
  three new layouts written for the eval set: German and Dutch labels, an IBAN inside a sentence, bank details in
  a footer. The rules got 0 of those 23 invoices fully right.
- **No tuning on the eval set.** Haiku's two RF misses were not fixed in the prompt; that would turn the eval set
  into a development set. The check digits are the fix, and they hold for any extractor.
- **The tables found two bugs.** The IBAN check accepted `XR006034ISSUEDJUN10`, because MOD 97 alone passes about
  one random string in 97; it now knows the 42 SEPA IBAN countries and their formats. The gate printed PASS when its
  baseline file was missing; it now fails.
- **Numbers from real runs.** Every result in this README comes from a run whose outputs are in this repo. The
  CLI's own cost figure ($0.052) disagreed with the published price table ($0.030): the table is used, and both
  are recorded in [docs/2026-11-27-eval-design.md](docs/2026-11-27-eval-design.md).

## Limits

- The invoices come from this project's own templates, the unseen layouts included. The scans and photos are
  made from them by code: one page, mild to moderate damage. Real invoices run to several pages, and real
  photos have folds, shadows and handwriting. Expect them to score lower.
- 60 invoices and one run per backend. 57 against 37 is clear; a difference of one or two invoices is not, which
  is why every headline count carries its 95% range.
- The anthropic backend is tested against the real SDK through a mocked transport, but has not been run against the
  API.
- The validator covers the rules listed, not the whole guidelines. Where they leave a check to "pre-agreed
  conditions" (transaction count, control sum), it takes the strict reading: the totals must match the file.
- The lifecycle plays every bank itself. Which transaction is rejected, returned or recalled, and why, is scripted
  so that each message appears once. No rule decides it.
- The EPC describes its XSDs as technical validation subsets, "not developed for 'production' purposes".

## Sources

European Payments Council, all opened on 27 November 2026:

- [SCT Rulebook](https://www.europeanpaymentscouncil.eu/document-library/rulebooks/2025-sepa-credit-transfer-rulebook-version-12), EPC125-05, 2025 version 1.2
- [SCT Customer-to-PSP Implementation Guidelines](https://www.europeanpaymentscouncil.eu/document-library/implementation-guidelines/sepa-credit-transfer-customer-psp-implementation-1), EPC132-08, 2025 version 1.0
- [SCT Inter-PSP Implementation Guidelines](https://www.europeanpaymentscouncil.eu/document-library/implementation-guidelines/sepa-credit-transfer-inter-psp-implementation-1), EPC115-06, 2025 version 1.0
- [List of SEPA scheme countries](https://www.europeanpaymentscouncil.eu/sites/default/files/kb/file/2025-12/EPC409-09%20EPC%20List%20of%20SEPA%20Scheme%20Countries%20v8.0.pdf), EPC409-09, version 8.0
- [SEPA requirements for an extended character set](https://www.europeanpaymentscouncil.eu/sites/default/files/KB/files/EPC217-08%20Draft%20Best%20Practices%20SEPA%20Requirements%20for%20Character%20Set%20v1.1.pdf), EPC217-08, version 1.1

Banking business days follow the [TARGET (T2) closing days](https://www.ecb.europa.eu/paym/target/t2/html/index.en.html)
published by the European Central Bank, opened on the same day.

The EPC documents are linked, not copied. Their XSDs are downloaded by `scripts/setup.py` and are not in the repo.

## Licence

MIT, for the code in this repository.
