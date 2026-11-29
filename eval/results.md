# Extraction eval: 60 synthetic invoices (eval set)

| Field | rules | claude-cli (claude-haiku-5-5) |
|---|---|---|
| Creditor name | 53/60 (78-94%) | 60/60 (94-100%) |
| IBAN | 59/60 (91-100%) | 60/60 (94-100%) |
| BIC | 54/60 (80-95%) | 60/60 (94-100%) |
| Amount | 44/60 (61-83%) | 60/60 (94-100%) |
| Currency | 60/60 (94-100%) | 60/60 (94-100%) |
| Due date | 44/60 (61-83%) | 60/60 (94-100%) |
| Remittance reference | 46/60 (65-86%) | 57/60 (86-98%) |
| **All 7 fields right** | **37/60 (49-73%)** | **57/60 (86-98%)** |
| Pay or refuse (euro only) | 60/60 (94-100%) | 60/60 (94-100%) |

| If every extraction went to the bank (60 invoices) | rules | claude-cli (claude-haiku-5-5) |
|---|---|---|
| Paid, all 7 fields right | 33 | 53 |
| Paid with a wrong field | 6 | 1 |
| ... of which a wrong amount or IBAN | 0 | 0 |
| Held for review: a field not found | 17 | 0 |
| Held for review: a value failed a check | 0 | 2 |
| Not euro: refused | 4 | 4 |
| Not euro: paid anyway | 0 | 0 |

| Field | rules: seen layouts (37) | rules: unseen layouts (23) | claude-cli (claude-haiku-5-5): seen layouts (37) | claude-cli (claude-haiku-5-5): unseen layouts (23) |
|---|---|---|---|---|
| Creditor name | 37/37 (100%) | 16/23 (70%) | 37/37 (100%) | 23/23 (100%) |
| IBAN | 37/37 (100%) | 22/23 (96%) | 37/37 (100%) | 23/23 (100%) |
| BIC | 37/37 (100%) | 17/23 (74%) | 37/37 (100%) | 23/23 (100%) |
| Amount | 37/37 (100%) | 7/23 (30%) | 37/37 (100%) | 23/23 (100%) |
| Currency | 37/37 (100%) | 23/23 (100%) | 37/37 (100%) | 23/23 (100%) |
| Due date | 37/37 (100%) | 7/23 (30%) | 37/37 (100%) | 23/23 (100%) |
| Remittance reference | 37/37 (100%) | 9/23 (39%) | 36/37 (97%) | 21/23 (91%) |
| **All 7 fields right** | **37/37 (100%)** | **0/23 (0%)** | **36/37 (97%)** | **21/23 (91%)** |

| Hard case (invoices) | rules | claude-cli (claude-haiku-5-5) |
|---|---|---|
| `accented_name` (6) | 3/6 | 6/6 |
| `balance_due` (4) | 1/4 | 4/4 |
| `decimal_comma` (40) | 23/40 | 37/40 |
| `delivery_date` (6) | 4/6 | 6/6 |
| `greek` (5) | 5/5 | 4/5 |
| `iban_compact` (8) | 5/8 | 8/8 |
| `iban_irregular_spacing` (6) | 6/6 | 6/6 |
| `iban_line_break` (4) | 3/4 | 3/4 |
| `missing_bic` (6) | 5/6 | 6/6 |
| `no_legal_form` (4) | 4/4 | 4/4 |
| `non_eur` (4) | 4/4 | 4/4 |
| `reference_is_invoice_number` (8) | 5/8 | 8/8 |
| `rf_reference` (16) | 10/16 | 14/16 |
| `terms_only` (6) | 4/6 | 6/6 |
| `two_accounts` (4) | 4/4 | 4/4 |
| `two_dates` (14) | 14/14 | 14/14 |
| `unseen_layout` (23) | 0/23 | 21/23 |

- claude-haiku-5-5: 60 invoices, 2,451 input + 627 output tokens per invoice, $0.030 at list price in all, 5.0 s per invoice

## The same 60 invoices as degraded images

