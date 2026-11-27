# SEPA Credit Transfer standards: primary sources (27 Nov 2026)

Every fact below comes from a document opened on europeanpaymentscouncil.eu (EPC). "PDF p." is the PDF page
number; the IGs print a footer number one lower (PDF p. 10 = "Page 9"). "Not found" means not confirmed from an
opened EPC or iso20022.org document. Scope: SEPA Credit Transfer (SCT) only, not SCT Inst.

Documents opened (all downloaded from europeanpaymentscouncil.eu, kept outside the repo):

| Short name | Document | URL |
|---|---|---|
| RB | EPC125-05, SCT Rulebook, 2025 Version 1.2 (103 pages) | https://www.europeanpaymentscouncil.eu/sites/default/files/kb/file/2026-09/EPC125-05%202025%20SCT%20Rulebook%20version%201.2.pdf |
| C2PSP | EPC132-08, SCT Customer-to-PSP IGs, 2025 Version 1.0 | https://www.europeanpaymentscouncil.eu/sites/default/files/kb/file/2026-09/EPC132-08%20SCT%20C2PSP%20IG%202025%20V1.0.pdf |
| IPSP | EPC115-06, SCT Inter-PSP IGs, 2025 Version 1.0 | https://www.europeanpaymentscouncil.eu/sites/default/files/kb/file/2026-09/EPC115-06%20SCT%20Inter-PSP%20IG%202025%20V1.0.pdf |
| ECS | EPC217-08, SEPA Requirements for an Extended Character Set, Best Practices, v1.1 | https://www.europeanpaymentscouncil.eu/sites/default/files/KB/files/EPC217-08%20Draft%20Best%20Practices%20SEPA%20Requirements%20for%20Character%20Set%20v1.1.pdf |
| ECS-XLS | EPC217-08 SEPA Conversion Table (.xls, 235,008 bytes) | https://www.europeanpaymentscouncil.eu/sites/default/files/KB/files/EPC217-08-SEPA-Conversion-Table.xls |

## 1. Rulebook version in force, implementation guidelines, message versions

**Rulebook in force on 27 Nov 2026**
- "EPC125-05 / 2025 Version 1.2 / Date issued: 30 September 2026 / Date effective: 30 September 2026" (RB, PDF p. 1).
- Version 1.2 changes only the address message element: the EPC delayed the end date of the unstructured address
  format (previously 15 Nov 2026) to a date still to be defined; "No other changes have been made to this Rulebook
  version" (RB, PDF p. 1). The change history is in Annex IV (RB, table of contents, PDF p. 2).
- Rulebook page: https://www.europeanpaymentscouncil.eu/document-library/rulebooks/2025-sepa-credit-transfer-rulebook-version-12
  (states v1.2 "takes effect on 30 September 2026").

**Implementation guidelines**
- Customer-to-PSP IG: "EPC132-08 / 2025 Version 1.0 / Date issued: 28 November 2024 / Date effective: 5 October 2025"
  (C2PSP, PDF p. 1). The PDF was re-published on 30 Sep 2026 with an "Important update" box: the unstructured
  address end date is delayed and "any reference to the 22 November 2026 deadline in this document should be
  disregarded" (PDF p. 1). The IG page lists "v.1.0 06 Oct 25" and says it is based on rulebook version 1.2, in effect
  30 September 2026: https://www.europeanpaymentscouncil.eu/document-library/implementation-guidelines/sepa-credit-transfer-customer-psp-implementation-1
- Inter-PSP IG: "EPC115-06 / 2025 Version 1.0 / Date issued: 28 November 2024 / Date effective: 5 October 2025"
  (IPSP, PDF p. 1), same 30 Sep 2026 update box. IG page: https://www.europeanpaymentscouncil.eu/document-library/implementation-guidelines/sepa-credit-transfer-inter-psp-implementation-1
  (that page says "30 September 2025" in one sentence, which looks like a typo for 2026; the PDFs and the rulebook say 2026).
- The cover abstracts of both IGs say they implement "Version 1.1 of the 2025" rulebook (C2PSP and IPSP, PDF p. 1),
  while the IG web pages say version 1.2. The IG text itself was not re-issued under a new number.
