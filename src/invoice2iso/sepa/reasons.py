"""The reason codes each interbank R-message may carry, from the EPC SCT Inter-PSP Implementation Guidelines
2025 V1.0 (EPC115-06). "p." is the page of the IG PDF that holds the table. Meanings are the IG's own words,
except that the IG gives RR01 to RR04 all as "Regulatory Reason": the brackets after RR01-RR03 paraphrase the
ISO code names (MissingDebtorAccountOrIdentification and so on).

A builder checks its code here and raises ValueError, naming the allowed set, before it writes any XML.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Reason:
    code: str
    meaning: str
    page: int  # IG PDF page


def _table(page: int, rows: dict[str, str]) -> dict[str, Reason]:
    return {code: Reason(code, meaning, page) for code, meaning in rows.items()}


# Reject, pacs.002 AT-R004, mapping table IG s.2.3.2 (p. 69); ExternalStatusReason1Code.
REJECT = _table(
    69,
    {
        "AC01": "Account identifier incorrect (i.e. invalid IBAN)",
        "AG02": "Operation/transaction code incorrect, invalid file format",
        "AM05": "Duplicate payment",
        "ED05": "Settlement of the SEPA Credit Transfer has failed",
        "ERIN": "The Extended Remittance Information (ERI) option is not supported",
        "FF01": "Operation/transaction code incorrect, invalid file format",
        "MS03": "Reason not specified",
        "RC01": "PSP identifier incorrect (i.e. invalid BIC)",
        "RR01": "Regulatory reason (debtor account or identification missing)",
        "RR02": "Regulatory reason (debtor name or address missing)",
        "RR03": "Regulatory reason (creditor name or address missing)",
        "RR04": "Regulatory reason",
        "TM01": "File received after cut-off time",
        "DNOR": "Debtor PSP is not registered under this BIC in the CSM",
        "CNOR": "Creditor PSP is not registered under this BIC in the CSM",
    },
)

# Return, pacs.004 AT-R004, mapping table IG s.2.2.2 (p. 57); ExternalReturnReason1Code.
RETURN = _table(
    57,
    {
        "AC01": "Account identifier invalid (i.e. invalid IBAN or account number does not exist)",
        "AC04": "Account closed",
        "AC06": "Account blocked, reason not specified",
        "AG01": "Credit transfer forbidden on this type of account (e.g. savings account)",
        "AG02": "Operation/transaction code incorrect, invalid file format",
        "AM05": "Duplicate payment",
        "BE04": "Account address invalid",
        "CNOR": "Creditor PSP is not registered under this BIC in the CSM",
        "ERIN": "The Extended Remittance Information (ERI) option is not supported",
        "MD07": "Beneficiary deceased",
        "MS02": "By order of the Beneficiary",
        "MS03": "Reason not specified",
        "RC01": "PSP identifier incorrect, e.g. invalid BIC",
        "RR01": "Regulatory reason (debtor account or identification missing)",
        "RR02": "Regulatory reason (debtor name or address missing)",
        "RR03": "Regulatory reason (creditor name or address missing)",
        "RR04": "Regulatory reason",
    },
)

# Recall by the Originator PSP, camt.056 AT-R051: "Only DUPL, TECH or FRAD are allowed" (IG p. 75).
RECALL = _table(
    75,
    {
        "DUPL": "Payment is a duplicate of another payment",
        "TECH": "Cancellation requested following technical problems resulting in an erroneous transaction",
        "FRAD": "Cancellation requested following a transaction that was originated fraudulently",
    },
)

# Negative answer to a recall, camt.029 AT-R057 (IG p. 85).
RECALL_REFUSAL = _table(
    85,
    {
        "AC04": "Account number specified has been closed on the receiver's books",
        "AM04": "Amount of funds available to cover specified message amount is insufficient",
        "ARDT": "Cancellation not accepted as the transaction has already been returned",
        "CUST": "Cancellation cannot be accepted because of a customer decision (Creditor)",
        "LEGL": "Cancellation cannot be accepted because of regulatory rules",
        "NOAS": "No response from beneficiary (to the cancellation request)",
        "NOOR": "Original transaction (subject to cancellation) never received",
    },
)

# Positive answer to a recall, pacs.004: "Only FOCR is allowed" (IG p. 101).
RECALL_ACCEPT = _table(101, {"FOCR": "Return following a cancellation request"})

TABLES = {
    "reject": REJECT,
    "return": RETURN,
    "recall": RECALL,
    "recall-refusal": RECALL_REFUSAL,
    "recall-accept": RECALL_ACCEPT,
}


def check(message: str, code: str) -> Reason:
    table = TABLES[message]
    if code not in table:
        raise ValueError(f"{code!r} is not allowed for a {message}: allowed are {', '.join(sorted(table))}")
    return table[code]
