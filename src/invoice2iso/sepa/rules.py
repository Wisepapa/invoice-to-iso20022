"""SEPA usage rules for pain.001.001.09 that the EPC's XSD does not check.

"IG" is EPC132-08, SCT Customer-to-PSP Implementation Guidelines 2025 V1.0. Its index numbers (2.23, 2.95...)
and PDF pages are in docs/2026-11-27-standards-sources.md, section 2. Each rule has a test that breaks a valid
file to make it fire, and only it (tests/test_sepa_rules.py).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from lxml import etree

from invoice2iso import iban, rf
from invoice2iso.sepa import schema
from invoice2iso.sepa.charset import LATIN, is_identifier


@dataclass(frozen=True)
class Rule:
    id: str
    source: str
    text: str


@dataclass(frozen=True)
class Finding:
    rule: str
    where: str
    message: str


Element = etree._Element
Check = Callable[[Element], Iterator[tuple[Element, str]]]


def _name(node: Element) -> str:
    return etree.QName(node).localname


def _all(root: Element, name: str) -> list[Element]:
    return [node for node in root.iter(etree.Element) if _name(node) == name]


def _child(node: Element, path: str) -> Element | None:
    for step in path.split("/"):
        node = next((c for c in node if isinstance(c.tag, str) and _name(c) == step), None)
        if node is None:
            return None
    return node


def _text(node: Element, path: str) -> str | None:
    found = _child(node, path)
    return found.text.strip() if found is not None and found.text else None


def where(node: Element) -> str:
    """The element's path under Document, with [n] where a parent has more than one of that element."""
    parts = []
    while node is not None and node.getparent() is not None:
        parent = node.getparent()
        same = [c for c in parent if c.tag == node.tag]
        parts.append(_name(node) + (f"[{same.index(node) + 1}]" if len(same) > 1 else ""))
        node = parent
    return "/".join(reversed(parts))


def charset(root: Element) -> Iterator[tuple[Element, str]]:
    for node in root.iter(etree.Element):
        values = [node.text or "", *node.attrib.values()]
        bad = sorted({ch for value in values for ch in value.strip() if ch not in LATIN})
        if bad:
            yield node, "outside the Latin set: " + " ".join(bad)


IDENTIFIERS = ("MsgId", "PmtInfId", "InstrId", "EndToEndId")


def identifier(root: Element) -> Iterator[tuple[Element, str]]:
    for name in IDENTIFIERS:
        for node in _all(root, name):
            if node.text and not is_identifier(node.text):
                yield node, f"{node.text!r} starts or ends with '/' or contains '//'"


def empty(root: Element) -> Iterator[tuple[Element, str]]:
    for node in root.iter(etree.Element):
        if len(node) == 0 and not (node.text or "").strip():
            yield node, "empty element"


def euro(root: Element) -> Iterator[tuple[Element, str]]:
    for node in _all(root, "InstdAmt"):
        if node.get("Ccy") != "EUR":
            yield node, f"currency {node.get('Ccy')}, only EUR is allowed"


def _transactions(scope: Element) -> list[Element]:
    return _all(scope, "CdtTrfTxInf")


def count(root: Element) -> Iterator[tuple[Element, str]]:
    header = _child(root, "CstmrCdtTrfInitn/GrpHdr")
    blocks = _all(root, "PmtInf")
    for scope, declared in [(root, _child(header, "NbOfTxs"))] + [(b, _child(b, "NbOfTxs")) for b in blocks]:
        present = len(_transactions(scope))
        number = (declared.text or "").strip() if declared is not None else ""
        if number.isdigit() and int(number) != present:
            yield declared, f"says {number}, the file has {present}"


def _amount(node: Element) -> Decimal:
    try:
        return Decimal(node.text or "")
    except InvalidOperation:
        return Decimal(0)


def total(root: Element) -> Iterator[tuple[Element, str]]:
    header = _child(root, "CstmrCdtTrfInitn/GrpHdr")
    blocks = _all(root, "PmtInf")
    for scope, declared in [(root, _child(header, "CtrlSum"))] + [(b, _child(b, "CtrlSum")) for b in blocks]:
        if declared is None:
            continue
        present = sum((_amount(a) for a in _all(scope, "InstdAmt")), Decimal(0))
        if _amount(declared) != present:
            yield declared, f"says {declared.text}, the amounts add up to {present:.2f}"


def iban_check(root: Element) -> Iterator[tuple[Element, str]]:
    for node in _all(root, "IBAN"):
        problem = iban.problem(node.text or "")
        if problem:
            yield node, problem


def debtor_agent(root: Element) -> Iterator[tuple[Element, str]]:
    for agent in _all(root, "DbtrAgt"):
        bic, other = _text(agent, "FinInstnId/BICFI"), _text(agent, "FinInstnId/Othr/Id")
        if bic is None and other != "NOTPROVIDED":
            yield agent, f"needs BICFI or Othr/Id 'NOTPROVIDED', has {other!r}"


