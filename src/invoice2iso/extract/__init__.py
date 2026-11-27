"""Extractor backends behind one interface: extract(document, doc_id) -> Extraction."""

from __future__ import annotations

from typing import Protocol

from invoice2iso.fields import Extraction
from invoice2iso.pdftext import Document


class Backend(Protocol):
    name: str

    def extract(self, doc: Document, doc_id: str) -> Extraction: ...


def get_backend(name: str, **options) -> Backend:
    if name == "rules":
        from invoice2iso.extract.rules import RulesBackend

        return RulesBackend()
    if name == "claude-cli":
        from invoice2iso.extract.claude_cli import ClaudeCliBackend

        return ClaudeCliBackend(**options)
    if name == "anthropic":
        from invoice2iso.extract.anthropic_api import AnthropicBackend

        return AnthropicBackend(**options)
    raise ValueError(f"unknown backend {name!r}: rules, claude-cli or anthropic")
