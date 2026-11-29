"""The seven payment fields every extractor returns."""

from __future__ import annotations

from dataclasses import asdict, dataclass

FIELDS = ("creditor_name", "iban", "bic", "amount", "currency", "due_date", "reference")


@dataclass(frozen=True)
class Extraction:
    creditor_name: str | None = None
    iban: str | None = None
    bic: str | None = None
    amount: str | None = None  # decimal string with a dot and two decimals, e.g. "1234.56"
    currency: str | None = None  # ISO 4217 code
    due_date: str | None = None  # ISO 8601 date
    reference: str | None = None
    # Fields on which two reads of the same invoice disagreed and could not be settled by a check.
    # Their value above is None. The payment step holds the invoice; it is not one of the seven fields.
    disagreed: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, str | None]:
        data = asdict(self)
        del data["disagreed"]
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Extraction:
        values = {k: (None if data.get(k) in ("", None) else str(data[k])) for k in FIELDS}
        return cls(**values, disagreed=tuple(data.get("disagreed") or ()))
