"""European freight pricing engine: FTL/LTL/Reefer/ADR/Express Van, live diesel BAF, and GLEC CO2."""

import hashlib
import logging
from dataclasses import dataclass
from datetime import datetime, timezone

from bot.config import (
    COUNTRY_NAME_TO_ISO2,
    COUNTRY_TARIFFS,
    DEFAULT_FTL_EUR_PER_KM,
    DEFAULT_LTL_EUR_PER_KG_KM,
    EQUIPMENT_PROFILES,
    FTL_MIN_CHARGE_EUR,
    FUEL_COST_SHARE,
    FUEL_MULTIPLIER_MAX,
    FUEL_MULTIPLIER_MIN,
    FUEL_PRICE_API_URL,
    LTL_MIN_CHARGE_EUR,
    REFERENCE_DIESEL_EUR_PER_L,
)
from bot.services.http_client import http_manager
from bot.services.rates import get_eur_rates
from bot.services.routing import TransitEstimate, estimate_truck_transit

logger = logging.getLogger("logistics-bot.freight")


@dataclass(frozen=True)
class FreightQuote:
    quote_ref: str
    origin: str
    destination: str
    origin_country: str
    origin_iso2: str
    dest_country: str
    dest_iso2: str
    distance_km: float
    weight_kg: float
    equipment: str
    base_freight_eur: float
    equipment_surcharge_eur: float
    fuel_surcharge_eur: float
    total_eur: float
    total_usd: float
    user_currency: str
    total_user_currency: float
    effective_eur_per_km: float
    diesel_eur_per_l: float | None
    fuel_multiplier: float
    co2_kg: float
    transit: TransitEstimate
    approx_distance: bool
    weight_exceeds_limit: bool
    max_weight_kg: int


def resolve_country_iso2(country_name: str | None, country_code: str | None = None) -> str:
    if country_code:
        iso = country_code.strip().upper()
        if len(iso) == 2:
            return iso
    if country_name:
        iso = COUNTRY_NAME_TO_ISO2.get(country_name.strip().lower(), "")
        if iso:
            return iso
    return ""


def get_corridor_tariffs(origin_iso2: str, dest_iso2: str) -> tuple[float, float]:
    """Blend origin (65%) and destination (35%) tariffs for realistic cross-border pricing."""
    o_ftl, o_ltl = (
        (COUNTRY_TARIFFS[origin_iso2][0], COUNTRY_TARIFFS[origin_iso2][1])
        if origin_iso2 in COUNTRY_TARIFFS
        else (DEFAULT_FTL_EUR_PER_KM, DEFAULT_LTL_EUR_PER_KG_KM)
    )
    if dest_iso2 and dest_iso2 in COUNTRY_TARIFFS and dest_iso2 != origin_iso2:
        d_ftl, d_ltl = COUNTRY_TARIFFS[dest_iso2][0], COUNTRY_TARIFFS[dest_iso2][1]
        return round(0.65 * o_ftl + 0.35 * d_ftl, 4), round(0.65 * o_ltl + 0.35 * d_ltl, 6)
    return o_ftl, o_ltl


async def fetch_all_diesel_prices_eur() -> dict[str, float]:
    """Fetch live European diesel prices normalized to EUR/L (1h TTL cached)."""
    cache_key = "fuel:eu_diesel_eur"
    cached = http_manager.cache.get(cache_key)
    if cached is not None:
        return cached

    result: dict[str, float] = {}
    try:
        session = await http_manager.get_session()
        async with session.get(FUEL_PRICE_API_URL, params={"source": "logistics-bot"}) as resp:
            if resp.status != 200:
                return result
            payload = await resp.json()
            if not payload.get("success"):
                return result

            data = payload.get("data", {})
            eur_rates = await get_eur_rates()

            for iso2, country_data in data.items():
                diesel_raw = country_data.get("prices", {}).get("diesel")
                if not diesel_raw:
                    continue
                currency = (
                    country_data.get("currencies", {}).get("diesel")
                    or country_data.get("currency")
                    or country_data.get("local_currency")
                    or "EUR"
                ).upper()

                try:
                    price_val = float(diesel_raw)
                except (TypeError, ValueError):
                    continue

                if currency == "EUR":
                    diesel_eur = price_val
                elif eur_rates.get(currency):
                    diesel_eur = price_val / float(eur_rates[currency])
                else:
                    continue

                if 0.5 <= diesel_eur <= 4.0:
                    result[iso2.upper()] = round(diesel_eur, 3)

        if result:
            http_manager.cache.set(cache_key, result, ttl_seconds=3600)
    except Exception:
        logger.exception("Failed to fetch live European diesel prices")

    return result