def remittance(root: Element) -> Iterator[tuple[Element, str]]:
    for info in _all(root, "RmtInf"):
        if _child(info, "Ustrd") is not None and _child(info, "Strd") is not None:
            yield info, "has both Unstructured and Structured"


def _length(node: Element) -> int:
    """Characters of an element as written without indentation: tags, attributes and data."""
    attributes = "".join(f' {etree.QName(k).localname}="{v}"' for k, v in node.attrib.items())
    name = _name(node)
    return len(f"<{name}{attributes}></{name}>") + len((node.text or "").strip()) + inner_length(node)


def inner_length(node: Element) -> int:
    return sum(_length(child) for child in node if isinstance(child.tag, str))


def structured_140(root: Element) -> Iterator[tuple[Element, str]]:
    for node in _all(root, "Strd"):
        if (length := inner_length(node)) > 140:
            yield node, f"{length} characters of tags and data, at most 140"


def rf_reference(root: Element) -> Iterator[tuple[Element, str]]:
    for info in _all(root, "CdtrRefInf"):
        issuer, reference = _text(info, "Tp/Issr"), _text(info, "Ref") or ""
        if issuer == "ISO" and not rf.is_valid(reference):
            yield info, f"Issuer 'ISO' needs an RF reference with valid check digits, has {reference!r}"
        elif rf.is_valid(reference) and issuer != "ISO":
            yield info, f"RF reference {reference} needs Issuer 'ISO', has {issuer!r}"


PARTIES = ("Dbtr", "Cdtr")


def address(root: Element) -> Iterator[tuple[Element, str]]:
    for party in PARTIES:
        for owner in _all(root, party):
            node = _child(owner, "PstlAdr")
            if node is None:
                continue
            present = {_name(c) for c in node if isinstance(c.tag, str)}
            structured = present - {"AdrLine", "Ctry"}
            if "AdrLine" in present and not structured:
                continue  # unstructured: allowed until a new end date is set (RB v1.2)
            missing = [name for name in ("TwnNm", "Ctry") if name not in present]
            if missing:
                kind = "hybrid" if "AdrLine" in present else "structured"
                yield node, f"a {kind} address needs {' and '.join(missing)}"


RULES: dict[str, Rule] = {}
CHECKS: dict[str, Check] = {}


def _rule(rule_id: str, source: str, text: str, check: Check) -> None:
    RULES[rule_id] = Rule(rule_id, source, text)
    CHECKS[rule_id] = check


_rule("charset", "IG s.1.4", "Text uses only the Latin set every PSP must support", charset)
_rule("identifier", "IG s.1.4", "Identifiers never start or end with '/' and never hold '//'", identifier)
_rule("empty", "IG s.1.3", "Empty elements are not allowed", empty)
_rule("euro", "IG 2.95", "Instructed amounts are in EUR only", euro)
_rule(
    "count",
    "IG 1.4, 2.4",
    "NbOfTxs is the number of transactions in the message, and in each payment block",
    count,
)
_rule(
    "sum",
    "IG 1.5, 2.5",
    "CtrlSum is the total of the amounts in the message, and in each payment block",
    total,
)
_rule(
    "iban",
    "ISO 13616; EPC409-09 v8.0",
    "IBANs have valid check digits and a SEPA country's format",
    iban_check,
)
_rule("debtor-agent", "IG 2.54, 2.61", "The debtor agent is a BIC or Othr/Id 'NOTPROVIDED'", debtor_agent)
_rule("remittance", "IG 2.164", "Remittance is Structured or Unstructured, not both", remittance)
_rule(
    "structured-140",
    "IG 2.166",
    "Tags and data inside Structured remittance are at most 140 characters",
    structured_140,
)
_rule("rf", "IG 2.174, 2.175; ISO 11649", "Issuer 'ISO' if and only if a valid RF reference", rf_reference)
_rule("address", "IG 2.23, 2.118", "Structured and hybrid addresses have TwnNm and Ctry", address)


def check(root: Element) -> list[Finding]:
    return [
        Finding(rule_id, where(node), message)
        for rule_id, run in CHECKS.items()
        for node, message in run(root)
    ]


def validate(xml: bytes, schema_check: bool = True) -> list[Finding]:
    """The EPC XSD first (needs scripts/setup.py), then every rule above."""
    try:
        root = etree.fromstring(xml)
    except etree.XMLSyntaxError as error:
        return [Finding("xml", "", str(error))]
    found = []
    if schema_check:
        for error in schema.errors(xml, "pain.001.001.09"):
            line, _, message = error.partition(": ")
            found.append(Finding("xsd", line, message))
    return found + check(root)
