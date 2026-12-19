"""Domain configuration: European freight tariffs, equipment multipliers, EC 561/2006 & GLEC constants."""

import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.getenv("DATA_DIR") or BASE_DIR
DB_PATH = os.getenv("DB_PATH") or os.path.join(DATA_DIR, "logistics_bot.db")
LEGACY_RATE_HISTORY_FILE = os.path.join(BASE_DIR, "rate_history.json")

# Currencies most relevant for European & Eurasian freight corridors
SUPPORTED_CURRENCIES = ["EUR", "USD", "PLN", "UAH", "GBP", "CHF", "CNY", "TRY"]
QUOTE_CURRENCIES = ["EUR", "USD", "PLN", "UAH", "GBP"]

SUPPORTED_LANGUAGES = ("en", "ru", "uk", "pl", "de", "fr", "it", "es")

# --- European FTL / LTL base tariffs (EUR-denominated industry standard) -----
# (ftl_eur_per_km, ltl_eur_per_kg_km, flag, english_name)
COUNTRY_TARIFFS: dict[str, tuple[float, float, str, str]] = {
    "PL": (1.22, 0.0019, "🇵🇱", "Poland"),
    "DE": (1.62, 0.0026, "🇩🇪", "Germany"),
    "UA": (0.95, 0.0017, "🇺🇦", "Ukraine"),
    "FR": (1.72, 0.0028, "🇫🇷", "France"),
    "IT": (1.65, 0.0025, "🇮🇹", "Italy"),
    "ES": (1.50, 0.0023, "🇪🇸", "Spain"),
    "CZ": (1.32, 0.0021, "🇨🇿", "Czechia"),
    "NL": (1.68, 0.0027, "🇳🇱", "Netherlands"),
    "BE": (1.66, 0.0027, "🇧🇪", "Belgium"),
    "AT": (1.60, 0.0025, "🇦🇹", "Austria"),
    "SK": (1.30, 0.0020, "🇸🇰", "Slovakia"),
    "HU": (1.28, 0.0020, "🇭🇺", "Hungary"),
    "LT": (1.18, 0.0019, "🇱🇹", "Lithuania"),
    "RO": (1.15, 0.0018, "🇷🇴", "Romania"),
    "GB": (1.80, 0.0029, "🇬🇧", "United Kingdom"),
    "CH": (2.10, 0.0034, "🇨🇭", "Switzerland"),
    "SE": (1.75, 0.0028, "🇸🇪", "Sweden"),
    "TR": (1.12, 0.0018, "🇹🇷", "Turkey"),
}

DEFAULT_FTL_EUR_PER_KM = 1.45
DEFAULT_LTL_EUR_PER_KG_KM = 0.0023
LTL_MIN_CHARGE_EUR = 55.0
FTL_MIN_CHARGE_EUR = 180.0

# Country display names -> ISO-2 lookup for fallback matching
COUNTRY_NAME_TO_ISO2: dict[str, str] = {
    "poland": "PL", "polska": "PL", "польша": "PL", "польща": "PL",
    "germany": "DE", "deutschland": "DE", "германия": "DE", "німеччина": "DE",
    "ukraine": "UA", "україна": "UA", "украина": "UA",
    "france": "FR", "франция": "FR", "франція": "FR",
    "italy": "IT", "italia": "IT", "италия": "IT", "італія": "IT",
    "spain": "ES", "españa": "ES", "испания": "ES", "іспанія": "ES",
    "czechia": "CZ", "czech republic": "CZ", "česko": "CZ", "česká republika": "CZ", "чехия": "CZ",
    "netherlands": "NL", "nederland": "NL", "the netherlands": "NL",
    "belgium": "BE", "belgië": "BE", "belgique": "BE",
    "austria": "AT", "österreich": "AT",
    "slovakia": "SK", "slovensko": "SK",
    "hungary": "HU", "magyarország": "HU",
    "lithuania": "LT", "lietuva": "LT",
    "romania": "RO", "românia": "RO",
    "united kingdom": "GB", "uk": "GB", "great britain": "GB",
    "switzerland": "CH", "schweiz": "CH", "suisse": "CH",
    "sweden": "SE", "sverige": "SE",
    "turkey": "TR", "türkiye": "TR",
}