- Both IGs are "based on the 2019 message version of the ISO 20022 standard" (C2PSP and IPSP, PDF p. 1).
- Mandatory: "The Guidelines for the customer-to-PSP and PSP-to-customer XML message standards are mandatory" (C2PSP, PDF p. 5).

**ISO 20022 message versions named by the IGs**

| Message | Version | Source |
|---|---|---|
| pain.001 customer credit transfer initiation | pain.001.001.09 | C2PSP s.2.1.1, PDF p. 11 (table in s.1, PDF p. 5) |
| pain.002 customer payment status report (reject) | pain.002.001.10 | C2PSP s.2.2.1, PDF p. 42 |
| pacs.008 FI to FI customer credit transfer | pacs.008.001.08 | IPSP s.2.1.1, PDF p. 13 |
| pacs.002 FI to FI payment status report (reject) | pacs.002.001.10 | IPSP s.2.3.1, PDF p. 58 |
| pacs.004 payment return (return, and positive answer to a recall) | pacs.004.001.09 | IPSP s.2.2.1, PDF p. 42; s.2.6.1, PDF p. 91 |
| camt.056 payment cancellation request (recall, request for recall) | camt.056.001.08 | IPSP s.2.4.1, PDF p. 70; s.2.8.1, PDF p. 114 |
| camt.029 resolution of investigation (negative answer) | camt.029.001.09 | IPSP s.2.5.1, PDF p. 80; s.2.9.1, PDF p. 124 |

Other inter-PSP messages in the same IG (not asked): pacs.028.001.03 (status request, s.2.7.1, PDF p. 106),
camt.027.001.07 and camt.087.001.06 (listed on PDF p. 7).

## 2. Validator rules from the C2PSP IG (pain.001.001.09)

Index numbers (2.x) are the IG's own message element numbers. Paths are under `CstmrCdtTrfInitn`.

1. **Character set** (C2PSP s.1.4, PDF p. 10). Support is required for exactly these Latin characters:
   `a-z`, `A-Z`, `0-9`, `/ - ? : ( ) . , '` and `+`, and space. UTF-8 is allowed by ISO, and bilateral agreements may add
   characters.
2. **References and identifiers** (C2PSP s.1.4, PDF p. 10): content limited to the Latin set above, must not start or
   end with `/`, must not contain `//`. EPC217-08 PDF p. 9-10 applies this to Message Id, Payment Information Id,
   Instruction Id, End-to-End Id and similar identifiers.
3. **Empty elements are not allowed** (C2PSP s.1.3, PDF p. 9).
4. **Message Id** `GrpHdr/MsgId` (1.1, PDF p. 12): 1..1, Max35Text, SEPA length 1..35. ISO usage: unique per instructed
   party for a pre-agreed period. Payment Information Id `PmtInf/PmtInfId` (2.1, PDF p. 14): 1..35.
5. **End-to-End Id** `PmtId/EndToEndId` (2.81, PDF p. 26): attribute AT-T014, 1..1, 1..35 characters.
   Instruction Id (2.80): 1..35. UETR (2.82) optional.
6. **Number of transactions** `NbOfTxs` at group level (1.4, PDF p. 12) and payment-information level (2.4, PDF p. 14):
   mandatory, pattern `[0-9]{1,15}`; "validation of this data element depends on pre-agreed customer-to-PSP conditions".
7. **Control sum** `CtrlSum` at group level (1.5, PDF p. 13) and payment-information level (2.5, PDF p. 15): mandatory,
   "The fractional part has a maximum of two digits", FractDigits 2, TotalDigits 18; validation depends on pre-agreed
   conditions. ISO definition: "Total of all individual amounts included in the message, irrespective of currencies".
   The IG does not say more about how the sum is checked.
8. **Amount** `InstdAmt` (2.95, PDF p. 28): attribute AT-T002; "Only 'EUR' is allowed"; "Amount must be 0.01 or more and
   999999999.99 or less"; fractional part maximum two digits (FractDigits 2, TotalDigits 18, inclusive 0.01 .. 999999999.99).
   Rulebook AT-T002 gives the same range and forbids 0,00 (RB, PDF p. 59).
