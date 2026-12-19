"""Live FX rates service with TTL caching, daily SQLite trend diffs, and multi-currency conversion."""

import logging
from datetime import datetime, timezone

from bot.config import SUPPORTED_CURRENCIES
from bot.services.http_client import http_manager
from bot.storage import storage

logger = logging.getLogger("logistics-bot.rates")

FALLBACK_EUR_RATES: dict[str, float] = {
    "EUR": 1.0,
    "USD": 1.08,
    "PLN": 4.28,
    "UAH": 44.50,
    "GBP": 0.85,
    "CHF": 0.94,
    "CNY": 7.80,
    "TRY": 38.00,
}


async def fetch_live_rates(base: str) -> dict[str, float] | None:
    """Fetch live exchange rates from open.er-api.com (30-min TTL cached)."""
    base_up = base.upper()
    cache_key = f"fx:{base_up}"
    cached = http_manager.cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        session = await http_manager.get_session()
        async with session.get(f"https://open.er-api.com/v6/latest/{base_up}") as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            if data.get("result") != "success":
                return None
            rates = {k.upper(): float(v) for k, v in data["rates"].items()}
            http_manager.cache.set(cache_key, rates, ttl_seconds=1800)
            return rates
    except Exception:
        logger.exception("Failed to fetch FX rates for base=%s", base_up)
        return None


async def get_eur_rates() -> dict[str, float]:
    """Always returns EUR exchange rates (live if available, graceful fallback otherwise)."""
    rates = await fetch_live_rates("EUR")
    return rates if rates else dict(FALLBACK_EUR_RATES)


async def get_rates_with_trend(base: str) -> tuple[dict[str, float], dict[str, float], str] | None:
    base_up = base.upper()
    live_rates = await fetch_live_rates(base_up)
    if not live_rates:
        return None

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    current = {
        cur: live_rates[cur]
        for cur in SUPPORTED_CURRENCIES
        if cur in live_rates and cur != base_up
    }
    trend = await storage.update_and_diff_fx(base_up, today, current)
    return current, trend, today


def format_rates_table(current: dict[str, float], trend: dict[str, float]) -> str:
    lines = []
    for cur in SUPPORTED_CURRENCIES:
        if cur not in current:
            continue
        rate = current[cur]
        if cur in trend:
            pct = trend[cur]
            arrow = "▲" if pct > 0.005 else "▼" if pct < -0.005 else "▶"
            trend_str = f"{arrow} {abs(pct):.2f}%"
        else:
            trend_str = "—"
        lines.append(f"{cur:<5}{rate:>11.4f}   {trend_str}")
    return "\n".join(lines)
