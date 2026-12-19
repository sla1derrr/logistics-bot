import asyncio
import hashlib
import html
import json
import logging
import os
from datetime import datetime, timezone
from math import atan2, cos, radians, sin, sqrt

import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, F, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("logistics-bot")

HTTP_TIMEOUT = aiohttp.ClientTimeout(total=10)

dp = Dispatcher(storage=MemoryStorage())

# in-memory storage for user language (swap for a DB/SQLite if you need persistence)
users_lang: dict[int, str] = {}

# Currencies most relevant for logistics between Europe / Ukraine / Russia / China / Turkey
SUPPORTED_CURRENCIES = ["USD", "EUR", "PLN", "UAH", "RUB", "GBP", "CNY", "TRY"]
RATE_HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rate_history.json")
_history_lock = asyncio.Lock()

# --- Freight rates -----------------------------------------------------------
# Base FTL (full truck load) tariff in USD per km
FTL_RATE_PER_KM_BY_COUNTRY = {
    "Poland": 1.3, "Polska": 1.3,
    "Germany": 1.7, "Deutschland": 1.7,
    "Ukraine": 1.0, "Україна": 1.0, "Украина": 1.0,
    "France": 1.8,
    "Italy": 1.75, "Italia": 1.75,
    "Spain": 1.6, "España": 1.6,
    "Czechia": 1.4, "Czech Republic": 1.4, "Česko": 1.4, "Česká republika": 1.4,
    "default": 1.5,
}

# Base LTL (partial load) tariff in USD per 1 kg per 1 km
LTL_RATE_PER_KG_KM_BY_COUNTRY = {
    "Poland": 0.0020, "Polska": 0.0020,
    "Germany": 0.0028, "Deutschland": 0.0028,
    "Ukraine": 0.0018, "Україна": 0.0018, "Украина": 0.0018,
    "France": 0.0030,
    "Italy": 0.0027, "Italia": 0.0027,
    "Spain": 0.0025, "España": 0.0025,
    "Czechia": 0.0022, "Czech Republic": 0.0022, "Česko": 0.0022, "Česká republika": 0.0022,
    "default": 0.0025,
}
LTL_MIN_CHARGE_USD = 50.0

# --- Live fuel surcharge -----------------------------------------------------
REFERENCE_DIESEL_EUR_PER_L = 1.60
FUEL_PRICE_API_URL = "https://openvan.camp/api/fuel/prices"

COUNTRY_TO_ISO2 = {
    "Poland": "PL", "Polska": "PL",
    "Germany": "DE", "Deutschland": "DE",
    "France": "FR",
    "Italy": "IT", "Italia": "IT",
    "Spain": "ES", "España": "ES",
    "Czechia": "CZ", "Czech Republic": "CZ", "Česko": "CZ", "Česká republika": "CZ",
    "Ukraine": "UA", "Україна": "UA", "Украина": "UA",
}
FUEL_MULTIPLIER_MIN = 0.7
FUEL_MULTIPLIER_MAX = 1.5

ROUTE_SEPARATORS = [" - ", " – ", " — ", " → ", " to ", " до ", "–", "—", "→", "-"]


class RouteStates(StatesGroup):
    waiting_for_route = State()
    waiting_for_weight = State()


class RatesStates(StatesGroup):
    waiting_for_amount = State()