9. **Currency**: EUR only, see rule 8 (the currency is the `Ccy` attribute of `InstdAmt`).
10. **Debtor and creditor IBAN** (2.46-2.47, PDF p. 20; creditor PDF p. 34): "Only IBAN is allowed"; AT-D001 / AT-C001;
    pattern `[A-Z]{2,2}[0-9]{2,2}[a-zA-Z0-9]{1,30}`. The IG gives no check-digit rule; not found there.
11. **BIC**: debtor agent BIC is AT-D002 (2.53-2.55, PDF p. 22): either `BICFI` or `Other/Identification` must be used,
    and for `Other` only "NOTPROVIDED" is allowed (2.61, PDF p. 23). Creditor agent AT-C002 (PDF p. 30): "Only 'BICFI'
    is allowed. If the BIC is not indicated 'Creditor Agent' structure is not to be used", so the creditor BIC is
    optional. BIC pattern `[A-Z0-9]{4,4}[A-Z]{2,2}[A-Z0-9]{2,2}([A-Z0-9]{3,3}){0,1}` (BIC8 or BIC11 both allowed, s.1.5.1, PDF p. 10).
12. **Names**: Debtor name AT-P001 mandatory, "limited to 70 characters" (2.22, PDF p. 17); Creditor name AT-E001
    mandatory, 70 characters (PDF p. 31); ultimate debtor, ultimate creditor and initiating party names 70 (PDF p. 13, 24, 36).
13. **Requested execution date** `PmtInf/ReqdExctnDt` (2.17-2.19, PDF p. 17): attribute AT-T013, 1..1, choice of `Dt`
    (ISODate) or `DtTm`. The IG adds no further SEPA rule (no past-date or future-window rule found in the IG);
    the rulebook describes it as the date requested for commencing execution (RB, PDF p. 60).
14. **Service level** `PmtTpInf/SvcLvl/Cd` (2.9 PDF p. 15; 2.86 PDF p. 27): AT-T001, "Only 'SEPA' is allowed"; usage
    recommended, one occurrence; `PmtTpInf` must be present at payment-information level or at transaction level
    (2.6, 2.83). **Charge bearer** `ChrgBr` (2.75 PDF p. 25; 2.98 PDF p. 28): "Only 'SLEV' is allowed", recommended at
    payment-information level. Payment method `PmtMtd` (2.2, PDF p. 14): only "TRF".
15. **Remittance** `RmtInf` (2.164, PDF p. 38): AT-T009, "Either 'Structured' or 'Unstructured' may be present", so the
    two are mutually exclusive. `Ustrd` (2.165): only one occurrence, Max140Text, SEPA length 1..140. `Strd` (2.166): only
    one occurrence, and the tags plus data inside `Strd` (excluding `<Strd>` and `</Strd>`) "do not exceed 140 characters".
    **Creditor reference** `CdtrRefInf` (2.169, PDF p. 39): when present, both `Tp` (2.170) and `Ref` must be present; the
    debtor PSP is not obliged to validate it. `Tp/CdOrPrtry/Cd`: "Only 'SCOR' is allowed" (PDF p. 39). `Tp/Issr` (2.174,
    PDF p. 40): mandatory if the reference is issued by a known institution, e.g. "ISO" for a RF Creditor Reference
    (ISO 11649). `Ref` (2.175, PDF p. 40): 1..35; "RF Creditor Reference must be used (ISO 11649) in case 'ISO' is
    mentioned under 'Issuer'"; a receiving PSP "is not required to validate" the check digit.

Other limits from the same IG: address lines max 70, up to 2 `AdrLine`; town name 35; post code 16; building
number 16; `Ctry` pattern `[A-Z]{2,2}` (PDF p. 18-19). Purpose code "RRCT" must be used for a transfer back of an earlier
SCT (PDF p. 11 and 37). Postal address rules (structured, hybrid, unstructured) are at 2.23 (PDF p. 18) and PDF p. 31;
unstructured addresses stay supported after the 30 Sep 2026 update.

## 3. EPC217-08 and Greek to Latin

