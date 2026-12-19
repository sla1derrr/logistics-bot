# Logistic Assistant — European Freight & Supply Chain Telegram Bot

Modular asynchronous Python (`aiogram 3`, `aiohttp`, `SQLite`) decision-support bot engineered for European road freight pricing, cargo space optimization, transit compliance, and dispatch workflows.

**Live Telegram Bot:** [@logistic_assistant_bot](https://t.me/logistic_assistant_bot)

## Capabilities

- **Route & Freight Quote Engine (`/route`):**
  - Concurrent geocoding (**OpenStreetMap Nominatim**) and driving routes (**OSRM** with 1.22× European road tortuosity fallback).
  - Cross-border corridor tariff blending (**65% origin / 35% destination**) across **18 European countries**.
  - **5 Equipment Profiles:** FTL Curtainsider (24t), LTL Groupage, Reefer (−20..+15 °C, ×1.24), ADR Hazardous (×1.28), and Express Van 3.5t (×0.68) with payload-limit validation.
  - **Live Diesel BAF Surcharge:** Real-time European diesel prices normalized to EUR/L with industry fuel-cost-share adjustment (`32%` share vs €1.60/L baseline).
  - **EU EC Regulation 561/2006 Transit Calculator:** Accounts for 9h daily driving limits, 45-min breaks per 4.5h, 11h daily rests, LTL hub consolidation buffer, and 3.5t van exemptions.
  - **GLEC Framework CO₂e Emissions:** Per-shipment carbon footprint estimation.
  - **1-Tap Post-Quote Actions:** Switch transport mode in place, export a copy-ready **Commercial Client Offer** with unique quote reference (`#LA-YYMMDD-XXXX`), or bookmark frequent lanes.
- **Cargo, LDM & Chargeable Weight Calculator (`/cargo`):**
  - EUR-pallet (`120×80 cm`) preset and arbitrary custom cargo dimensions.
  - Computes **CBM**, European **Loading Meters (LDM)**, stackable vs. non-stackable vertical utilization inside a 13.6m curtainsider, trailer fill %, multi-trailer count, **EU Road chargeable weight** (`max(gross, LDM × 1,750 kg, CBM × 333 kg)`), and **IATA Air chargeable weight** (`1 CBM = 167 kg`).
  - Direct handoff from Cargo analysis into the Route calculator with pre-filled chargeable weight.
- **Live FX Rates & Converter (`/rates`):**
  - 8 logistics currencies (`EUR`, `USD`, `PLN`, `UAH`, `GBP`, `CHF`, `CNY`, `TRY`) with SQLite daily trend deltas (`▲ / ▼`) and instant conversion.
- **European Market & Diesel Monitor (`/market`):**
  - Side-by-side table of 18 European FTL/LTL base tariffs and live diesel prices in EUR/L.
- **Interactive Incoterms® 2020 Reference (`/incoterms`):**
  - All 11 ICC rules (multimodal & maritime) with Seller/Buyer responsibility bars, risk transfer points, customs duties, and mandatory insurance indicators.
- **Persistent SQLite History & Preferences (`/history`, `/settings`):**
  - Auto-detects user language from Telegram client across **8 languages** (`EN`, `RU`, `UK`, `PL`, `DE`, `FR`, `IT`, `ES`), stores preferred display currency, recent quotes, and starred lanes with 1-tap live re-quoting.

## Architecture

```text
logistics_bot/
├── main.py                  # Webhook (Render) & Polling bootstrap + /health endpoint
├── render.yaml              # Render Web Service Blueprint
├── requirements.txt         # Minimal runtime dependencies (aiogram, aiohttp, python-dotenv)
├── bot/
│   ├── config.py            # 18 EU tariffs, equipment profiles, EC 561/2006 & trailer constants
│   ├── storage.py           # SQLite persistence (user prefs, quote history, FX daily history)
│   ├── i18n.py              # 8-language localization layer with clean English fallback
│   ├── keyboards.py         # Reply menu & interactive inline keyboards
│   ├── services/
│   │   ├── http_client.py   # Shared aiohttp.ClientSession pool + in-memory TTL cache
│   │   ├── routing.py       # Parallel Nominatim/OSRM client & EC 561/2006 transit engine
│   │   ├── freight.py       # Corridor pricing, live diesel BAF & GLEC CO2 engine
│   │   ├── cargo.py         # CBM, LDM, trailer fill & Road/Air chargeable weight math
│   │   ├── rates.py         # Cached FX client & daily trend formatting
│   │   └── incoterms.py     # Structured ICC Incoterms 2020 dataset
│   └── handlers/
│       ├── common.py        # /start, /help, /settings, language/currency toggles
│       ├── route.py         # Route quote FSM, mode switching, client offers
│       ├── cargo.py         # EUR-pallet/custom cargo FSM & stackability toggle
│       ├── rates.py         # FX tables & interactive converter
│       ├── reference.py     # /market live diesel table & /incoterms viewer
│       └── history.py       # Saved lanes & 1-tap live re-quoting
└── tests/
    └── test_logistics.py    # Unit & webhook /health integration tests
```

## Local Setup & Testing

```bash
git clone https://github.com/sla1derrr/logistics-bot.git
cd logistics-bot
pip install -r requirements.txt

# Run unit & webhook healthcheck tests
python -m unittest discover -s tests -v

# Run locally in long-polling mode (requires BOT_TOKEN in .env)
python main.py
```

## Deployment on Render (Free Tier)

1. Connect the repository as a **Web Service** on [Render](https://render.com) (auto-configured via `render.yaml`).
2. Set `BOT_TOKEN` in **Environment Variables**.
3. Render automatically injects `RENDER_EXTERNAL_URL` and `PORT`; the service starts in **Webhook mode** with secret-token validation and exposes `GET /health` (`200 OK`).
