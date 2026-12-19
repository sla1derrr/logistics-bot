# logistics-bot

Asynchronous Telegram bot built in Python (`aiogram`, `aiohttp`) to automate everyday freight forwarding and logistics calculations.

**Telegram Bot:** [@logistic_assistant_bot](https://t.me/logistic_assistant_bot)

## Key Features
- **FTL / LTL Freight Rate Calculation:** Automated transport cost estimation based on route distance, cargo weight, origin country tariff, and load type.
- **Real Road Routing & Geocoding:** Driving distance and estimated transit time via **OSRM** and **OpenStreetMap Nominatim** (with haversine fallback).
- **Live Diesel Fuel Surcharge:** Real-time diesel price adjustment via `openvan.camp` with automatic local-currency-to-EUR conversion.
- **Currency Exchange Rates & Converter:** Live exchange rates across 8 logistics currencies (`USD`, `EUR`, `PLN`, `UAH`, `RUB`, `GBP`, `CNY`, `TRY`) with daily trend indicators and built-in conversion.
- **Multilingual UI:** Complete localization across **8 languages** (English, Russian, Ukrainian, Polish, German, French, Italian, Spanish).
- **Hybrid Deployment Mode:** Automatically runs via **Telegram Webhook + HTTP healthcheck** on Render (`RENDER_EXTERNAL_URL`) or **long polling** for local development.

## Tech Stack
- **Language:** Python 3.12+
- **Bot & Async HTTP:** `aiogram` 3, `aiohttp`
- **External APIs:** OpenStreetMap Nominatim, OSRM, Open Exchange Rates API, OpenVan Fuel Prices API
- **Deployment:** Render Web Service (`render.yaml`)

## Local Setup
```bash
git clone https://github.com/sla1derrr/logistics-bot.git
cd logistics-bot
cp .env.example .env
# Add your BOT_TOKEN to .env
pip install -r requirements.txt
python main.py
```

## Deploy on Render (Free Tier)
1. Create a new **Web Service** on [Render](https://render.com) connected to this repository (or use the included `render.yaml` Blueprint).
2. Add environment variable `BOT_TOKEN` with your Telegram bot token from `@BotFather`.
3. Render automatically sets `RENDER_EXTERNAL_URL` and `PORT`; the bot detects them, starts in Webhook mode, and exposes `/health`.