- Document: "EPC217-08 Version 1.1", cover date "18 December 2012" but its document table says "Date of Issue 18 December 2009",
  approved by the EPC Plenary 16 Dec 2009 (ECS, PDF p. 1). The EPC page marks it "Unversioned 28 Oct 13".
  The file name says "Draft". It is old; the current SCT IG character set is in section 2, rule 1.
- **The PDF itself contains no conversion table.** It points to a spreadsheet (ECS, s.6.1, PDF p. 7): "EPC217-08_SEPA_Conversion
  Table V_10.xls". The spreadsheet was downloaded from the EPC site (URL above; sheet "Tabelle1", 1,099 rows; last saved
  21 Dec 2009). The table "is based on international rules for romanisation, in particular ISO 9 and ISO 843 and input
  of the Greek community" (ECS, s.6.1, PDF p. 7).
- **General rules** (ECS s.5, PDF p. 6-7; s.6.1, PDF p. 7-8):
  - The receiver should process text as received; only if it cannot, it applies the SEPA conversion table. A receiver may
    reject only when a character is not in the conversion table (PDF p. 7).
  - Red entries (outside the extended set, e.g. Chinese, Arabic) may be a reject reason or "be replaced by a full stop
    (U+002E)" (PDF p. 8). In the table, "NA" means conversion not possible, "." means no equivalent so use a full stop.
  - The table aims at one-to-one conversion; where one letter becomes several (e.g. TH), a warning is given and
    senders should count the converted length (PDF p. 8).
  - Five XML special characters must be escaped: `&amp; &lt; &gt; &quot; &apos;` (s.6.2, PDF p. 9). Best-practice
    substitutes for characters outside the restricted set: `@` -> `(at)`, `&` -> `+`, `_` -> `-`, euro sign -> `E` (PDF p. 9).
  - Identifiers and reference elements must stay in the restricted Latin set, must not start or end with `/` and
    must not contain `//` (s.6.3, PDF p. 9-10). Names, addresses and free text may carry local-language characters.
- **Greek mapping** (ECS-XLS, column "conversion to EPC Basic Character Set", rows U+0386 to U+03CE; the long-term column
  keeps all of these letters unchanged):

| Greek | Latin | | Greek | Latin | | Greek | Latin |
|---|---|---|---|---|---|---|---|
| Α α | A a | | Ι ι | I i | | Ρ ρ | R r |
| Β β | V v | | Κ κ | K k | | Σ σ ς | S s s |
| Γ γ | G g | | Λ λ | L l | | Τ τ | T t |
| Δ δ | D d | | Μ μ | M m | | Υ υ | Y y |
| Ε ε | E e | | Ν ν | N n | | Φ φ | F f |
| Ζ ζ | Z z | | Ξ ξ | X x | | Χ χ | CH ch |
| Η η | I i | | Ο ο | O o | | Ψ ψ | PS ps |
| Θ θ | TH th | | Π π | P p | | Ω ω | O o |

  Accented and dialytika forms map to the base letter: ά Ά a/A, έ Έ e/E, ή Ή i/I, ί Ί i/I, ό Ό o/O, ύ y (Ύ Y), ώ o (Ώ O),
  ϊ Ϊ i/I, ϋ Ϋ y/Y, ΐ i, ΰ y. Final sigma ς maps to s. Converted to "." (full stop): Greek symbol forms U+03D0-U+03F3,
  archaic letters (heta, digamma, koppa, sampi, stigma), tonos U+0384, dialytika tonos U+0385, ano teleia U+0387, Greek
  question mark U+037E, and all combining marks U+0300-U+036F. The only one-to-many entries are Θ, Χ, Ψ and their lower
  case. Because Η maps to I, Β to V and Ω to O, the mapping is not reversible.

- **The code against the table.** `src/invoice2iso/sepa/charset.py` writes the conversion as rules, and
  `scripts/check_epc217.py` compares it with every row of the downloaded spreadsheet. Result on 27 Nov 2026: 982 rows
  agree, 101 are wider on purpose (the table gives a full stop for letters with a macron, caron, horn and similar; the code
  keeps the base letter, which is valid Latin and keeps a name readable), 4 have no conversion in the table, 2 follow the
  s.6.2 sender rule (`@` -> `(at)`, `&` -> `+`) where column D differs, and **0 differ**.