def compute_fuel_factor(diesel_eur_per_l: float | None) -> tuple[float, float]:
    """
    Returns (surcharge_pct, effective_multiplier) using industry BAF share:
    e.g., +10% diesel above 1.60 EUR/L adds +3.2% fuel surcharge to total freight.
    """
    if not diesel_eur_per_l:
        return 0.0, 1.0
    raw_ratio = diesel_eur_per_l / REFERENCE_DIESEL_EUR_PER_L
    clamped_ratio = max(FUEL_MULTIPLIER_MIN, min(FUEL_MULTIPLIER_MAX, raw_ratio))
    surcharge_pct = (clamped_ratio - 1.0) * FUEL_COST_SHARE
    return surcharge_pct, 1.0 + surcharge_pct


def estimate_co2_kg(distance_km: float, weight_kg: float, equipment: str) -> float:
    """GLEC Framework road freight CO2e estimate in kg."""
    profile = EQUIPMENT_PROFILES.get(equipment, EQUIPMENT_PROFILES["ftl"])
    if equipment == "ltl":
        tonnes = max(weight_kg / 1000.0, 0.05)
        return round((float(profile["co2_g_per_tkm"]) * tonnes * distance_km) / 1000.0, 1)
    return round(float(profile["co2_kg_per_km"]) * distance_km, 1)


def generate_quote_ref(origin: str, destination: str, equipment: str) -> str:
    now = datetime.now(timezone.utc)
    token = f"{origin}:{destination}:{equipment}:{now.timestamp()}".encode("utf-8")
    short_hash = hashlib.sha1(token).hexdigest()[:4].upper()
    return f"LA-{now.strftime('%y%m%d')}-{short_hash}"


async def calculate_freight_quote(
    origin: str,
    destination: str,
    origin_country: str,
    origin_iso2: str,
    dest_country: str,
    dest_iso2: str,
    distance_km: float,
    weight_kg: float,
    equipment: str = "ftl",
    user_currency: str = "EUR",
    approx_distance: bool = False,
) -> FreightQuote:
    eq = equipment if equipment in EQUIPMENT_PROFILES else "ftl"
    profile = EQUIPMENT_PROFILES[eq]
    o_iso = resolve_country_iso2(origin_country, origin_iso2)
    d_iso = resolve_country_iso2(dest_country, dest_iso2)

    ftl_eur_km, ltl_eur_kg_km = get_corridor_tariffs(o_iso, d_iso)

    # Parallel fetch of cached diesel prices & EUR FX rates
    diesel_map = await fetch_all_diesel_prices_eur()
    eur_rates = await get_eur_rates()

    diesel_eur = diesel_map.get(o_iso) or diesel_map.get(d_iso)
    surcharge_pct, fuel_multiplier = compute_fuel_factor(diesel_eur)

    if profile["mode"] == "ltl":
        base_freight_eur = max(distance_km * weight_kg * ltl_eur_kg_km, LTL_MIN_CHARGE_EUR)
        equipment_surcharge_eur = 0.0
    else:
        raw_ftl = max(distance_km * ftl_eur_km, FTL_MIN_CHARGE_EUR)
        mult = float(profile["multiplier"])
        if mult >= 1.0:
            base_freight_eur = raw_ftl
            equipment_surcharge_eur = raw_ftl * (mult - 1.0)
        else:
            # Dedicated Express Van 3.5t has lower base rate than 40t semi
            base_freight_eur = max(raw_ftl * mult, 95.0)
            equipment_surcharge_eur = 0.0

    subtotal_eur = base_freight_eur + equipment_surcharge_eur
    fuel_surcharge_eur = subtotal_eur * surcharge_pct
    total_eur = max(subtotal_eur + fuel_surcharge_eur, 45.0)

    usd_rate = float(eur_rates.get("USD", 1.08))
    total_usd = total_eur * usd_rate

    cur = user_currency.upper()
    cur_rate = float(eur_rates.get(cur, 1.0)) if cur != "EUR" else 1.0
    total_user_currency = total_eur * cur_rate

    transit = estimate_truck_transit(distance_km, eq)
    co2_kg = estimate_co2_kg(distance_km, weight_kg, eq)
    max_weight_kg = int(profile["max_weight_kg"])

    return FreightQuote(
        quote_ref=generate_quote_ref(origin, destination, eq),
        origin=origin,
        destination=destination,
        origin_country=origin_country or "EU",
        origin_iso2=o_iso,
        dest_country=dest_country or "EU",
        dest_iso2=d_iso,
        distance_km=round(distance_km, 1),
        weight_kg=round(weight_kg, 1),
        equipment=eq,
        base_freight_eur=round(base_freight_eur, 2),
        equipment_surcharge_eur=round(equipment_surcharge_eur, 2),
        fuel_surcharge_eur=round(fuel_surcharge_eur, 2),
        total_eur=round(total_eur, 2),
        total_usd=round(total_usd, 2),
        user_currency=cur,
        total_user_currency=round(total_user_currency, 2),
        effective_eur_per_km=round(total_eur / max(distance_km, 1.0), 2),
        diesel_eur_per_l=diesel_eur,
        fuel_multiplier=round(fuel_multiplier, 3),
        co2_kg=co2_kg,
        transit=transit,
        approx_distance=approx_distance,
        weight_exceeds_limit=weight_kg > max_weight_kg,
        max_weight_kg=max_weight_kg,
    )
