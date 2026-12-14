"""Cost model. Default rate is BigQuery on-demand; verify before quoting a client."""
from __future__ import annotations

BYTES_PER_TB = 1024 ** 4
DEFAULT_PRICE_PER_TB = 6.25  # USD, BigQuery on-demand scanning


def cost_usd(bytes_scanned: int, price_per_tb: float = DEFAULT_PRICE_PER_TB) -> float:
    if not bytes_scanned or bytes_scanned < 0:
        return 0.0
    return round(bytes_scanned / BYTES_PER_TB * price_per_tb, 4)


def monthly_projection(daily_bytes: list[int], price_per_tb: float = DEFAULT_PRICE_PER_TB,
                       days: int = 30) -> float:
    if not daily_bytes:
        return 0.0
    average = sum(daily_bytes) / len(daily_bytes)
    return round(cost_usd(int(average * days), price_per_tb), 2)


def optimisation(before_bytes: int, after_bytes: int,
                 price_per_tb: float = DEFAULT_PRICE_PER_TB) -> dict:
    before = cost_usd(before_bytes, price_per_tb)
    after = cost_usd(after_bytes, price_per_tb)
    saved = round(before - after, 4)
    pct = 0.0 if not before else round(saved / before * 100, 1)
    return {"before_usd": before, "after_usd": after, "saved_usd": saved, "saved_pct": pct}