## 4. R-transactions: reason codes, code sets, time limits

The rulebook lists reasons in words (AT-R004, AT-R051, AT-R071, RB PDF p. 64-67, s.4.6.1) and says the document
"Guidance on reason codes for SEPA Credit Transfer R-transactions" (EPC135-18, listed RB PDF p. 6, reference [15])
"prescribes which ISO code should be used". EPC135-18 was not opened. The IGs map the reasons to ISO codes themselves:

**Reject (pacs.002.001.10, attribute AT-R004)**. Element `FIToFIPmtStsRpt/.../StsRsnInf/Rsn/Cd`, type
`ExternalStatusReason1Code`, length 1..4 (IPSP PDF p. 61 and p. 63). Mapping table (IPSP s.2.3.2, PDF p. 69):
AC01, AG02 (operation/transaction code incorrect), AM05, ED05 (settlement failed), ERIN, FF01 (invalid file format),
MS03, RC01, RR01, RR02, RR03, RR04, TM01 (cut-off), DNOR (debtor PSP not registered), CNOR (creditor PSP not registered).
The customer-side reject (pain.002.001.10, type `ExternalStatusReason1Code`, C2PSP PDF p. 45-46) uses the same list plus
CERI and NERI (C2PSP s.2.2.2, PDF p. 54); the C2PSP IG adds "Other ISO codes may be used when the Debtor PSP has rejected
the message". Status code "RJCT" must be used (C2PSP PDF p. 42; IPSP PDF p. 58).

**Return (pacs.004.001.09, AT-R004)**. Element `PmtRtr/TxInf/RtrRsnInf/Rsn/Cd`, type `ExternalReturnReason1Code`, length 1..4
(IPSP PDF p. 52). Mapping table (IPSP s.2.2.2, PDF p. 57): AC01, AC04, AC06, AG01, AG02, AM05, BE04, CNOR, ERIN, MD07,
MS02, MS03, RC01, RR01, RR02, RR03, RR04.

**Recall (camt.056.001.08, AT-R051)**. `CxlRsnInf/Rsn/Cd`, type `ExternalCancellationReason1Code`. "Only "DUPL", "TECH" or
"FRAD" are allowed" (IPSP PDF p. 75). Rulebook: duplicate sending, technical problems, fraudulent origination, plus
"Request for status update" (RB PDF p. 66).

**Request for recall by the originator (camt.056.001.08, AT-R071)**: "Only "AC03", "AM09" or "CUST" are allowed"
(IPSP PDF p. 119), same type `ExternalCancellationReason1Code`. Rulebook list: wrong beneficiary account, wrong amount,
by request of the originator, status update (tracer) (RB PDF p. 66-67).

