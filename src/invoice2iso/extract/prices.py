"""List prices: every backend is priced from one published table, not from each tool's own figure."""

from __future__ import annotations

# Dollars per million tokens (input, output) for a prompt of up to 100K tokens, and above it.
# From the Claude API models table, read 27 Nov 2026.
# Sonnet 5.5 from the same table (cached 3 Nov 2026): $2 / $10, cache reads $0.10. No dearer tier is listed
# for long prompts, and no call here comes near 100K tokens.
PRICES = {
    "claude-haiku-5-5": ((0.10, 0.50), (0.50, 2.50)),
    "claude-sonnet-5-5": ((2.00, 10.00), (2.00, 10.00)),
}
CACHE_READ_FACTOR = {"claude-sonnet-5-5": 0.05}  # cache reads as a share of the input price, where not 0.1
LONG_PROMPT = 100_000
CACHE_WRITE, CACHE_READ = 1.25, 0.1  # times the input price; the write rate is the 5-minute cache's


def list_price(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_creation_input_tokens: int = 0,
    cache_read_input_tokens: int = 0,
) -> float | None:
    """What one call cost at list price, or None for a model with no price here."""
    tiers = PRICES.get(model)
    if tiers is None:
        return None
    written, read = cache_creation_input_tokens or 0, cache_read_input_tokens or 0
    per_in, per_out = tiers[input_tokens + written + read > LONG_PROMPT]
    dollars = (
        input_tokens + CACHE_WRITE * written + CACHE_READ_FACTOR.get(model, CACHE_READ) * read
    ) * per_in + output_tokens * per_out
    return dollars / 1e6


def record_price(rec: dict) -> float | None:
    usage = rec["usage"]
    return list_price(
        rec["model"],
        usage["input_tokens"],
        usage["output_tokens"],
        usage["cache_creation_input_tokens"],
        usage["cache_read_input_tokens"],
    )
