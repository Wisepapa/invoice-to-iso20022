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

## Photo comparison: holdout (seed 20261129; first read after every setting was frozen)

| Photo read by | All 7 right (95% range) | Paid right | Paid with a wrong field | ... wrong amount or IBAN | Held for review | Not euro: refused | Cost for 60 at list price | Seconds per invoice |
|---|---|---|---|---|---|---|---|---|
| Haiku, one read | 55/60 (82-96%) | 51 | 4 | 0 | 1 | 4 | $0.045 | 4.3 |
| Haiku, two reads | 53/60 (78-94%) | 49 | 0 | 0 | 7 | 4 | $0.115 | 9.2 |
| Sonnet, one read | 50/60 (72-91%) | 46 | 1 | 0 | 9 | 4 | $0.635 | 2.6 |

Every miss, by configuration:

| Input | Invoice | Field | Wanted | Got |
|---|---|---|---|---|
| Haiku, one read: photo | inv-012 | Creditor name | `Τεχνική Ιονίου Α.Ε.` | `Τεχνική Ioviou Α.Ε.` |
| Haiku, one read: photo | inv-021 | Remittance reference | `CUST 5116 / INV-2026-2709` | `CUST.5116/INV-2026-2709` |
| Haiku, one read: photo | inv-036 | IBAN | `IE54QQGN88363310395004` | `IE54QQGN68363310395004` |
| Haiku, one read: photo | inv-037 | BIC | `XBSIBEN5` | `XBSIBENS` |
| Haiku, one read: photo | inv-053 | Remittance reference | `Τιμολόγιο ΤΠΥ-1982` | `ΤΠΥ-1982` |
| Haiku, two reads: photo | inv-012 | Creditor name | `Τεχνική Ιονίου Α.Ε.` | `(reads disagree)` |
| Haiku, two reads: photo | inv-015 | Creditor name | `Τυπογραφεία Ιονίου Α.Ε.` | `(reads disagree)` |
| Haiku, two reads: photo | inv-021 | Remittance reference | `CUST 5116 / INV-2026-2709` | `(reads disagree)` |
| Haiku, two reads: photo | inv-035 | BIC | `WEGQATX6XXX` | `(reads disagree)` |
| Haiku, two reads: photo | inv-037 | BIC | `XBSIBEN5` | `(reads disagree)` |
| Haiku, two reads: photo | inv-049 | Creditor name | `Τεχνική Ολύμπου Ι.Κ.Ε.` | `(reads disagree)` |
| Haiku, two reads: photo | inv-053 | Creditor name | `Τυπογραφεία Μεσογείου Ι.Κ.Ε.` | `(reads disagree)` |
| Haiku, two reads: photo | inv-053 | Remittance reference | `Τιμολόγιο ΤΠΥ-1982` | `ΤΠΥ-1982` |
| Sonnet, one read: photo | inv-006 | IBAN | `DE54816773088284384872` | `DE56481677308828438472` |
| Sonnet, one read: photo | inv-016 | Remittance reference | `RF8144175002692205` | `RF81441750026922​05` |
| Sonnet, one read: photo | inv-025 | Remittance reference | `RF934159102439439` | `RF93415910243943​9` |
| Sonnet, one read: photo | inv-026 | BIC | `NDILBEY2XXX` | `NDIBEY2XXX` |
| Sonnet, one read: photo | inv-026 | Remittance reference | `RF5051939774344602` | `RF50519397743446​02` |
| Sonnet, one read: photo | inv-035 | BIC | `WEGQATX6XXX` | `WEGOATX6XXX` |
| Sonnet, one read: photo | inv-041 | IBAN | `AT210229249829582909` | `AT212298249829582909` |
| Sonnet, one read: photo | inv-048 | IBAN | `AT635648073485902849` | `AT63564807348590284​9` |
| Sonnet, one read: photo | inv-050 | IBAN | `LU589964245629723776` | `LU89964245629727 3776` |
| Sonnet, one read: photo | inv-051 | Remittance reference | `RF0948268388073952` | `RF09482683880739​52` |
| Sonnet, one read: photo | inv-054 | IBAN | `GR9314322307810253831279111` | `GR9314323078102538312791 11` |