**Negative answer to a recall (camt.029.001.09, AT-R057)**. `CxlStsRsnInf/Rsn/Cd`, type
`ExternalPaymentCancellationRejection1Code`. "Only "AC04", "AM04", ARDT", "CUST", "LEGL", "NOAS" or "NOOR" are allowed"
(IPSP PDF p. 85; the IG's own quote marks are inconsistent). **Negative answer to a request for recall by the originator
(AT-R077)**: AC04, AM04, ARDT, CUST, LEGL, "NOAR" or "NOOR" (IPSP PDF p. 129).

**Positive answer to a recall or request for recall** is a pacs.004.001.09 with return reason "Only 'FOCR' is allowed"
(FollowingCancellationRequest), type `ExternalReturnReason1Code` (IPSP PDF p. 101 and 145). The rulebook requires this
message to be used (RB PDF p. 31).

**Time limits** (Banking Business Days unless stated)
- Reject: "should be transmitted on a same day basis and must at the latest be transmitted on the next Banking Business Day"
  (RB s.4.3.2.1, PDF p. 29).
- Return by the Beneficiary PSP: "within three Banking Business Days after Settlement Date" (RB s.4.3.2.2, PDF p. 30).
- Recall (s.4.3.2.3, PDF p. 31): the Originator PSP sends it within 10 Banking Business Days after the execution date
  for "duplicate sending" and "technical problems", within 13 months for "fraudulent originated"; only one recall per
  transaction; the Beneficiary PSP answers within 15 Banking Business Days, and with no answer from the Beneficiary
  sends a negative response with reason "No response from the Beneficiary".
- Request for recall by the Originator (s.4.3.2.4, PDF p. 35-36): the debit date must fall within 13 months before
  receipt of the request; one request per transaction; response within 15 Banking Business Days.
- Inquiry (not asked): answer within 10 Banking Business Days (RB PDF p. 39).

## 5. iso20022.org: XSDs, terms, external code sets

**Result: not reachable from this machine. Nothing in this section was read from an opened iso20022.org page.**
- Every request to www.iso20022.org (home page, /iso-20022-message-definitions, /catalogue-messages,
  /catalogue-messages/iso-20022-messages-archive, /terms-use, external code sets page, robots.txt) returned HTTP 403 and a
  5.3 KB "SWIFT site off-line" page (server header "AkamaiNetStorage"), with plain curl, with browser user agents,
  and through the fetch tool. A request for a guessed XSD path under /sites/default/files returned 404.
  I stopped there and did not try other routes around the block (an attempt to read a third-party archived copy was
  refused by the permission system and is not used).
- Consequently, not found: the XSD download URLs for pain.001.001.09, pacs.008.001.08, pacs.002.001.10, pacs.004.001.09,
  camt.056.001.08, camt.029.001.09 on iso20022.org; the site's terms of use text; the External Code Sets release URL,
  file formats and redistribution terms; and the test downloads of an XSD and of the code set file (error 403).
- Verdict on committing ISO-hosted XSDs or code sets to a public repo: **unclear** (terms text not read). A web search
  snippet (not an opened page, unverified) says the site content may be "used and reproduced freely ... under the ISO 20022
  Intellectual Property Right Policy". Read the live terms page in a browser before deciding.

**What does work: EPC-hosted SEPA XSDs** (downloaded; these are the EPC's restricted "Technical Validation Subsets" of the ISO schemas):
- C2PSP: https://www.europeanpaymentscouncil.eu/sites/default/files/kb/file/2024-11/EPC132-08%20SCT%20C2PSP%20IG%202025%20V1.0%20XSD.zip
  (HTTP 200, 64,555 bytes). Contents: `EPC132-08_2025_V1.0_pain.001.001.09.xsd` (133,318), `..._pain.001.001.09_ERI.xsd`,
  `..._pain.001.001.09_TB.xsd` (transfer back), `..._pain.002.001.10.xsd` (124,070). Namespace `urn:iso:std:iso:20022:tech:xsd:pain.001.001.09`.
- Inter-PSP: https://www.europeanpaymentscouncil.eu/sites/default/files/kb/file/2025-01/EPC115-06%20SCT%20Inter-PSP%20IG%202025%20V1.0%20XSD_0.zip
  (HTTP 200, 272,086 bytes; 23 XSDs). Includes `..._pacs.008.001.08.xsd` (129,064), `..._pacs.002.001.10.xsd`,
  `..._pacs.004.001.09_Return.xsd`, `..._camt.056.001.08_Recall.xsd`, `..._camt.029.001.09_*.xsd` (several variants per case),
  `..._pacs.028.001.03_*.xsd`, `..._camt.027.001.07.xsd`, `..._camt.087.001.06.xsd`.
- EPC's stated disclaimer on both IG pages: "SEPA XSDs are not developed for 'production' purposes, they are to instantiate the
  business rules and restrictions contained in the implementation guidelines in a formal interchange format, sometimes referred
  to as Technical Validation Subsets (TVSs). Production instantiations should refer to the default ISO 20022 namespaces."
- EPC terms printed on the IG PDFs and the rulebook: "Reproduction for non-commercial purposes is authorised, with
  acknowledgement of the source" (C2PSP and IPSP PDF p. 1; RB PDF p. 1; ECS PDF p. 1). No licence text was found inside the
  XSD headers. Verdict for committing EPC XSDs to a public non-commercial learning repo with source acknowledgement:
  **allowed on the face of this sentence**; the "non-commercial" condition would bind anyone reusing the repo commercially.

## 6. IBAN countries and formats in the SEPA scope

**Which countries.** EPC409-09, "EPC list of countries/territories included in the SEPA Payment Schemes' geographical
scope", Version 8.0, "Date issued: 24 December 2025", 7 pages, from
https://www.europeanpaymentscouncil.eu/sites/default/files/kb/file/2025-12/EPC409-09%20EPC%20List%20of%20SEPA%20Scheme%20Countries%20v8.0.pdf
(HTTP 200, 376,370 bytes). Section 5 (PDF p. 3-7) lists 57 countries and territories with their BIC country code, IBAN
country code and currency. They use **42 IBAN country codes**: AD AL AT BE BG CH CY CZ DE DK EE ES FI FR GB GI GR HR HU IE
IS IT LI LT LU LV MC MD ME MK MT NL NO PL PT RO RS SE SI SK SM VA. The French overseas regions and collectivities (GF, GP,
MQ, YT, RE, BL, MF, PM) have their own BIC code but use FR in IBANs; Guernsey, Jersey and the Isle of Man use GB.
Section 3 (PDF p. 3): Montenegro and Albania joined with an earliest operational date of 5 October 2025, North Macedonia
and Moldova on the same date, Serbia from May 2026.

**Lengths and BBAN formats.** The SWIFT IBAN Registry is the source. swift.com returned HTTP 403 (a 5.3 KB HTML page,
the same as iso20022.org in section 5) for both https://www.swift.com/standards/data-standards/iban and the registry
PDF link https://www.swift.com/dsp/resources/documents/iban_registry.pdf, so it was not opened. I did not try other
routes. The values in `src/invoice2iso/iban.py` were read from python-stdnum 2.2 (PyPI wheel
`python_stdnum-2.2-py3-none-any.whl`, file `stdnum/iban.dat`). That file is a parsed copy of the registry: its header
says "generated from iban-registry-v101.txt", "downloaded from https://www.swift.com/node/11971". It holds 89
countries; the code keeps the 42 above. The library is not a dependency; only the formats were copied, as data.
Cross-check: the lengths of the 9 countries the generator uses (AT 20, BE 16, CH 21, DE 22, GB 22, GR 27, IE 22,
LU 20, NL 18) agree with each registry example IBAN in `tests/test_iban.py`.

**What the check does now** (`iban.problem`), in order: IBAN shape; country in the 42; length for that country; BBAN
format (`n` digits, `a` capital letters, `c` either); MOD 97-10 (ISO 13616). The first failure is the reason given.

## 7. What the validator checks (`sepa/rules.py`)

`rules.validate(xml)` runs the EPC XSD first (`EPC132-08_2025_V1.0_pain.001.001.09.xsd`, fetched by `scripts/setup.py`),
then 12 rules the XSD does not carry. The XSD already holds the lengths (Max35Text, Max70Text, Max140Text), the code
`TRF`, and the amount range: its EPC amount type has `minInclusive 0.01`, `maxInclusive 999999999.99` and
`fractionDigits 2` (XSD lines 65-71). Its currency is only `[A-Z]{3}`, and `AdrLine` may repeat twice, so EUR and the
address rules are ours.

| Rule id | Source | Checks |
|---|---|---|
| charset | IG s.1.4 | every text and attribute value uses only the Latin set |
| identifier | IG s.1.4 | MsgId, PmtInfId, InstrId and EndToEndId neither start nor end with `/` and hold no `//` |
| empty | IG s.1.3 | no empty element |
| euro | IG 2.95 | `InstdAmt/@Ccy` is EUR |
| count | IG 1.4, 2.4 | NbOfTxs matches the transactions in the message and in each PmtInf |
| sum | IG 1.5, 2.5 | CtrlSum, when present, matches the amounts in the message and in each PmtInf |
| iban | ISO 13616; EPC409-09 v8.0 | section 6: SEPA country, length, BBAN format, MOD 97-10 |
| debtor-agent | IG 2.54, 2.61 | `DbtrAgt` has a BICFI or `Othr/Id` = NOTPROVIDED |
| remittance | IG 2.164 | Ustrd or Strd, not both |
| structured-140 | IG 2.166 | the tags and data inside `Strd` come to 140 characters or fewer |
| rf | IG 2.174, 2.175; ISO 11649 | Issuer `ISO` if and only if the reference is an RF with valid check digits |
| address | IG 2.23, 2.118 | a structured or hybrid address of the debtor or creditor has TwnNm and Ctry |

Each rule has a test that breaks a valid file so that this rule fires and no other (`tests/test_sepa_rules.py`).

**Interpretations.**
- count and sum: the IG leaves the check to "pre-agreed conditions" (1.4, 1.5). The validator does what a debtor
  PSP would most often do: the declared number and total must match the file.
- structured-140: counted as the XML would be written with no indentation: tags, attributes and trimmed data. The
  IG does not say how whitespace between tags counts.
- rf: the IG says a receiving PSP "is not required to validate" the check digit (2.175). The validator checks it
  anyway, because at this point the file comes from an extractor, not a person.
- address: an unstructured address (only `AdrLine` and `Ctry`) is accepted. Its end date of 22 Nov 2026 was delayed by
  rulebook v1.2 (30 Sep 2026). **Not implemented:** `Ctry` is mandatory in an unstructured address when an agent is in
  a non-EEA SEPA country (2.23, PDF p. 18).

## 8. The interbank lifecycle (`lifecycle.py`, `sepa/pacs008.py`, `sepa/rtx.py`)

Built 27 Nov 2026 to the Inter-PSP IG (EPC115-06 2025 V1.0). Each message is checked against its EPC XSD from
`vendor/epc/interpsp`. The reason codes are those of section 4 (`sepa/reasons.py`), whose meanings were compared with the
IG tables on PDF p. 57, 69, 75, 85 and 101. They are the IG's words, except RR01-RR03, where the IG gives only "Regulatory Reason".

Interpretations:
- **One payment block.** A pacs.008 has one interbank settlement date (IG 2.1 #1.7), while a pain.001 can carry several
  execution dates. So the pacs.008 is built from one block, the first (earliest date).
- **No BIC, no pacs.008.** `CdtrAgt` is 1..1 in the pacs.008 (IG 2.1 #2.87), and pain.001 lets it be absent (C2PSP IG
  2.114). Without a BIC directory those transactions are left out and reported, not routed.
- **Settlement method CLRG** (IG 2.1 #1.9 allows CLRG, INGA, INDA): the camt.056 XSD does not allow INDA, and CLRG is
  the method every R-message allows.
- **Reject originator.** The CSM is identified by name, which IG 2.3 #3.9 allows for a CSM with no BIC. The name is invented.
- **Group status** (IG 2.3 #2.6, "RJCT" or "PART"): PART when one transaction of several is rejected, RJCT when the
  original had one.
- **Recall answers.** The first additional-information line is "ATR053/" and the recall's CxlId (IG 2.5 #4.20, 2.6 #3.35).
  A DUPL or TECH recall carries no additional information (IG 2.4 #4.23, AT-R052).
- **Deadlines.** The reject counts from the pacs.008's creation date; the return and the recall count from the
  settlement date; the answer counts from the recall's date (RB s.4.3.2.1-4.3.2.3, section 4 above).
- **Banking Business Days** are TARGET (T2) open days. The ECB's T2 page
  (https://www.ecb.europa.eu/paym/target/t2/html/index.en.html, read 27 Nov 2026) names the closing days besides
  weekends: 1 January, Good Friday, Easter Monday, 1 May, 25 and 26 December. It gives no years, so `sepa/target.py`
  computes Easter.
- **The story is scripted.** The demo plays every bank: which transaction is rejected, returned or recalled, and with
  which code, is fixed in `lifecycle.py` to show each message once.

## Open items
1. iso20022.org: terms of use, XSD catalogue URLs, External Code Sets (release URL, formats, redistribution) not read.
1b. SWIFT IBAN Registry not opened (403): compare the 42 BBAN formats in `iban.py` with the registry PDF in a browser.
2. EPC135-18 (reason code guidance) not opened; the IG tables above are the mapping source used.
3. The IGs' cover abstracts say rulebook "Version 1.1" while the EPC pages say 1.2; no IG text change was found beyond the address note.
4. The IG gives no IBAN check-digit rule and no execution-date window rule; rulebook s.4.2 (time cycle) was not read in full.
