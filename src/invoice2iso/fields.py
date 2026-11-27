"""The seven payment fields every extractor returns."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields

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

    def as_dict(self) -> dict[str, str | None]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Extraction:
        known = {f.name for f in fields(cls)}
        return cls(**{k: (None if data.get(k) in ("", None) else str(data[k])) for k in known})
