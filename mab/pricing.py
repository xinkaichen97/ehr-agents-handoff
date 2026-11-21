"""Model API list prices and the cost of a logged usage record."""

from __future__ import annotations

# $ per million tokens: input, 5-minute cache write, cache read, output.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.125, 0.01, 0.50),
    "claude-sonnet-5-5": (2.0, 2.50, 0.10, 10.0),
    "claude-opus-5-5": (4.0, 5.0, 0.20, 20.0),
}
HAIKU_LONG = (0.50, 0.625, 0.05, 2.50)  # Haiku 5.5 requests whose prompt exceeds LONG_PROMPT tokens
LONG_PROMPT = 100_000
USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def usage_cost(model: str | None, usage: dict | None) -> float:
    """Dollar cost of one usage record at list prices, including cache tokens and Haiku's long-prompt rate."""
    if not usage or model not in PRICES:
        return 0.0
    rate = PRICES[model]
    long_rate = HAIKU_LONG if model == "claude-haiku-5-5" else rate
    long = usage.get("over_100k", {})
    total = sum((usage.get(k, 0) - long.get(k, 0)) * r for k, r in zip(USAGE_KEYS, rate))
    return (total + sum(long.get(k, 0) * r for k, r in zip(USAGE_KEYS, long_rate))) / 1e6