The model reads the image itself (no text layer, no OCR). Same labels, same prompt. Ranges are 95% Wilson intervals.

| Input | rules | claude-cli (claude-haiku-5-5) |
|---|---|---|
| Text PDF (clean, text layer) | **37/60 (49-73%)** | **57/60 (86-98%)** |
| Scan (150 dpi grey, JPEG) | n/a | **59/60 (91-100%)** |
| Photo (120 dpi colour, skewed) | n/a | **53/60 (78-94%)** |

| If every extraction went to the bank (60 invoices) | claude-cli (claude-haiku-5-5): text | claude-cli (claude-haiku-5-5): scan | claude-cli (claude-haiku-5-5): photo |
|---|---|---|---|
| Paid, all 7 fields right | 53 | 55 | 49 |
| Paid with a wrong field | 1 | 0 | 4 |
| ... of which a wrong amount or IBAN | 0 | 0 | 1 |
| Held for review: a field not found | 0 | 0 | 1 |
| Held for review: a value failed a check | 2 | 1 | 2 |
| Not euro: refused | 4 | 4 | 4 |
| Not euro: paid anyway | 0 | 0 | 0 |

| Field | claude-cli (claude-haiku-5-5): text | claude-cli (claude-haiku-5-5): scan | claude-cli (claude-haiku-5-5): photo |
|---|---|---|---|
| Creditor name | 60/60 (94-100%) | 60/60 (94-100%) | 60/60 (94-100%) |
| IBAN | 60/60 (94-100%) | 60/60 (94-100%) | 58/60 (89-99%) |
| BIC | 60/60 (94-100%) | 60/60 (94-100%) | 57/60 (86-98%) |
| Amount | 60/60 (94-100%) | 60/60 (94-100%) | 59/60 (91-100%) |
| Currency | 60/60 (94-100%) | 60/60 (94-100%) | 60/60 (94-100%) |
| Due date | 60/60 (94-100%) | 60/60 (94-100%) | 60/60 (94-100%) |
| Remittance reference | 57/60 (86-98%) | 59/60 (91-100%) | 58/60 (89-99%) |
| **All 7 fields right** | **57/60 (86-98%)** | **59/60 (91-100%)** | **53/60 (78-94%)** |
| Pay or refuse (euro only) | 60/60 (94-100%) | 60/60 (94-100%) | 60/60 (94-100%) |

Every miss on the image tracks:

| Input | Invoice | Field | Wanted | Got |
|---|---|---|---|---|
| claude-cli (claude-haiku-5-5): scan | inv-028 | Remittance reference | `RF1934018891` | `RF193401158891` |
| claude-cli (claude-haiku-5-5): photo | inv-017 | BIC | `OQQWATSZB12` | `OQGWATSZB12` |
| claude-cli (claude-haiku-5-5): photo | inv-024 | BIC | `KQMCBEL9` | `KQMCBEBL9` |
| claude-cli (claude-haiku-5-5): photo | inv-024 | Remittance reference | `CUST 7407 / R007274` | `R007274` |
| claude-cli (claude-haiku-5-5): photo | inv-027 | IBAN | `AT553024421492106686` | `None` |
| claude-cli (claude-haiku-5-5): photo | inv-029 | Remittance reference | `CUST 6381 / R006137` | `CUST-6381/R006137` |
| claude-cli (claude-haiku-5-5): photo | inv-036 | IBAN | `LU881573334704844989` | `LU81573334704844989` |
| claude-cli (claude-haiku-5-5): photo | inv-038 | BIC | `RBRIDEV3B12` | `RBRIDEV3812` |
| claude-cli (claude-haiku-5-5): photo | inv-056 | Amount | `20716.63` | `20715.63` |

- scan: claude-haiku-5-5: 60 invoices, 4,997 input + 676 output tokens per invoice, $0.042 at list price in all, 4.2 s per invoice
- photo: claude-haiku-5-5: 60 invoices, 4,019 input + 751 output tokens per invoice, $0.045 at list price in all, 4.4 s per invoice
