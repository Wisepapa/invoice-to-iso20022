# Extraction eval: 60 synthetic invoices (eval set)

| Field | rules |
|---|---|
| Creditor name | 53/60 (88%) |
| IBAN | 59/60 (98%) |
| BIC | 54/60 (90%) |
| Amount | 44/60 (73%) |
| Currency | 60/60 (100%) |
| Due date | 44/60 (73%) |
| Remittance reference | 46/60 (77%) |
| **All 7 fields right** | **37/60 (62%)** |
| Pay or refuse (euro only) | 60/60 (100%) |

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

| Hard case (invoices) | rules |
|---|---|
| `accented_name` (6) | 3/6 |
| `balance_due` (4) | 1/4 |
| `decimal_comma` (40) | 23/40 |
| `delivery_date` (6) | 4/6 |
| `greek` (5) | 5/5 |
| `iban_compact` (8) | 5/8 |
| `iban_irregular_spacing` (6) | 6/6 |
| `iban_line_break` (4) | 3/4 |
| `missing_bic` (6) | 5/6 |
| `no_legal_form` (4) | 4/4 |
| `non_eur` (4) | 4/4 |
| `reference_is_invoice_number` (8) | 5/8 |
| `rf_reference` (16) | 10/16 |
| `terms_only` (6) | 4/6 |
| `two_accounts` (4) | 4/4 |
| `two_dates` (14) | 14/14 |
| `unseen_layout` (23) | 0/23 |