TEXTS = {
    "en": {
        "start": (
            "Hello, {name}! 👋\n\n"
            "I am your Logistic Assistant. My goal is to help you manage your logistics operations quickly and efficiently.\n\n"
            "<b>Here is what I can do:</b>\n"
            "📍 <b>Calculate Route:</b> Find the distance and calculate the freight rate for your trip.\n"
            "💱 <b>Exchange Rates:</b> Get the latest currency exchange rates.\n"
            "📊 <b>Market Rates:</b> View up-to-date average rates (e.g., per kg or per km).\n\n"
            "Choose an option below to get started!"
        ),
        "btn_calc": "Calculate Route",
        "btn_rates": "Exchange Rates",
        "btn_market": "Market Rates",
        "btn_lang": "🌐 Language",
        "btn_help": "❓ Help",
        "choose_lang": "Choose your language:",
        "lang_set": "Language set to English!",
        "calc_msg": "Enter your route as 'City A - City B' (e.g., Krakow - Berlin):",
        "calc_bad_format": "I couldn't parse that. Please use the format 'City A - City B'.",
        "calc_not_found": "I couldn't find one of these cities. Please check the spelling and try again.",
        "calc_ask_weight": "📦 Enter the cargo weight in kg (e.g. 1200):",
        "calc_weight_bad_format": "Please enter a valid positive number, e.g. 1200",
        "calc_ask_type": "Is this a full truck load or partial?",
        "btn_ftl": "🚛 FTL (full truck)",
        "btn_ltl": "📦 LTL (partial load)",
        "calc_result_ftl": (
            "📍 Route: {origin} → {destination}\n"
            "📏 Distance: {distance:.0f} km\n"
            "📦 Weight: {weight:.0f} kg\n"
            "🚛 Type: FTL (full truck)\n"
            "💰 Rate: {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, {country} tariff)"
        ),
        "calc_result_ltl": (
            "📍 Route: {origin} → {destination}\n"
            "📏 Distance: {distance:.0f} km\n"
            "📦 Weight: {weight:.0f} kg\n"
            "📦 Type: LTL (partial load)\n"
            "💰 Rate: {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, min {min_charge:.0f} USD)"
        ),
        "calc_approx_note": "<i>(approximate straight-line distance — routing service unavailable)</i>",
        "fuel_note": "\n⛽ Diesel: {diesel_eur:.2f} EUR/L (rate ×{multiplier:.2f} vs baseline)",
        "rates_msg": "Fetching current exchange rates...",
        "rates_error": "Sorry, I couldn't fetch exchange rates right now. Please try again later.",
        "rates_choose_base": "Choose a base currency:",
        "rates_table_title": "💱 Exchange rates — base {base} (as of {date})",
        "rates_trend_note": "<i>Trend vs the last time rates were checked. First check has no trend yet.</i>",
        "rates_btn_convert": "🔄 Convert amount",
        "rates_btn_change_base": "🌍 Change base currency",
        "convert_prompt": "Enter amount and target currency (e.g. '100 EUR') to convert to {base}:",
        "convert_bad_format": "I couldn't parse that. Use the format '100 EUR'.",
        "convert_unknown_currency": "Unknown currency. Supported: {currencies}",
        "convert_result": "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        "market_msg": (
            "📊 <b>Base Freight Rates by Country</b>\n\n"
            "These are the baseline tariffs used for calculations.\n"
            "• <b>FTL</b> (Full Truck) — price per 1 km.\n"
            "• <b>LTL</b> (Partial Load) — price per 1 kg per 1 km.\n\n"
            "🇵🇱 <b>Poland:</b> FTL 1.30 USD/km | LTL 0.0020 USD/kg·km\n"
            "🇩🇪 <b>Germany:</b> FTL 1.70 USD/km | LTL 0.0028 USD/kg·km\n"
            "🇺🇦 <b>Ukraine:</b> FTL 1.00 USD/km | LTL 0.0018 USD/kg·km\n"
            "🇫🇷 <b>France:</b> FTL 1.80 USD/km | LTL 0.0030 USD/kg·km\n"
            "🇮🇹 <b>Italy:</b> FTL 1.75 USD/km | LTL 0.0027 USD/kg·km\n"
            "🇪🇸 <b>Spain:</b> FTL 1.60 USD/km | LTL 0.0025 USD/kg·km\n"
            "🇨🇿 <b>Czechia:</b> FTL 1.40 USD/km | LTL 0.0022 USD/kg·km\n\n"
            "<i>💡 The final calculated rate may vary as the bot automatically applies a live Fuel Surcharge based on today's diesel prices.</i>"
        ),
        "help_msg": (
            "❓ <b>What I can do:</b>\n\n"
            "📍 <b>Calculate Route</b> — enter two cities, cargo weight and load type to get distance, ETA, and an estimated rate.\n"
            "💱 <b>Exchange Rates</b> — pick a base currency to see live rates with a daily trend and a built-in converter.\n"
            "📊 <b>Market Rates</b> — view indicative average freight rates.\n"
            "🌐 <b>Language</b> — switch the bot's language at any time.\n\n"
            "Just tap a button below to get started!"
        ),
    },
    "ru": {
        "start": (
            "Привет, {name}! 👋\n\n"
            "Я твой Logistic Assistant. Моя задача — помогать тебе быстро и эффективно управлять логистикой.\n\n"
            "<b>Вот что я умею:</b>\n"
            "📍 <b>Расчет маршрута:</b> Узнать расстояние и просчитать ставку на рейс.\n"
            "💱 <b>Курсы валют:</b> Получить актуальные курсы обмена.\n"
            "📊 <b>Ставки рынка:</b> Посмотреть текущие средние ставки (например, за кг или км).\n\n"
            "Выбери нужное действие в меню ниже!"
        ),
        "btn_calc": "Расчет маршрута",
        "btn_rates": "Курсы валют",
        "btn_market": "Ставки рынка",
        "btn_lang": "🌐 Язык",
        "btn_help": "❓ Помощь",
        "choose_lang": "Выберите язык:",
        "lang_set": "Язык изменен на Русский!",
        "calc_msg": "Введите маршрут в формате 'Город А - Город Б' (например, Краков - Берлин):",
        "calc_bad_format": "Не удалось распознать маршрут. Используйте формат 'Город А - Город Б'.",
        "calc_not_found": "Не удалось найти один из городов. Проверьте написание и попробуйте снова.",
        "calc_ask_weight": "📦 Введите вес груза в кг (например, 1200):",
        "calc_weight_bad_format": "Введите корректное положительное число, например 1200",
        "calc_ask_type": "Это полная загрузка или догруз?",
        "btn_ftl": "🚛 FTL (полная)",
        "btn_ltl": "📦 LTL (догруз)",
        "calc_result_ftl": (
            "📍 Маршрут: {origin} → {destination}\n"
            "📏 Расстояние: {distance:.0f} км\n"
            "📦 Вес: {weight:.0f} кг\n"
            "🚛 Тип: FTL (полная загрузка)\n"
            "💰 Ставка: {rate:.2f} USD ({price_per_km:.2f} USD/км × {distance:.0f} км, тариф {country})"
        ),
        "calc_result_ltl": (
            "📍 Маршрут: {origin} → {destination}\n"
            "📏 Расстояние: {distance:.0f} км\n"
            "📦 Вес: {weight:.0f} кг\n"
            "📦 Тип: LTL (догруз)\n"
            "💰 Ставка: {rate:.2f} USD ({price_per_kg_km:.4f} USD/кг·км × {weight:.0f} кг × {distance:.0f} км, минимум {min_charge:.0f} USD)"
        ),
        "calc_approx_note": "<i>(приблизительное расстояние по прямой — сервис маршрутизации недоступен)</i>",
        "fuel_note": "\n⛽ Дизель: {diesel_eur:.2f} EUR/л (коэфф. ×{multiplier:.2f} к базе)",
        "rates_msg": "Получаю актуальные курсы...",
        "rates_error": "Не удалось получить курсы валют. Попробуйте позже.",
        "rates_choose_base": "Выберите базовую валюту:",
        "rates_table_title": "💱 Курсы валют — база {base} (по состоянию на {date})",
        "rates_trend_note": "<i>Тренд по сравнению с прошлой проверкой курсов. При первой проверке тренда ещё нет.</i>",
        "rates_btn_convert": "🔄 Конвертировать сумму",
        "rates_btn_change_base": "🌍 Сменить базовую валюту",
        "convert_prompt": "Введите сумму и валюту (например, '100 EUR') для конвертации в {base}:",
        "convert_bad_format": "Не удалось распознать. Используйте формат '100 EUR'.",
        "convert_unknown_currency": "Неизвестная валюта. Поддерживаются: {currencies}",
        "convert_result": "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        "market_msg": (
            "📊 <b>Базовые ставки по странам Европы</b>\n\n"
            "Здесь указаны ориентировочные тарифы для расчета.\n"
            "• <b>FTL</b> (полная фура) — цена за 1 км пути.\n"
            "• <b>LTL</b> (догруз) — цена за 1 кг веса на 1 км пути.\n\n"
            "🇵🇱 <b>Польша:</b> FTL 1.30 USD/км | LTL 0.0020 USD/кг·км\n"
            "🇩🇪 <b>Германия:</b> FTL 1.70 USD/км | LTL 0.0028 USD/кг·км\n"
            "🇺🇦 <b>Украина:</b> FTL 1.00 USD/км | LTL 0.0018 USD/кг·км\n"
            "🇫🇷 <b>Франция:</b> FTL 1.80 USD/км | LTL 0.0030 USD/кг·км\n"
            "🇮🇹 <b>Италия:</b> FTL 1.75 USD/км | LTL 0.0027 USD/кг·км\n"
            "🇪🇸 <b>Испания:</b> FTL 1.60 USD/км | LTL 0.0025 USD/кг·км\n"
            "🇨🇿 <b>Чехия:</b> FTL 1.40 USD/км | LTL 0.0022 USD/кг·км\n\n"
            "<i>💡 Итоговая ставка при расчете маршрута может отличаться, так как бот автоматически применяет коэффициент стоимости топлива на сегодняшний день.</i>"
        ),
        "help_msg": (
            "❓ <b>Что я умею:</b>\n\n"
            "📍 <b>Расчет маршрута</b> — введи два города, вес груза и тип загрузки, чтобы узнать расстояние, время в пути и ставку.\n"
            "💱 <b>Курсы валют</b> — выбери базовую валюту и смотри курсы с трендом и конвертером.\n"
            "📊 <b>Ставки рынка</b> — ориентировочные средние ставки.\n"
            "🌐 <b>Язык</b> — меняй язык в любой момент.\n\n"
            "Просто нажми кнопку ниже!"
        ),
    },
    "uk": {
        "start": (
            "Привіт, {name}! 👋\n\n"
            "Я твій Logistic Assistant. Моє завдання — допомагати тобі швидко та ефективно управляти логістикою.\n\n"
            "<b>Ось що я вмію:</b>\n"
            "📍 <b>Розрахунок маршруту:</b> Дізнатися відстань та прорахувати ставку на рейс.\n"
            "💱 <b>Курси валют:</b> Отримати актуальні курси обміну.\n"
            "📊 <b>Ставки ринку:</b> Подивитися поточні середні ставки (наприклад, за кг або км).\n\n"
            "Обери потрібну дію в меню нижче!"
        ),
        "btn_calc": "Розрахунок маршруту",
        "btn_rates": "Курси валют",
        "btn_market": "Ставки ринку",
        "btn_lang": "🌐 Мова",
        "btn_help": "❓ Допомога",
        "choose_lang": "Оберіть мову:",
        "lang_set": "Мову змінено на Українську!",
        "calc_msg": "Введіть маршрут у форматі 'Місто А - Місто Б' (наприклад, Краків - Берлін):",
        "calc_bad_format": "Не вдалося розпізнати маршрут. Використовуйте формат 'Місто А - Місто Б'.",
        "calc_not_found": "Не вдалося знайти одне з міст. Перевірте написання і спробуйте ще раз.",
        "calc_ask_weight": "📦 Введіть вагу вантажу в кг (наприклад, 1200):",
        "calc_weight_bad_format": "Введіть коректне додатне число, наприклад 1200",
        "calc_ask_type": "Це повне завантаження чи довантаження?",
        "btn_ftl": "🚛 FTL (повна фура)",
        "btn_ltl": "📦 LTL (довантаження)",
        "calc_result_ftl": (
            "📍 Маршрут: {origin} → {destination}\n"
            "📏 Відстань: {distance:.0f} км\n"
            "📦 Вага: {weight:.0f} кг\n"
            "🚛 Тип: FTL (повне завантаження)\n"
            "💰 Ставка: {rate:.2f} USD ({price_per_km:.2f} USD/км × {distance:.0f} км, тариф {country})"
        ),
        "calc_result_ltl": (
            "📍 Маршрут: {origin} → {destination}\n"
            "📏 Відстань: {distance:.0f} км\n"
            "📦 Вага: {weight:.0f} кг\n"
            "📦 Тип: LTL (довантаження)\n"
            "💰 Ставка: {rate:.2f} USD ({price_per_kg_km:.4f} USD/кг·км × {weight:.0f} кг × {distance:.0f} км, мінімум {min_charge:.0f} USD)"
        ),
        "calc_approx_note": "<i>(приблизна відстань по прямій — сервіс маршрутизації недоступний)</i>",
        "fuel_note": "\n⛽ Дизель: {diesel_eur:.2f} EUR/л (коеф. ×{multiplier:.2f} до бази)",
        "rates_msg": "Отримую актуальні курси...",
        "rates_error": "Не вдалося отримати курси валют. Спробуйте пізніше.",
        "rates_choose_base": "Оберіть базову валюту:",
        "rates_table_title": "💱 Курси валют — база {base} (станом на {date})",
        "rates_trend_note": "<i>Тренд порівняно з попередньою перевіркою курсів. При першій перевірці тренду ще немає.</i>",
        "rates_btn_convert": "🔄 Конвертувати суму",
        "rates_btn_change_base": "🌍 Змінити базову валюту",
        "convert_prompt": "Введіть суму та валюту (наприклад, '100 EUR') для конвертації у {base}:",
        "convert_bad_format": "Не вдалося розпізнати. Використовуйте формат '100 EUR'.",
        "convert_unknown_currency": "Невідома валюта. Підтримуються: {currencies}",
        "convert_result": "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        "market_msg": (
            "📊 <b>Базові ставки по країнах Європи</b>\n\n"
            "Тут вказані орієнтовні тарифи для розрахунку.\n"
            "• <b>FTL</b> (повна фура) — ціна за 1 км шляху.\n"
            "• <b>LTL</b> (довантаження) — ціна за 1 кг ваги на 1 км шляху.\n\n"
            "🇵🇱 <b>Польща:</b> FTL 1.30 USD/км | LTL 0.0020 USD/кг·км\n"
            "🇩🇪 <b>Німеччина:</b> FTL 1.70 USD/км | LTL 0.0028 USD/кг·км\n"
            "🇺🇦 <b>Україна:</b> FTL 1.00 USD/км | LTL 0.0018 USD/кг·км\n"
            "🇫🇷 <b>Франція:</b> FTL 1.80 USD/км | LTL 0.0030 USD/кг·км\n"
            "🇮🇹 <b>Італія:</b> FTL 1.75 USD/км | LTL 0.0027 USD/кг·км\n"
            "🇪🇸 <b>Іспанія:</b> FTL 1.60 USD/км | LTL 0.0025 USD/кг·км\n"
            "🇨🇿 <b>Чехія:</b> FTL 1.40 USD/км | LTL 0.0022 USD/кг·км\n\n"
            "<i>💡 Підсумкова ставка при розрахунку маршруту може відрізнятися, оскільки бот автоматично застосовує коефіцієнт вартості пального на сьогоднішній день.</i>"
        ),
        "help_msg": (
            "❓ <b>Що я вмію:</b>\n\n"
            "📍 <b>Розрахунок маршруту</b> — введіть два міста, вагу вантажу та тип завантаження, щоб дізнатися відстань, час у дорозі та ставку.\n"
            "💱 <b>Курси валют</b> — оберіть базову валюту та дивіться курси з трендом і конвертером.\n"
            "📊 <b>Ставки ринку</b> — орієнтовні середні тарифи.\n"
            "🌐 <b>Мова</b> — змінюйте мову в будь-який момент.\n\n"
            "Просто натисніть кнопку нижче!"
        ),
    },
    "pl": {
        "start": (
            "Cześć, {name}! 👋\n\n"
            "Jestem twoim Logistic Assistant. Moim celem jest pomoc w szybkim i efektywnym zarządzaniu logistyką.\n\n"
            "<b>Oto co potrafię:</b>\n"
            "📍 <b>Kalkulacja trasy:</b> Poznaj odległość i oblicz stawkę za fracht.\n"
            "💱 <b>Kursy walut:</b> Sprawdź aktualne kursy wymiany.\n"
            "📊 <b>Stawki rynkowe:</b> Zobacz aktualne średnie stawki (np. za kg lub km).\n\n"
            "Wybierz opcję z menu poniżej!"
        ),
        "btn_calc": "Kalkulacja trasy",
        "btn_rates": "Kursy walut",
        "btn_market": "Stawki rynkowe",
        "btn_lang": "🌐 Język",
        "btn_help": "❓ Pomoc",
        "choose_lang": "Wybierz język:",
        "lang_set": "Język zmieniony na Polski!",
        "calc_msg": "Wprowadź trasę w formacie 'Miasto A - Miasto B' (np. Kraków - Berlin):",
        "calc_bad_format": "Nie udało się rozpoznać trasy. Użyj formatu 'Miasto A - Miasto B'.",
        "calc_not_found": "Nie udało się znaleźć jednego z miast. Sprawdź pisownię i spróbuj ponownie.",
        "calc_ask_weight": "📦 Podaj wagę ładunku w kg (np. 1200):",
        "calc_weight_bad_format": "Podaj poprawną liczbę dodatnią, np. 1200",
        "calc_ask_type": "Czy to ładunek całopojazdowy (FTL) czy częściowy (LTL)?",
        "btn_ftl": "🚛 FTL (całe auto)",
        "btn_ltl": "📦 LTL (doładunek)",
        "calc_result_ftl": (
            "📍 Trasa: {origin} → {destination}\n"
            "📏 Dystans: {distance:.0f} km\n"
            "📦 Waga: {weight:.0f} kg\n"
            "🚛 Typ: FTL (całopojazdowy)\n"
            "💰 Stawka: {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, taryfa {country})"
        ),
        "calc_result_ltl": (
            "📍 Trasa: {origin} → {destination}\n"
            "📏 Dystans: {distance:.0f} km\n"
            "📦 Waga: {weight:.0f} kg\n"
            "📦 Typ: LTL (doładunek)\n"
            "💰 Stawka: {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, min. {min_charge:.0f} USD)"
        ),
        "calc_approx_note": "<i>(przybliżona odległość w linii prostej — usługa routingu niedostępna)</i>",
        "fuel_note": "\n⛽ Diesel: {diesel_eur:.2f} EUR/l (współczynnik ×{multiplier:.2f} vs baza)",
        "rates_msg": "Pobieranie aktualnych kursów walut...",
        "rates_error": "Nie udało się pobrać kursów walut. Spróbuj później.",
        "rates_choose_base": "Wybierz walutę bazową:",
        "rates_table_title": "💱 Kursy walut — waluta bazowa {base} (na dzień {date})",
        "rates_trend_note": "<i>Trend względem ostatniego sprawdzenia kursów. Przy pierwszym sprawdzeniu trend jeszcze niedostępny.</i>",
        "rates_btn_convert": "🔄 Przelicz kwotę",
        "rates_btn_change_base": "🌍 Zmień walutę bazową",
        "convert_prompt": "Wpisz kwotę i walutę (np. '100 EUR'), aby przeliczyć na {base}:",
        "convert_bad_format": "Nie udało się rozpoznać. Użyj formatu '100 EUR'.",
        "convert_unknown_currency": "Nieznana waluta. Obsługiwane: {currencies}",
        "convert_result": "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        "market_msg": (
            "📊 <b>Bazowe stawki według krajów Europy</b>\n\n"
            "Poniżej znajdują się orientacyjne taryfy do obliczeń.\n"
            "• <b>FTL</b> (całe auto) — cena za 1 km trasy.\n"
            "• <b>LTL</b> (doładunek) — cena za 1 kg wagi na 1 km trasy.\n\n"
            "🇵🇱 <b>Polska:</b> FTL 1.30 USD/km | LTL 0.0020 USD/kg·km\n"
            "🇩🇪 <b>Niemcy:</b> FTL 1.70 USD/km | LTL 0.0028 USD/kg·km\n"
            "🇺🇦 <b>Ukraina:</b> FTL 1.00 USD/km | LTL 0.0018 USD/kg·km\n"
            "🇫🇷 <b>Francja:</b> FTL 1.80 USD/km | LTL 0.0030 USD/kg·km\n"
            "🇮🇹 <b>Włochy:</b> FTL 1.75 USD/km | LTL 0.0027 USD/kg·km\n"
            "🇪🇸 <b>Hiszpania:</b> FTL 1.60 USD/km | LTL 0.0025 USD/kg·km\n"
            "🇨🇿 <b>Czechy:</b> FTL 1.40 USD/km | LTL 0.0022 USD/kg·km\n\n"
            "<i>💡 Końcowa stawka przy obliczaniu trasy może się różnić, ponieważ bot automatycznie stosuje aktualny dodatek paliwowy (Fuel Surcharge).</i>"
        ),
        "help_msg": (
            "❓ <b>Co potrafię:</b>\n\n"
            "📍 <b>Kalkulacja trasy</b> — podaj dwa miasta, wagę i typ ładunku, aby uzyskać dystans, czas przejazdu i szacowaną stawkę.\n"
            "💱 <b>Kursy walut</b> — wybierz walutę bazową, aby sprawdzić kursy z trendem i przelicznikiem.\n"
            "📊 <b>Stawki rynkowe</b> — orientacyjne średnie taryfy transportowe.\n"
            "🌐 <b>Język</b> — zmień język bota w dowolnym momencie.\n\n"
            "Wybierz przycisk poniżej, aby zacząć!"
        ),
    },
    "de": {
        "start": (
            "Hallo, {name}! 👋\n\n"
            "Ich bin dein Logistic Assistant. Mein Ziel ist es, dir bei der schnellen und effizienten Verwaltung deiner Logistik zu helfen.\n\n"
            "<b>Das kann ich tun:</b>\n"
            "📍 <b>Routenberechnung:</b> Finde die Entfernung heraus und berechne die Frachtrate.\n"
            "💱 <b>Wechselkurse:</b> Hol dir die aktuellen Wechselkurse.\n"
            "📊 <b>Marktpreise:</b> Sieh dir die aktuellen Durchschnittspreise an.\n\n"
            "Wähle unten eine Option, um zu beginnen!"
        ),
        "btn_calc": "Routenberechnung",
        "btn_rates": "Wechselkurse",
        "btn_market": "Marktpreise",
        "btn_lang": "🌐 Sprache",
        "btn_help": "❓ Hilfe",
        "choose_lang": "Wähle deine Sprache:",
        "lang_set": "Sprache auf Deutsch geändert!",
        "calc_msg": "Gib deine Route als 'Stadt A - Stadt B' ein (z.B. Krakau - Berlin):",
        "calc_bad_format": "Konnte das nicht erkennen. Bitte im Format 'Stadt A - Stadt B'.",
        "calc_not_found": "Eine der Städte wurde nicht gefunden. Bitte Schreibweise prüfen und erneut versuchen.",
        "calc_ask_weight": "📦 Gib das Ladungsgewicht in kg ein (z.B. 1200):",
        "calc_weight_bad_format": "Bitte gib eine gültige positive Zahl ein, z.B. 1200",
        "calc_ask_type": "Ist es eine Komplettladung (FTL) oder Teilladung (LTL)?",
        "btn_ftl": "🚛 FTL (Komplettladung)",
        "btn_ltl": "📦 LTL (Teilladung)",
        "calc_result_ftl": (
            "📍 Route: {origin} → {destination}\n"
            "📏 Entfernung: {distance:.0f} km\n"
            "📦 Gewicht: {weight:.0f} kg\n"
            "🚛 Typ: FTL (Komplettladung)\n"
            "💰 Rate: {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, Tarif {country})"
        ),
        "calc_result_ltl": (
            "📍 Route: {origin} → {destination}\n"
            "📏 Entfernung: {distance:.0f} km\n"
            "📦 Gewicht: {weight:.0f} kg\n"
            "📦 Typ: LTL (Teilladung)\n"
            "💰 Rate: {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, min. {min_charge:.0f} USD)"
        ),
        "calc_approx_note": "<i>(ungefähre Luftlinie — Routing-Dienst nicht verfügbar)</i>",
        "fuel_note": "\n⛽ Diesel: {diesel_eur:.2f} EUR/L (Faktor ×{multiplier:.2f} zur Basis)",
        "rates_msg": "Aktuelle Wechselkurse werden abgerufen...",
        "rates_error": "Wechselkurse konnten nicht abgerufen werden. Bitte später erneut versuchen.",
        "rates_choose_base": "Wähle die Basiswährung:",
        "rates_table_title": "💱 Wechselkurse — Basis {base} (Stand {date})",
        "rates_trend_note": "<i>Trend im Vergleich zur letzten Kursabfrage. Beim ersten Abruf gibt es noch keinen Trend.</i>",
        "rates_btn_convert": "🔄 Betrag umrechnen",
        "rates_btn_change_base": "🌍 Basiswährung ändern",
        "convert_prompt": "Gib Betrag und Zielwährung ein (z.B. '100 EUR'), um in {base} umzurechnen:",
        "convert_bad_format": "Konnte das nicht erkennen. Bitte im Format '100 EUR'.",
        "convert_unknown_currency": "Unbekannte Währung. Unterstützt: {currencies}",
        "convert_result": "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        "market_msg": (
            "📊 <b>Basis-Frachtraten nach Ländern</b>\n\n"
            "Dies sind die Richt-Tarife für die Berechnungen.\n"
            "• <b>FTL</b> (Komplette Ladung) — Preis pro 1 km.\n"
            "• <b>LTL</b> (Teilladung) — Preis pro 1 kg pro 1 km.\n\n"
            "🇵🇱 <b>Polen:</b> FTL 1.30 USD/km | LTL 0.0020 USD/kg·km\n"
            "🇩🇪 <b>Deutschland:</b> FTL 1.70 USD/km | LTL 0.0028 USD/kg·km\n"
            "🇺🇦 <b>Ukraine:</b> FTL 1.00 USD/km | LTL 0.0018 USD/kg·km\n"
            "🇫🇷 <b>Frankreich:</b> FTL 1.80 USD/km | LTL 0.0030 USD/kg·km\n"
            "🇮🇹 <b>Italien:</b> FTL 1.75 USD/km | LTL 0.0027 USD/kg·km\n"
            "🇪🇸 <b>Spanien:</b> FTL 1.60 USD/km | LTL 0.0025 USD/kg·km\n"
            "🇨🇿 <b>Tschechien:</b> FTL 1.40 USD/km | LTL 0.0022 USD/kg·km\n\n"
            "<i>💡 Die endgültige Rate bei der Routenberechnung kann abweichen, da der Bot automatisch einen aktuellen Treibstoffzuschlag (Fuel Surcharge) anwendet.</i>"
        ),
        "help_msg": (
            "❓ <b>Was ich tun kann:</b>\n\n"
            "📍 <b>Routenberechnung</b> — zwei Städte, Gewicht und Ladungsart eingeben, um Distanz, Fahrzeit und Frachtrate zu berechnen.\n"
            "💱 <b>Wechselkurse</b> — aktuelle Kurse mit Trend und Währungsrechner.\n"
            "📊 <b>Marktpreise</b> — Richtwerte für durchschnittliche Frachtraten.\n"
            "🌐 <b>Sprache</b> — jederzeit die Sprache wechseln.\n\n"
            "Tippe einfach auf eine Schaltfläche unten!"
        ),
    },
    "fr": {
        "start": (
            "Bonjour, {name} ! 👋\n\n"
            "Je suis votre Logistic Assistant. Mon but est de vous aider à gérer votre logistique rapidement et efficacement.\n\n"
            "<b>Voici ce que je peux faire :</b>\n"
            "📍 <b>Calcul d'itinéraire :</b> Découvrez la distance et calculez le taux de fret.\n"
            "💱 <b>Taux de change :</b> Obtenez les taux de change actuels.\n"
            "📊 <b>Taux du marché :</b> Consultez les tarifs moyens actuels.\n\n"
            "Choisissez une option ci-dessous pour commencer !"
        ),
        "btn_calc": "Calcul d'itinéraire",
        "btn_rates": "Taux de change",
        "btn_market": "Taux du marché",
        "btn_lang": "🌐 Langue",
        "btn_help": "❓ Aide",
        "choose_lang": "Choisissez votre langue :",
        "lang_set": "Langue changée en Français !",
        "calc_msg": "Entrez l'itinéraire au format 'Ville A - Ville B' (ex. Cracovie - Berlin) :",
        "calc_bad_format": "Format non reconnu. Utilisez 'Ville A - Ville B'.",
        "calc_not_found": "Impossible de trouver l'une des villes. Vérifiez l'orthographe et réessayez.",
        "calc_ask_weight": "📦 Indiquez le poids du chargement en kg (ex. 1200) :",
        "calc_weight_bad_format": "Veuillez saisir un nombre positif valide, ex. 1200",
        "calc_ask_type": "S'agit-il d'un camion complet (FTL) ou d'un chargement partiel (LTL) ?",
        "btn_ftl": "🚛 FTL (camion complet)",
        "btn_ltl": "📦 LTL (charge partielle)",
        "calc_result_ftl": (
            "📍 Itinéraire : {origin} → {destination}\n"
            "📏 Distance : {distance:.0f} km\n"
            "📦 Poids : {weight:.0f} kg\n"
            "🚛 Type : FTL (camion complet)\n"
            "💰 Tarif : {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, tarif {country})"
        ),
        "calc_result_ltl": (
            "📍 Itinéraire : {origin} → {destination}\n"
            "📏 Distance : {distance:.0f} km\n"
            "📦 Poids : {weight:.0f} kg\n"
            "📦 Type : LTL (charge partielle)\n"
            "💰 Tarif : {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, min. {min_charge:.0f} USD)"
        ),
        "calc_approx_note": "<i>(distance approximative à vol d'oiseau — service d'itinéraire indisponible)</i>",
        "fuel_note": "\n⛽ Diesel : {diesel_eur:.2f} EUR/L (coeff. ×{multiplier:.2f} vs base)",
        "rates_msg": "Récupération des taux de change...",
        "rates_error": "Impossible de récupérer les taux de change. Réessayez plus tard.",
        "rates_choose_base": "Choisissez la devise de base :",
        "rates_table_title": "💱 Taux de change — base {base} (au {date})",
        "rates_trend_note": "<i>Tendance par rapport à la dernière vérification. Pas de tendance lors du premier contrôle.</i>",
        "rates_btn_convert": "🔄 Convertir un montant",
        "rates_btn_change_base": "🌍 Changer de devise de base",
        "convert_prompt": "Entrez le montant et la devise cible (ex. '100 EUR') pour convertir en {base} :",
        "convert_bad_format": "Format non reconnu. Utilisez '100 EUR'.",
        "convert_unknown_currency": "Devise inconnue. Prises en charge : {currencies}",
        "convert_result": "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        "market_msg": (
            "📊 <b>Tarifs de fret de base par pays</b>\n\n"
            "Ce sont les tarifs de référence utilisés pour les calculs.\n"
            "• <b>FTL</b> (Camion complet) — prix pour 1 km.\n"
            "• <b>LTL</b> (Charge partielle) — prix pour 1 kg par 1 km.\n\n"
            "🇵🇱 <b>Pologne :</b> FTL 1.30 USD/km | LTL 0.0020 USD/kg·km\n"
            "🇩🇪 <b>Allemagne :</b> FTL 1.70 USD/km | LTL 0.0028 USD/kg·km\n"
            "🇺🇦 <b>Ukraine :</b> FTL 1.00 USD/km | LTL 0.0018 USD/kg·km\n"
            "🇫🇷 <b>France :</b> FTL 1.80 USD/km | LTL 0.0030 USD/kg·km\n"
            "🇮🇹 <b>Italie :</b> FTL 1.75 USD/km | LTL 0.0027 USD/kg·km\n"
            "🇪🇸 <b>Espagne :</b> FTL 1.60 USD/km | LTL 0.0025 USD/kg·km\n"
            "🇨🇿 <b>Tchéquie :</b> FTL 1.40 USD/km | LTL 0.0022 USD/kg·km\n\n"
            "<i>💡 Le tarif final calculé peut varier, car le bot applique automatiquement une surcharge carburant basée sur les prix actuels du diesel.</i>"
        ),
        "help_msg": (
            "❓ <b>Ce que je peux faire :</b>\n\n"
            "📍 <b>Calcul d'itinéraire</b> — entrez deux villes, le poids et le type de chargement pour estimer la distance, la durée et le tarif.\n"
            "💱 <b>Taux de change</b> — consultez les taux en direct avec tendance et convertisseur.\n"
            "📊 <b>Taux du marché</b> — tarifs moyens indicatifs.\n"
            "🌐 <b>Langue</b> — changez de langue à tout moment.\n\n"
            "Appuyez sur un bouton ci-dessous pour commencer !"
        ),
    },
    "it": {
        "start": (
            "Ciao, {name}! 👋\n\n"
            "Sono il tuo Logistic Assistant. Il mio obiettivo è aiutarti a gestire la logistica in modo rapido ed efficiente.\n\n"
            "<b>Ecco cosa posso fare:</b>\n"
            "📍 <b>Calcolo del percorso:</b> Scopri la distanza e calcola la tariffa di trasporto.\n"
            "💱 <b>Tassi di cambio:</b> Ottieni i tassi di cambio attuali.\n"
            "📊 <b>Tariffe di mercato:</b> Visualizza le tariffe medie attuali.\n\n"
            "Scegli un'opzione qui sotto per iniziare!"
        ),
        "btn_calc": "Calcolo del percorso",
        "btn_rates": "Tassi di cambio",
        "btn_market": "Tariffe di mercato",
        "btn_lang": "🌐 Lingua",
        "btn_help": "❓ Aiuto",
        "choose_lang": "Scegli la tua lingua:",
        "lang_set": "Lingua impostata su Italiano!",
        "calc_msg": "Inserisci il percorso come 'Città A - Città B' (es. Cracovia - Berlino):",
        "calc_bad_format": "Formato non riconosciuto. Usa 'Città A - Città B'.",
        "calc_not_found": "Non è stato possibile trovare una delle città. Controlla l'ortografia e riprova.",
        "calc_ask_weight": "📦 Inserisci il peso del carico in kg (es. 1200):",
        "calc_weight_bad_format": "Inserisci un numero positivo valido, es. 1200",
        "calc_ask_type": "È un carico completo (FTL) o parziale (LTL)?",
        "btn_ftl": "🚛 FTL (camion completo)",
        "btn_ltl": "📦 LTL (carico parziale)",
        "calc_result_ftl": (
            "📍 Percorso: {origin} → {destination}\n"
            "📏 Distanza: {distance:.0f} km\n"
            "📦 Peso: {weight:.0f} kg\n"
            "🚛 Tipo: FTL (camion completo)\n"
            "💰 Tariffa: {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, tariffa {country})"
        ),
        "calc_result_ltl": (
            "📍 Percorso: {origin} → {destination}\n"
            "📏 Distanza: {distance:.0f} km\n"
            "📦 Peso: {weight:.0f} kg\n"
            "📦 Tipo: LTL (carico parziale)\n"
            "💰 Tariffa: {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, min. {min_charge:.0f} USD)"
        ),
        "calc_approx_note": "<i>(distanza approssimativa in linea d'aria — servizio di routing non disponibile)</i>",
        "fuel_note": "\n⛽ Diesel: {diesel_eur:.2f} EUR/L (fattore ×{multiplier:.2f} vs base)",
        "rates_msg": "Recupero dei tassi di cambio...",
        "rates_error": "Impossibile recuperare i tassi di cambio. Riprova più tardi.",
        "rates_choose_base": "Scegli la valuta di base:",
        "rates_table_title": "💱 Tassi di cambio — base {base} (al {date})",
        "rates_trend_note": "<i>Trend rispetto all'ultimo controllo. Al primo controllo non c'è ancora un trend.</i>",
        "rates_btn_convert": "🔄 Converti importo",
        "rates_btn_change_base": "🌍 Cambia valuta di base",
        "convert_prompt": "Inserisci l'importo e la valuta (es. '100 EUR') per convertire in {base}:",
        "convert_bad_format": "Formato non riconosciuto. Usa '100 EUR'.",
        "convert_unknown_currency": "Valuta sconosciuta. Supportate: {currencies}",
        "convert_result": "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        "market_msg": (
            "📊 <b>Tariffe di base del trasporto merci per paese</b>\n\n"
            "Queste sono le tariffe di riferimento utilizzate per i calcoli.\n"
            "• <b>FTL</b> (Camion completo) — prezzo per 1 km.\n"
            "• <b>LTL</b> (Carico parziale) — prezzo per 1 kg per 1 km.\n\n"
            "🇵🇱 <b>Polonia:</b> FTL 1.30 USD/km | LTL 0.0020 USD/kg·km\n"
            "🇩🇪 <b>Germania:</b> FTL 1.70 USD/km | LTL 0.0028 USD/kg·km\n"
            "🇺🇦 <b>Ucraina:</b> FTL 1.00 USD/km | LTL 0.0018 USD/kg·km\n"
            "🇫🇷 <b>Francia:</b> FTL 1.80 USD/km | LTL 0.0030 USD/kg·km\n"
            "🇮🇹 <b>Italia:</b> FTL 1.75 USD/km | LTL 0.0027 USD/kg·km\n"
            "🇪🇸 <b>Spagna:</b> FTL 1.60 USD/km | LTL 0.0025 USD/kg·km\n"
            "🇨🇿 <b>Cechia:</b> FTL 1.40 USD/km | LTL 0.0022 USD/kg·km\n\n"
            "<i>💡 La tariffa finale calcolata può variare poiché il bot applica automaticamente un supplemento carburante in tempo reale basato sui prezzi odierni del diesel.</i>"
        ),
        "help_msg": (
            "❓ <b>Cosa posso fare:</b>\n\n"
            "📍 <b>Calcolo del percorso</b> — inserisci due città, peso e tipo di carico per ottenere distanza, tempo di viaggio e tariffa.\n"
            "💱 <b>Tassi di cambio</b> — visualizza tassi in tempo reale con trend e convertitore.\n"
            "📊 <b>Tariffe di mercato</b> — tariffe medie indicative.\n"
            "🌐 <b>Lingua</b> — cambia lingua in qualsiasi momento.\n\n"
            "Tocca un pulsante qui sotto per iniziare!"
        ),
    },
    "es": {
        "start": (
            "¡Hola, {name}! 👋\n\n"
            "Soy tu Logistic Assistant. Mi objetivo es ayudarte a gestionar tu logística de forma rápida y eficiente.\n\n"
            "<b>Esto es lo que puedo hacer:</b>\n"
            "📍 <b>Cálculo de ruta:</b> Descubre la distancia y calcula la tarifa de flete.\n"
            "💱 <b>Tipos de cambio:</b> Obtén los tipos de cambio actuales.\n"
            "📊 <b>Tarifas del mercado:</b> Ve las tarifas promedio actuales.\n\n"
            "¡Elige una opción abajo para empezar!"
        ),
        "btn_calc": "Cálculo de ruta",
        "btn_rates": "Tipos de cambio",
        "btn_market": "Tarifas del mercado",
        "btn_lang": "🌐 Idioma",
        "btn_help": "❓ Ayuda",
        "choose_lang": "Elige tu idioma:",
        "lang_set": "¡Idioma cambiado a Español!",
        "calc_msg": "Ingresa la ruta como 'Ciudad A - Ciudad B' (ej. Cracovia - Berlín):",
        "calc_bad_format": "No pude reconocer eso. Usa el formato 'Ciudad A - Ciudad B'.",
        "calc_not_found": "No pude encontrar una de las ciudades. Revisa la ortografía e intenta de nuevo.",
        "calc_ask_weight": "📦 Ingresa el peso de la carga en kg (ej. 1200):",
        "calc_weight_bad_format": "Por favor ingresa un número positivo válido, ej. 1200",
        "calc_ask_type": "¿Es camión completo (FTL) o carga parcial (LTL)?",
        "btn_ftl": "🚛 FTL (camión completo)",
        "btn_ltl": "📦 LTL (carga parcial)",
        "calc_result_ftl": (
            "📍 Ruta: {origin} → {destination}\n"
            "📏 Distancia: {distance:.0f} km\n"
            "📦 Peso: {weight:.0f} kg\n"
            "🚛 Tipo: FTL (camión completo)\n"
            "💰 Tarifa: {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, tarifa {country})"
        ),
        "calc_result_ltl": (
            "📍 Ruta: {origin} → {destination}\n"
            "📏 Distancia: {distance:.0f} km\n"
            "📦 Peso: {weight:.0f} kg\n"
            "📦 Tipo: LTL (carga parcial)\n"
            "💰 Tarifa: {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, mín. {min_charge:.0f} USD)"
        ),
        "calc_approx_note": "<i>(distancia aproximada en línea recta — servicio de rutas no disponible)</i>",
        "fuel_note": "\n⛽ Diésel: {diesel_eur:.2f} EUR/L (factor ×{multiplier:.2f} vs base)",
        "rates_msg": "Obteniendo los tipos de cambio actuales...",
        "rates_error": "No se pudieron obtener los tipos de cambio. Inténtalo más tarde.",
        "rates_choose_base": "Elige la moneda base:",
        "rates_table_title": "💱 Tipos de cambio — base {base} (al {date})",
        "rates_trend_note": "<i>Tendencia respecto a la última comprobación. En la primera comprobación aún no hay tendencia.</i>",
        "rates_btn_convert": "🔄 Convertir importe",
        "rates_btn_change_base": "🌍 Cambiar moneda base",
        "convert_prompt": "Ingresa el importe y la moneda (ej. '100 EUR') para convertir a {base}:",
        "convert_bad_format": "No pude reconocer eso. Usa el formato '100 EUR'.",
        "convert_unknown_currency": "Moneda desconocida. Soportadas: {currencies}",
        "convert_result": "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        "market_msg": (
            "📊 <b>Tarifas base de flete por país</b>\n\n"
            "Estas son las tarifas de referencia utilizadas para los cálculos.\n"
            "• <b>FTL</b> (Camión completo) — precio por 1 km.\n"
            "• <b>LTL</b> (Carga parcial) — precio por 1 kg por 1 km.\n\n"
            "🇵🇱 <b>Polonia:</b> FTL 1.30 USD/km | LTL 0.0020 USD/kg·km\n"
            "🇩🇪 <b>Alemania:</b> FTL 1.70 USD/km | LTL 0.0028 USD/kg·km\n"
            "🇺🇦 <b>Ucrania:</b> FTL 1.00 USD/km | LTL 0.0018 USD/kg·km\n"
            "🇫🇷 <b>Francia:</b> FTL 1.80 USD/km | LTL 0.0030 USD/kg·km\n"
            "🇮🇹 <b>Italia:</b> FTL 1.75 USD/km | LTL 0.0027 USD/kg·km\n"
            "🇪🇸 <b>España:</b> FTL 1.60 USD/km | LTL 0.0025 USD/kg·km\n"
            "🇨🇿 <b>Chequia:</b> FTL 1.40 USD/km | LTL 0.0022 USD/kg·km\n\n"
            "<i>💡 La tarifa final calculada puede variar, ya que el bot aplica automáticamente un recargo por combustible basado en los precios actuales del diésel.</i>"
        ),
        "help_msg": (
            "❓ <b>Qué puedo hacer:</b>\n\n"
            "📍 <b>Cálculo de ruta</b> — ingresa dos ciudades, peso y tipo de carga para estimar distancia, tiempo y tarifa.\n"
            "💱 <b>Tipos de cambio</b> — consulta tipos actuales con tendencia y conversor.\n"
            "📊 <b>Tarifas del mercado</b> — tarifas promedio de referencia.\n"
            "🌐 <b>Idioma</b> — cambia de idioma en cualquier momento.\n\n"
            "¡Pulsa un botón abajo para empezar!"
        ),
    },
}

