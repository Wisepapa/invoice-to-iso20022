"""The one prompt and output schema both LLM backends use, so their scores compare like for like.

Written and tuned on the dev set only. Bump PROMPT_VERSION on any change: recorded outputs are
stored per version, so an old recording is never scored as if the new prompt had produced it.
"""

from __future__ import annotations

import json

from invoice2iso.fields import FIELDS, Extraction

PROMPT_VERSION = "v1"

SYSTEM = """\
You read the text of one supplier invoice for the accounts-payable team of Halcyon Instruments, \
the company that pays it. Return the seven payment fields as JSON. Halcyon Instruments is the buyer \
and is never the creditor.

Fields:
- creditor_name: the legal name of the company to be paid, exactly as printed (same script, \
accents and legal form). Prefer the full legal name over a brand or logo word.
- iban: the creditor's IBAN with no spaces. When several accounts are printed, the one in the \
invoice currency.
- bic: the BIC/SWIFT code printed for that same account, or null when none is printed. Never \
derive a BIC from the IBAN.
- amount: what is still to be paid, after any deposit or advance already paid, as digits with a \
dot before two decimals and no thousands separators (1234.50).
- currency: the ISO 4217 code of that amount (EUR, CHF, GBP...).
- due_date: YYYY-MM-DD. When only payment terms are printed (for example "within 30 days"), add \
them to the invoice date. Numeric dates on these invoices are day first.
- reference: what the payer must quote with the payment, with no spaces: the RF creditor \
reference when there is one; the invoice number when the invoice asks for it to be quoted; \
otherwise the printed payment reference. null when the invoice names none.

Use null for a field the invoice does not state. Do not guess."""

SCHEMA = {
    "type": "object",
    "properties": {name: {"type": ["string", "null"]} for name in FIELDS},
    "required": list(FIELDS),
    "additionalProperties": False,
}


def user_message(invoice_text: str) -> str:
    return f"Invoice text, row by row as laid out on the page:\n\n{invoice_text}"


def image_user_message() -> str:
    """The only thing that differs for an image: the invoice is attached, not pasted. SYSTEM is unchanged."""
    return "The invoice is the attached image. Read it and return the seven payment fields."


def strips_user_message(count: int) -> str:
    """For the second read: the same page as overlapping, enlarged strips. SYSTEM and SCHEMA are unchanged."""
    return (
        f"The invoice is the {count} attached images: horizontal strips of one invoice page, in order from "
        "top to bottom. Neighbouring strips overlap, so a line at a cut can appear in both. Read them as "
        "one invoice and return the seven payment fields."
    )


def parse_fields(payload: dict | str) -> Extraction:
    """Turn the model's JSON object into an Extraction; unknown keys are ignored."""
    data = json.loads(payload) if isinstance(payload, str) else payload
    return Extraction.from_dict({name: data.get(name) for name in FIELDS})