# --- Equipment / Service Profiles --------------------------------------------
# multiplier applied to freight base rate + max payload kg + avg truck speed km/h
EQUIPMENT_PROFILES: dict[str, dict] = {
    "ftl": {
        "mode": "ftl",
        "multiplier": 1.00,
        "max_weight_kg": 24000,
        "avg_speed_kmh": 72.0,
        "co2_kg_per_km": 0.86,   # GLEC ~40t articulated truck average
        "icon": "🚛",
    },
    "ltl": {
        "mode": "ltl",
        "multiplier": 1.00,
        "max_weight_kg": 18000,
        "avg_speed_kmh": 65.0,   # Includes hub consolidation buffer
        "co2_g_per_tkm": 62.0,   # GLEC road freight emission factor (g CO2e / tonne-km)
        "icon": "📦",
    },
    "reefer": {
        "mode": "ftl",
        "multiplier": 1.24,      # Temperature-controlled trailer + reefer diesel unit
        "max_weight_kg": 22000,
        "avg_speed_kmh": 72.0,
        "co2_kg_per_km": 1.02,   # Includes refrigeration unit fuel burn
        "icon": "❄️",
    },
    "adr": {
        "mode": "ftl",
        "multiplier": 1.28,      # ADR certified driver, placards & insurance surcharge
        "max_weight_kg": 24000,
        "avg_speed_kmh": 68.0,   # Tunnel / route restrictions
        "co2_kg_per_km": 0.88,
        "icon": "☣️",
    },
    "express": {
        "mode": "ftl",
        "multiplier": 0.68,      # Dedicated 3.5t Curtain Van (up to 1,200 kg / 8 EUR-pallets)
        "max_weight_kg": 1200,
        "avg_speed_kmh": 88.0,   # Exempt from heavy truck tachograph limits
        "co2_kg_per_km": 0.28,
        "icon": "⚡",
    },
}

# --- Live Diesel Fuel Surcharge ----------------------------------------------
REFERENCE_DIESEL_EUR_PER_L = 1.60
FUEL_PRICE_API_URL = "https://openvan.camp/api/fuel/prices"
FUEL_MULTIPLIER_MIN = 0.78
FUEL_MULTIPLIER_MAX = 1.45
# Fuel typically represents ~32% of European road carrier operating cost
FUEL_COST_SHARE = 0.32

# --- Standard European Curtainsider (13.6m Megatrailer / Tautliner) ----------
TRAILER_LENGTH_M = 13.6
TRAILER_WIDTH_M = 2.45
TRAILER_HEIGHT_M = 2.70
TRAILER_MAX_LDM = 13.6
TRAILER_MAX_EUR_PALLETS = 33
TRAILER_MAX_CBM = 89.0
TRAILER_MAX_PAYLOAD_KG = 24000.0

EUR_PALLET_L_CM = 120.0
EUR_PALLET_W_CM = 80.0
EUR_PALLET_LDM = 0.40

ROAD_KG_PER_LDM = 1750.0     # EU road standard (1 LDM = 1,750 kg)
ROAD_KG_PER_CBM = 333.0      # EU road volumetric ratio (1 CBM = 333 kg)
AIR_KG_PER_CBM = 167.0       # IATA air freight standard (1 CBM = 167 kg)

# --- EU Regulation (EC) No 561/2006 Truck Driving Hours ----------------------
EC561_DAILY_DRIVING_H = 9.0
EC561_BREAK_AFTER_H = 4.5
EC561_BREAK_DURATION_H = 0.75
EC561_DAILY_REST_H = 11.0
LTL_CONSOLIDATION_EXTRA_H = 12.0

ROUTE_SEPARATORS = [" - ", " – ", " — ", " → ", " -> ", " to ", " до ", "–", "—", "→", "-"]