# Every menu-button label across every language — used so FSM state handlers
# know to let a button press fall through to its own handler instead of swallowing it.
ALL_MENU_BUTTON_TEXTS = {
    TEXTS[lang][key]
    for lang in TEXTS
    for key in ("btn_calc", "btn_rates", "btn_market", "btn_lang", "btn_help")
}


def tr(lang: str, key: str) -> str:
    """Look up a text key for lang, falling back to English if missing."""
    return TEXTS.get(lang, TEXTS["en"]).get(key, TEXTS["en"][key])


def get_keyboard(lang: str) -> types.ReplyKeyboardMarkup:
    return types.ReplyKeyboardMarkup(
        keyboard=[
            [types.KeyboardButton(text=tr(lang, "btn_calc")), types.KeyboardButton(text=tr(lang, "btn_rates"))],
            [types.KeyboardButton(text=tr(lang, "btn_market")), types.KeyboardButton(text=tr(lang, "btn_lang"))],
            [types.KeyboardButton(text=tr(lang, "btn_help"))],
        ],
        resize_keyboard=True,
    )


def user_lang(user_id: int) -> str:
    return users_lang.get(user_id, "en")


def parse_route_input(raw: str) -> tuple[str, str] | None:
    """Split 'City A - City B' while preserving hyphenated city names like 'Bielsko-Biała - Berlin'."""
    text = (raw or "").strip()
    separator = next((sep for sep in ROUTE_SEPARATORS if sep in text), None)
    if not separator:
        return None
    origin, destination = [part.strip() for part in text.split(separator, 1)]
    if not origin or not destination:
        return None
    return origin, destination