What the merge did where the two reads differed:

| Invoice | Field | Read 1 | Read 2 | Merge | Taken | Wanted |
|---|---|---|---|---|---|---|
| inv-012 | Creditor name | `Τεχνική Ioviou Α.Ε.` | `Τεχνική Ioviou A.E.` | disagreed | `(reads disagree)` | `Τεχνική Ιονίου Α.Ε.` |
| inv-015 | Creditor name | `Τυπογραφεία Ιονίου Α.Ε.` | `Τυπογραφείο Ιονίου Α.Ε.` | disagreed | `(reads disagree)` | `Τυπογραφεία Ιονίου Α.Ε.` |
| inv-021 | Remittance reference | `CUST.5116/INV-2026-2709` | `CUST5116/INV-2026-2709` | disagreed | `(reads disagree)` | `CUST 5116 / INV-2026-2709` |
| inv-035 | BIC | `WEGQATX6XXX` | `WEGOATX6XXX` | disagreed | `(reads disagree)` | `WEGQATX6XXX` |
| inv-036 | IBAN | `IE54QQGN68363310395004` | `IE54QQGN88363310395004` | read2 | `IE54QQGN88363310395004` | `IE54QQGN88363310395004` |
| inv-037 | BIC | `XBSIBENS` | `XBSIBEN5` | disagreed | `(reads disagree)` | `XBSIBEN5` |
| inv-044 | Remittance reference | `RF1104506720075` | `RF110450672075` | read1 | `RF1104506720075` | `RF1104506720075` |
| inv-049 | Creditor name | `Τεχνική Ολύμπου Ι.Κ.Ε.` | `Τεχνική Ολύμπου I.K.E.` | disagreed | `(reads disagree)` | `Τεχνική Ολύμπου Ι.Κ.Ε.` |
| inv-053 | Creditor name | `Τυπογραφεία Μεσογείου Ι.Κ.Ε.` | `Τυπογραφεία Μεσογείου I.K.E.` | disagreed | `(reads disagree)` | `Τυπογραφεία Μεσογείου Ι.Κ.Ε.` |

## Photo comparison: eval set (ideas informed by these misses: the misses were seen first)

| Photo read by | All 7 right (95% range) | Paid right | Paid with a wrong field | ... wrong amount or IBAN | Held for review | Not euro: refused | Cost for 60 at list price | Seconds per invoice |
|---|---|---|---|---|---|---|---|---|
| Haiku, one read | 53/60 (78-94%) | 49 | 4 | 1 | 3 | 4 | $0.045 | 4.4 |
| Haiku, two reads | 53/60 (78-94%) | 49 | 2 | 0 | 5 | 4 | $0.114 | 9.3 |
| Sonnet, one read | 53/60 (78-94%) | 50 | 2 | 0 | 4 | 4 | $0.655 | 2.8 |

Every miss, by configuration:

| Input | Invoice | Field | Wanted | Got |
|---|---|---|---|---|
| Haiku, one read: photo | inv-017 | BIC | `OQQWATSZB12` | `OQGWATSZB12` |
| Haiku, one read: photo | inv-024 | BIC | `KQMCBEL9` | `KQMCBEBL9` |
| Haiku, one read: photo | inv-024 | Remittance reference | `CUST 7407 / R007274` | `R007274` |
| Haiku, one read: photo | inv-027 | IBAN | `AT553024421492106686` | `None` |
| Haiku, one read: photo | inv-029 | Remittance reference | `CUST 6381 / R006137` | `CUST-6381/R006137` |
| Haiku, one read: photo | inv-036 | IBAN | `LU881573334704844989` | `LU81573334704844989` |
| Haiku, one read: photo | inv-038 | BIC | `RBRIDEV3B12` | `RBRIDEV3812` |
| Haiku, one read: photo | inv-056 | Amount | `20716.63` | `20715.63` |
| Haiku, two reads: photo | inv-017 | BIC | `OQQWATSZB12` | `(reads disagree)` |
| Haiku, two reads: photo | inv-017 | Remittance reference | `CUST 5421 / INV-2026-7489` | `(reads disagree)` |
| Haiku, two reads: photo | inv-024 | Remittance reference | `CUST 7407 / R007274` | `R007274` |
| Haiku, two reads: photo | inv-029 | Remittance reference | `CUST 6381 / R006137` | `CUST-6381/R006137` |
| Haiku, two reads: photo | inv-038 | BIC | `RBRIDEV3B12` | `(reads disagree)` |
| Haiku, two reads: photo | inv-044 | Remittance reference | `CUST 6075 / INV-2026-1729` | `(reads disagree)` |
| Haiku, two reads: photo | inv-050 | Creditor name | `Μεταφορές Ιονίου Α.Ε.` | `(reads disagree)` |
| Haiku, two reads: photo | inv-050 | Remittance reference | `Τιμολόγιο ΤΠΥ-0297` | `(reads disagree)` |
| Haiku, two reads: photo | inv-056 | Amount | `20716.63` | `(reads disagree)` |
| Sonnet, one read: photo | inv-004 | Remittance reference | `RF7113461857625139` | `RF71134618576251​39` |
| Sonnet, one read: photo | inv-016 | IBAN | `NL82VJNF5292149012` | `NL82VJNF529214901​2` |
| Sonnet, one read: photo | inv-020 | Remittance reference | `RF055332344995` | `RF0553323449995` |
| Sonnet, one read: photo | inv-024 | BIC | `KQMCBEL9` | `KOMCBEL9` |
| Sonnet, one read: photo | inv-036 | IBAN | `LU881573334704844989` | `LU815733347048449​89` |
| Sonnet, one read: photo | inv-050 | Remittance reference | `Τιμολόγιο ΤΠΥ-0297` | `ΤΠΥ-0297` |
| Sonnet, one read: photo | inv-054 | IBAN | `GR3884498417646173185411834` | `GR38844984176461731854411834` |

What the merge did where the two reads differed:

| Invoice | Field | Read 1 | Read 2 | Merge | Taken | Wanted |
|---|---|---|---|---|---|---|
| inv-017 | BIC | `OQGWATSZB12` | `OQQWATSZB12` | disagreed | `(reads disagree)` | `OQQWATSZB12` |
| inv-017 | Remittance reference | `CUST5421/INV-2026-7489` | `INV-2026-7489` | disagreed | `(reads disagree)` | `CUST 5421 / INV-2026-7489` |
| inv-020 | Remittance reference | `RF055332344995` | `RF05533234495` | read1 | `RF055332344995` | `RF055332344995` |
| inv-024 | BIC | `KQMCBEBL9` | `KQMCBEL9` | read2 | `KQMCBEL9` | `KQMCBEL9` |
| inv-027 | IBAN | `None` | `AT553024421492106686` | read2 | `AT553024421492106686` | `AT553024421492106686` |
| inv-036 | IBAN | `LU81573334704844989` | `LU881573334704844989` | read2 | `LU881573334704844989` | `LU881573334704844989` |
| inv-038 | BIC | `RBRIDEV3812` | `RBRIDEV3B12` | disagreed | `(reads disagree)` | `RBRIDEV3B12` |
| inv-044 | Remittance reference | `CUST6075/INV-2026-1729` | `INV-2026-1729` | disagreed | `(reads disagree)` | `CUST 6075 / INV-2026-1729` |
| inv-050 | Creditor name | `Μεταφορές Ιονίου Α.Ε.` | `Μεταφορές Ioniou Α.Ε.` | disagreed | `(reads disagree)` | `Μεταφορές Ιονίου Α.Ε.` |
| inv-050 | Remittance reference | `ΤιμολόγιοΤΠΥ-0297` | `ΤΠΥ-0297` | disagreed | `(reads disagree)` | `Τιμολόγιο ΤΠΥ-0297` |
| inv-056 | Amount | `20715.63` | `20716.63` | disagreed | `(reads disagree)` | `20716.63` |