@dp.message(CommandStart())
async def start_cmd(message: types.Message, state: FSMContext):
    await state.clear()
    lang = user_lang(message.from_user.id)
    safe_name = html.escape(message.from_user.first_name or "there")
    await message.answer(
        tr(lang, "start").format(name=safe_name),
        reply_markup=get_keyboard(lang),
    )


@dp.message(Command("help"))
@dp.message(F.text.in_([tr(lang, "btn_help") for lang in TEXTS]))
async def help_btn(message: types.Message, state: FSMContext):
    await state.clear()
    lang = user_lang(message.from_user.id)
    await message.answer(tr(lang, "help_msg"), reply_markup=get_keyboard(lang))


@dp.message(F.text.in_([tr(lang, "btn_lang") for lang in TEXTS]))
async def lang_btn(message: types.Message, state: FSMContext):
    await state.clear()
    ikb = types.InlineKeyboardMarkup(
        inline_keyboard=[
            [
                types.InlineKeyboardButton(text="\U0001F1EC\U0001F1E7 English", callback_data="lang_en"),
                types.InlineKeyboardButton(text="\U0001F1F7\U0001F1FA Русский", callback_data="lang_ru"),
            ],
            [
                types.InlineKeyboardButton(text="\U0001F1FA\U0001F1E6 Українська", callback_data="lang_uk"),
                types.InlineKeyboardButton(text="\U0001F1F5\U0001F1F1 Polski", callback_data="lang_pl"),
            ],
            [
                types.InlineKeyboardButton(text="\U0001F1E9\U0001F1EA Deutsch", callback_data="lang_de"),
                types.InlineKeyboardButton(text="\U0001F1EB\U0001F1F7 Français", callback_data="lang_fr"),
            ],
            [
                types.InlineKeyboardButton(text="\U0001F1EE\U0001F1F9 Italiano", callback_data="lang_it"),
                types.InlineKeyboardButton(text="\U0001F1EA\U0001F1F8 Español", callback_data="lang_es"),
            ],
        ]
    )
    lang = user_lang(message.from_user.id)
    await message.answer(tr(lang, "choose_lang"), reply_markup=ikb)


@dp.callback_query(F.data.startswith("lang_"))
async def set_lang(callback: types.CallbackQuery):
    selected_lang = callback.data.split("_", 1)[1]
    if selected_lang not in TEXTS:
        selected_lang = "en"
    users_lang[callback.from_user.id] = selected_lang
    try:
        await callback.message.delete()
    except Exception:
        pass
    safe_name = html.escape(callback.from_user.first_name or "there")
    await callback.message.answer(tr(selected_lang, "lang_set"))
    await callback.message.answer(
        tr(selected_lang, "start").format(name=safe_name),
        reply_markup=get_keyboard(selected_lang),
    )
    await callback.answer()


@dp.message(F.text.in_([tr(lang, "btn_calc") for lang in TEXTS]))
async def calc_route_btn(message: types.Message, state: FSMContext):
    lang = user_lang(message.from_user.id)
    await state.set_state(RouteStates.waiting_for_route)
    await message.answer(tr(lang, "calc_msg"))


async def geocode(session: aiohttp.ClientSession, city: str) -> tuple[float, float, str, str] | None:
    """Look up a city's coordinates, country name, and ISO-2 code via OpenStreetMap Nominatim."""
    url = "https://nominatim.openstreetmap.org/search"
    params = {
        "q": city,
        "format": "json",
        "limit": 1,
        "addressdetails": 1,
        "accept-language": "en",
    }
    headers = {"User-Agent": "logistics-bot/1.1 (https://github.com/sla1derrr/logistics-bot)"}
    try:
        async with session.get(url, params=params, headers=headers, timeout=HTTP_TIMEOUT) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            if not data:
                return None
            item = data[0]
            address = item.get("address", {})
            country = address.get("country", "default")
            country_code = (address.get("country_code") or "").upper()
            return float(item["lat"]), float(item["lon"]), country, country_code
    except Exception:
        logger.exception("Geocoding request failed for city=%r", city)
        return None


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Straight-line distance — used only as a fallback if road routing fails."""
    r = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return r * 2 * atan2(sqrt(a), sqrt(1 - a))


async def get_road_route(
    session: aiohttp.ClientSession,
    origin_coords: tuple[float, float],
    destination_coords: tuple[float, float],
) -> tuple[float, float] | None:
    """Real driving distance/duration via the public OSRM demo server."""
    lat1, lon1 = origin_coords
    lat2, lon2 = destination_coords
    url = f"https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}"
    params = {"overview": "false"}
    try:
        async with session.get(url, params=params, timeout=HTTP_TIMEOUT) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            if data.get("code") != "Ok" or not data.get("routes"):
                return None
            route = data["routes"][0]
            return route["distance"] / 1000, route["duration"] / 60
    except Exception:
        logger.exception("OSRM routing request failed")
        return None


async def fetch_fuel_multiplier(
    session: aiohttp.ClientSession,
    country: str,
    country_code: str = "",
) -> tuple[float, float] | None:
    """
    Returns (multiplier, diesel_price_eur_per_l) for the given country, or None
    if the country isn't covered or the request fails. Converts local currency
    prices (e.g., PLN, CZK, UAH) to EUR before computing the multiplier.
    """
    iso2 = (country_code or COUNTRY_TO_ISO2.get(country, "")).upper()
    if not iso2:
        return None
    try:
        async with session.get(FUEL_PRICE_API_URL, params={"source": "logistics-bot"}, timeout=HTTP_TIMEOUT) as resp:
            if resp.status != 200:
                return None
            payload = await resp.json()
            if not payload.get("success"):
                return None
            country_data = payload.get("data", {}).get(iso2)
            if not country_data:
                return None
            diesel_price = country_data.get("prices", {}).get("diesel")
            if not diesel_price:
                return None

            currency = (
                country_data.get("currencies", {}).get("diesel")
                or country_data.get("currency")
                or country_data.get("local_currency")
                or "EUR"
            ).upper()

            if currency == "EUR":
                diesel_eur = float(diesel_price)
            else:
                eur_rates = await fetch_live_rates(session, "EUR")
                if not eur_rates or not eur_rates.get(currency):
                    return None
                diesel_eur = float(diesel_price) / float(eur_rates[currency])

            multiplier = diesel_eur / REFERENCE_DIESEL_EUR_PER_L
            multiplier = max(FUEL_MULTIPLIER_MIN, min(FUEL_MULTIPLIER_MAX, multiplier))
            return multiplier, diesel_eur
    except Exception:
        logger.exception("Failed to fetch live fuel prices")
        return None


@dp.message(RouteStates.waiting_for_route, ~F.text.in_(ALL_MENU_BUTTON_TEXTS))
async def process_route(message: types.Message, state: FSMContext):
    lang = user_lang(message.from_user.id)
    parsed = parse_route_input(message.text or "")
    if not parsed:
        await message.answer(tr(lang, "calc_bad_format"))
        return

    origin, destination = parsed

    async with aiohttp.ClientSession() as session:
        origin_geo = await geocode(session, origin)
        destination_geo = await geocode(session, destination)
        if not origin_geo or not destination_geo:
            await message.answer(tr(lang, "calc_not_found"))
            return

        origin_lat, origin_lon, origin_country, origin_country_code = origin_geo
        dest_lat, dest_lon, _, _ = destination_geo
        road_result = await get_road_route(session, (origin_lat, origin_lon), (dest_lat, dest_lon))

    if road_result:
        distance, duration_min = road_result
        approx = False
    else:
        distance = haversine_km(origin_lat, origin_lon, dest_lat, dest_lon)
        duration_min = None
        approx = True

    await state.update_data(
        origin=origin,
        destination=destination,
        distance=distance,
        duration_min=duration_min,
        approx=approx,
        origin_country=origin_country,
        origin_country_code=origin_country_code,
    )
    await state.set_state(RouteStates.waiting_for_weight)
    await message.answer(tr(lang, "calc_ask_weight"))


@dp.message(RouteStates.waiting_for_weight, ~F.text.in_(ALL_MENU_BUTTON_TEXTS))
async def process_weight(message: types.Message, state: FSMContext):
    lang = user_lang(message.from_user.id)
    try:
        weight = float((message.text or "").strip().replace(",", "."))
        if weight <= 0:
            raise ValueError
    except ValueError:
        await message.answer(tr(lang, "calc_weight_bad_format"))
        return

    await state.update_data(weight=weight)

    ikb = types.InlineKeyboardMarkup(
        inline_keyboard=[[
            types.InlineKeyboardButton(text=tr(lang, "btn_ftl"), callback_data="loadtype_ftl"),
            types.InlineKeyboardButton(text=tr(lang, "btn_ltl"), callback_data="loadtype_ltl"),
        ]]
    )
    await message.answer(tr(lang, "calc_ask_type"), reply_markup=ikb)


@dp.callback_query(F.data.startswith("loadtype_"))
async def process_load_type(callback: types.CallbackQuery, state: FSMContext):
    lang = user_lang(callback.from_user.id)
    load_type = callback.data.split("_", 1)[1]
    data = await state.get_data()

    if not data or "origin" not in data or "weight" not in data:
        await callback.answer(
            "⏳ Session expired or bot restarted. Please start a new route calculation from the menu.",
            show_alert=True,
        )
        return

    origin = html.escape(str(data["origin"]))
    destination = html.escape(str(data["destination"]))
    distance = data["distance"]
    weight = data["weight"]
    origin_country = data.get("origin_country", "default")
    origin_country_code = data.get("origin_country_code", "")
    safe_country = html.escape(str(origin_country))
    approx = data.get("approx", False)
    duration_min = data.get("duration_min")

    if load_type == "ftl":
        base_price_per_km = FTL_RATE_PER_KM_BY_COUNTRY.get(origin_country, FTL_RATE_PER_KM_BY_COUNTRY["default"])

        async with aiohttp.ClientSession() as session:
            fuel_result = await fetch_fuel_multiplier(session, origin_country, origin_country_code)

        if fuel_result:
            multiplier, diesel_eur = fuel_result
            price_per_km = base_price_per_km * multiplier
            fuel_note = tr(lang, "fuel_note").format(diesel_eur=diesel_eur, multiplier=multiplier)
        else:
            price_per_km = base_price_per_km
            fuel_note = ""

        rate = distance * price_per_km
        text = tr(lang, "calc_result_ftl").format(
            origin=origin,
            destination=destination,
            distance=distance,
            weight=weight,
            rate=rate,
            price_per_km=price_per_km,
            country=safe_country,
        ) + fuel_note
    else:
        base_ltl_rate = LTL_RATE_PER_KG_KM_BY_COUNTRY.get(origin_country, LTL_RATE_PER_KG_KM_BY_COUNTRY["default"])
        rate = max(distance * weight * base_ltl_rate, LTL_MIN_CHARGE_USD)
        text = tr(lang, "calc_result_ltl").format(
            origin=origin,
            destination=destination,
            distance=distance,
            weight=weight,
            rate=rate,
            price_per_kg_km=base_ltl_rate,
            min_charge=LTL_MIN_CHARGE_USD,
        )

    if duration_min is not None:
        hours, minutes = divmod(int(duration_min), 60)
        text += f"\n\u23F1 {hours}h {minutes}m" if hours else f"\n\u23F1 {minutes}m"
    if approx:
        text += "\n" + tr(lang, "calc_approx_note")

    await state.clear()
    await callback.answer()
    await callback.message.edit_text(text)
    await callback.message.answer("\u2705", reply_markup=get_keyboard(lang))


def _load_rate_history() -> dict:
    if not os.path.exists(RATE_HISTORY_FILE):
        return {}
    try:
        with open(RATE_HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        logger.exception("Failed to read rate history file")
        return {}


def _save_rate_history(data: dict) -> None:
    try:
        with open(RATE_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        logger.exception("Failed to write rate history file")


async def fetch_live_rates(session: aiohttp.ClientSession, base: str) -> dict | None:
    try:
        async with session.get(f"https://open.er-api.com/v6/latest/{base}", timeout=HTTP_TIMEOUT) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            if data.get("result") != "success":
                return None
            return data["rates"]
    except Exception:
        logger.exception("Failed to fetch live exchange rates")
        return None


async def get_rates_with_trend(base: str) -> tuple[dict, dict, str] | None:
    async with aiohttp.ClientSession() as session:
        live_rates = await fetch_live_rates(session, base)
    if not live_rates:
        return None

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    current = {cur: live_rates[cur] for cur in SUPPORTED_CURRENCIES if cur in live_rates and cur != base}

    async with _history_lock:
        history = _load_rate_history()
        base_history = history.get(base, {})
        previous_dates = sorted(d for d in base_history if d < today)

        trend = {}
        if previous_dates:
            previous = base_history[previous_dates[-1]]
            for cur, rate in current.items():
                if cur in previous and previous[cur]:
                    trend[cur] = (rate - previous[cur]) / previous[cur] * 100

        base_history[today] = current
        for old_date in sorted(base_history)[:-30]:
            del base_history[old_date]
        history[base] = base_history
        _save_rate_history(history)

    return current, trend, today


def format_rates_table(current: dict, trend: dict) -> str:
    lines = []
    for cur in SUPPORTED_CURRENCIES:
        if cur not in current:
            continue
        rate = current[cur]
        if cur in trend:
            pct = trend[cur]
            arrow = "\u25B2" if pct > 0.005 else "\u25BC" if pct < -0.005 else "\u25B6"
            trend_str = f"{arrow} {abs(pct):.2f}%"
        else:
            trend_str = "\u2014"
        lines.append(f"{cur:<5}{rate:>12.4f}   {trend_str}")
    return "\n".join(lines)


def base_currency_keyboard(callback_prefix: str) -> types.InlineKeyboardMarkup:
    buttons = [
        types.InlineKeyboardButton(text=cur, callback_data=f"{callback_prefix}_{cur}")
        for cur in SUPPORTED_CURRENCIES
    ]
    rows = [buttons[i:i + 4] for i in range(0, len(buttons), 4)]
    return types.InlineKeyboardMarkup(inline_keyboard=rows)


def rates_action_keyboard(lang: str, base: str) -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup(
        inline_keyboard=[
            [types.InlineKeyboardButton(text=tr(lang, "rates_btn_convert"), callback_data=f"rconvert_{base}")],
            [types.InlineKeyboardButton(text=tr(lang, "rates_btn_change_base"), callback_data="rchangebase")],
        ]
    )


@dp.message(F.text.in_([tr(lang, "btn_rates") for lang in TEXTS]))
async def rates_btn(message: types.Message, state: FSMContext):
    await state.clear()
    lang = user_lang(message.from_user.id)
    await message.answer(tr(lang, "rates_choose_base"), reply_markup=base_currency_keyboard("rbase"))


@dp.callback_query(F.data.startswith("rbase_"))
async def rates_base_selected(callback: types.CallbackQuery, state: FSMContext):
    base = callback.data.split("_", 1)[1]
    lang = user_lang(callback.from_user.id)
    await callback.answer()
    await callback.message.edit_text(tr(lang, "rates_msg"))

    result = await get_rates_with_trend(base)
    if not result:
        await callback.message.edit_text(tr(lang, "rates_error"))
        return

    current, trend, date_str = result
    table = html.escape(format_rates_table(current, trend))
    title = tr(lang, "rates_table_title").format(base=base, date=date_str)
    text = f"{title}\n\n<pre>{table}</pre>\n\n{tr(lang, 'rates_trend_note')}"

    await state.update_data(base=base, rates=current)
    await callback.message.edit_text(text, reply_markup=rates_action_keyboard(lang, base))


@dp.callback_query(F.data == "rchangebase")
async def rates_change_base(callback: types.CallbackQuery, state: FSMContext):
    lang = user_lang(callback.from_user.id)
    await callback.answer()
    await callback.message.edit_text(tr(lang, "rates_choose_base"), reply_markup=base_currency_keyboard("rbase"))


@dp.callback_query(F.data.startswith("rconvert_"))
async def rates_convert_start(callback: types.CallbackQuery, state: FSMContext):
    base = callback.data.split("_", 1)[1]
    lang = user_lang(callback.from_user.id)
    data = await state.get_data()
    await state.set_data({**data, "base": base})
    await state.set_state(RatesStates.waiting_for_amount)
    await callback.answer()
    await callback.message.answer(tr(lang, "convert_prompt").format(base=base))


@dp.message(RatesStates.waiting_for_amount, ~F.text.in_(ALL_MENU_BUTTON_TEXTS))
async def rates_convert_process(message: types.Message, state: FSMContext):
    lang = user_lang(message.from_user.id)
    data = await state.get_data()
    base = data.get("base", "USD")
    rates = data.get("rates") or {}

    parts = (message.text or "").strip().split()
    if len(parts) != 2:
        await message.answer(tr(lang, "convert_bad_format"))
        return

    amount_str, target = parts
    target = target.upper()
    try:
        amount = float(amount_str.replace(",", "."))
    except ValueError:
        await message.answer(tr(lang, "convert_bad_format"))
        return

    # Auto-recover live rates if server woke up from sleep and FSM memory was cleared
    if target != base and target in SUPPORTED_CURRENCIES and target not in rates:
        async with aiohttp.ClientSession() as session:
            live_rates = await fetch_live_rates(session, base)
        if live_rates:
            rates = {cur: live_rates[cur] for cur in SUPPORTED_CURRENCIES if cur in live_rates and cur != base}
            await state.update_data(rates=rates)

    if target == base:
        converted = amount
        from_cur = base
        to_cur = target
    elif target in rates and rates[target]:
        converted = amount / rates[target]
        from_cur = target
        to_cur = base
    else:
        await message.answer(tr(lang, "convert_unknown_currency").format(currencies=", ".join(SUPPORTED_CURRENCIES)))
        return

    await state.set_state(None)
    await message.answer(
        tr(lang, "convert_result").format(amount=amount, from_cur=from_cur, converted=converted, to_cur=to_cur),
        reply_markup=rates_action_keyboard(lang, base),
    )


@dp.message(F.text.in_([tr(lang, "btn_market") for lang in TEXTS]))
async def market_btn(message: types.Message, state: FSMContext):
    await state.clear()
    lang = user_lang(message.from_user.id)
    await message.answer(tr(lang, "market_msg"))


def create_bot(token: str) -> Bot:
    return Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))


def build_webhook_secret(token: str) -> str:
    custom = os.getenv("WEBHOOK_SECRET")
    if custom:
        return custom
    return hashlib.sha256(f"logistics-bot:{token}".encode("utf-8")).hexdigest()[:32]


async def health_handler(request: web.Request) -> web.Response:
    return web.json_response({"status": "ok", "service": "logistics-bot"})


def create_webhook_app(bot: Bot, webhook_url: str, webhook_path: str, webhook_secret: str) -> web.Application:
    async def on_startup(app: web.Application):
        full_url = f"{webhook_url}{webhook_path}"
        logger.info("Setting Telegram webhook to %s", full_url)
        await bot.set_webhook(
            url=full_url,
            secret_token=webhook_secret,
            drop_pending_updates=False,
        )

    # Note: Do NOT delete webhook on shutdown — on Render free tier, instances
    # sleep after 15 min idle and must remain registered so Telegram traffic
    # automatically wakes the service on the next message.
    app = web.Application()
    app.router.add_get("/", health_handler)
    app.router.add_get("/health", health_handler)
    app.on_startup.append(on_startup)

    webhook_handler = SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=webhook_secret,
    )
    webhook_handler.register(app, path=webhook_path)
    setup_application(app, dp, bot=bot)
    return app


def run() -> None:
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError("BOT_TOKEN is not set. Add it to your .env file or hosting Environment Variables.")

    bot = create_bot(token)
    webhook_base = (os.getenv("WEBHOOK_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")

    if webhook_base:
        webhook_path = os.getenv("WEBHOOK_PATH", "/webhook")
        if not webhook_path.startswith("/"):
            webhook_path = "/" + webhook_path
        webhook_secret = build_webhook_secret(token)
        port = int(os.getenv("PORT", "8080"))
        logger.info("Starting in WEBHOOK mode on 0.0.0.0:%s (base=%s)", port, webhook_base)
        app = create_webhook_app(bot, webhook_base, webhook_path, webhook_secret)
        web.run_app(app, host="0.0.0.0", port=port)
    else:
        async def start_polling():
            logger.info("Starting in POLLING mode (local)")
            await bot.delete_webhook(drop_pending_updates=True)
            await dp.start_polling(bot)

        asyncio.run(start_polling())


if __name__ == "__main__":
    run()
