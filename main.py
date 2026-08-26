import asyncio
import json
import logging
import os
from datetime import datetime, timezone

import aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN))
dp = Dispatcher(storage=MemoryStorage())

# in-memory storage for user language (swap for a DB/SQLite if you need persistence)
users_lang: dict[int, str] = {}

# Currencies most relevant for logistics between Europe / Ukraine / Russia / China / Turkey
SUPPORTED_CURRENCIES = ["USD", "EUR", "PLN", "UAH", "RUB", "GBP", "CNY", "TRY"]
RATE_HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rate_history.json")
_history_lock = asyncio.Lock()

# --- Freight rates -----------------------------------------------------------
# Ставка FTL (полная фура) в USD за км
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

# Ставка LTL (догруз) в USD за 1 кг на 1 км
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

# --- Live fuel surcharge -------------------------------------------------
REFERENCE_DIESEL_EUR_PER_L = 1.60
FUEL_PRICE_API_URL = "https://openvan.camp/api/fuel/prices"

# Словарь для запроса цен на топливо (теперь с поддержкой локальных названий)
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


class RouteStates(StatesGroup):
    waiting_for_route = State()
    waiting_for_weight = State()


class RatesStates(StatesGroup):
    waiting_for_amount = State()


TEXTS = {
    'en': {
        'start': "Hello, {name}! 👋\n\nI am your Logistic Assistant. My goal is to help you manage your logistics operations quickly and efficiently.\n\n**Here is what I can do:**\n📍 **Calculate Route:** Find the distance and calculate the freight rate for your trip.\n💱 **Exchange Rates:** Get the latest currency exchange rates.\n📊 **Market Rates:** View up-to-date average rates (e.g., per kg or per km).\n\nChoose an option below to get started!",
        'btn_calc': "Calculate Route",
        'btn_rates': "Exchange Rates",
        'btn_market': "Market Rates",
        'btn_lang': "🌐 Language",
        'btn_help': "❓ Help",
        'choose_lang': "Choose your language:",
        'lang_set': "Language set to English!",
        'calc_msg': "Enter your route as 'City A - City B' (e.g., Krakow - Berlin):",
        'calc_bad_format': "I couldn't parse that. Please use the format 'City A - City B'.",
        'calc_not_found': "I couldn't find one of these cities. Please check the spelling and try again.",
        'calc_ask_weight': "📦 Enter the cargo weight in kg (e.g. 1200):",
        'calc_weight_bad_format': "Please enter a valid positive number, e.g. 1200",
        'calc_ask_type': "Is this a full truck load or partial?",
        'btn_ftl': "🚛 FTL (full truck)",
        'btn_ltl': "📦 LTL (partial load)",
        'calc_result_ftl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n🚛 Type: FTL (full truck)\n💰 Rate: {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, {country} tariff)",
        'calc_result_ltl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n📦 Type: LTL (partial load)\n💰 Rate: {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, min {min_charge:.0f} USD)",
        'calc_approx_note': "_(approximate straight-line distance — routing service unavailable)_",
        'rates_msg': "Fetching current exchange rates...",
        'rates_error': "Sorry, I couldn't fetch exchange rates right now. Please try again later.",
        'rates_choose_base': "Choose a base currency:",
        'rates_table_title': "💱 Exchange rates — base {base} (as of {date})",
        'rates_trend_note': "_Trend vs the last time rates were checked. First check has no trend yet._",
        'rates_btn_convert': "🔄 Convert amount",
        'rates_btn_change_base': "🌍 Change base currency",
        'convert_prompt': "Enter amount and target currency (e.g. '100 EUR') to convert to {base}:",
        'convert_bad_format': "I couldn't parse that. Use the format '100 EUR'.",
        'convert_unknown_currency': "Unknown currency. Supported: {currencies}",
        'convert_result': "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        'market_msg': (
            "📊 **Base Freight Rates by Country**\n\n"
            "These are the baseline tariffs used for calculations.\n"
            "• **FTL** (Full Truck) — price per 1 km.\n"
            "• **LTL** (Partial Load) — price per 1 kg per 1 km.\n\n"
            "🇵🇱 **Poland:** FTL 1.30 USD/km | LTL 0.0020 USD/kg·km\n"
            "🇩🇪 **Germany:** FTL 1.70 USD/km | LTL 0.0028 USD/kg·km\n"
            "🇺🇦 **Ukraine:** FTL 1.00 USD/km | LTL 0.0018 USD/kg·km\n"
            "🇫🇷 **France:** FTL 1.80 USD/km | LTL 0.0030 USD/kg·km\n"
            "🇮🇹 **Italy:** FTL 1.75 USD/km | LTL 0.0027 USD/kg·km\n"
            "🇪🇸 **Spain:** FTL 1.60 USD/km | LTL 0.0025 USD/kg·km\n"
            "🇨🇿 **Czechia:** FTL 1.40 USD/km | LTL 0.0022 USD/kg·km\n\n"
            "_💡 The final calculated rate may vary as the bot automatically applies a live Fuel Surcharge based on today's diesel prices._"
        ),
        'help_msg': "❓ **What I can do:**\n\n📍 **Calculate Route** — enter two cities, cargo weight and load type to get distance, ETA, and an estimated rate.\n💱 **Exchange Rates** — pick a base currency to see live rates with a daily trend and a built-in converter.\n📊 **Market Rates** — view indicative average freight rates.\n🌐 **Language** — switch the bot's language at any time.\n\nJust tap a button below to get started!",
    },
    'ru': {
        'start': "Привет, {name}! 👋\n\nЯ твой Logistic Assistant. Моя задача — помогать тебе быстро и эффективно управлять логистикой.\n\n**Вот что я умею:**\n📍 **Расчет маршрута:** Узнать расстояние и просчитать ставку на рейс.\n💱 **Курсы валют:** Получить актуальные курсы обмена.\n📊 **Ставки рынка:** Посмотреть текущие средние ставки (например, за кг или км).\n\nВыбери нужное действие в меню ниже!",
        'btn_calc': "Расчет маршрута",
        'btn_rates': "Курсы валют",
        'btn_market': "Ставки рынка",
        'btn_lang': "🌐 Язык",
        'btn_help': "❓ Помощь",
        'choose_lang': "Выберите язык:",
        'lang_set': "Язык изменен на Русский!",
        'calc_msg': "Введите маршрут в формате 'Город А - Город Б' (например, Краков - Берлин):",
        'calc_bad_format': "Не удалось распознать маршрут. Используйте формат 'Город А - Город Б'.",
        'calc_not_found': "Не удалось найти один из городов. Проверьте написание и попробуйте снова.",
        'calc_ask_weight': "📦 Введите вес груза в кг (например, 1200):",
        'calc_weight_bad_format': "Введите корректное положительное число, например 1200",
        'calc_ask_type': "Это полная загрузка или догруз?",
        'btn_ftl': "🚛 FTL (полная)",
        'btn_ltl': "📦 LTL (догруз)",
        'calc_result_ftl': "📍 Маршрут: {origin} → {destination}\n📏 Расстояние: {distance:.0f} км\n📦 Вес: {weight:.0f} кг\n🚛 Тип: FTL (полная загрузка)\n💰 Ставка: {rate:.2f} USD ({price_per_km:.2f} USD/км × {distance:.0f} км, тариф {country})",
        'calc_result_ltl': "📍 Маршрут: {origin} → {destination}\n📏 Расстояние: {distance:.0f} км\n📦 Вес: {weight:.0f} кг\n📦 Тип: LTL (догруз)\n💰 Ставка: {rate:.2f} USD ({price_per_kg_km:.4f} USD/кг·км × {weight:.0f} кг × {distance:.0f} км, минимум {min_charge:.0f} USD)",
        'calc_approx_note': "_(приблизительное расстояние по прямой — сервис маршрутизации недоступен)_",
        'rates_msg': "Получаю актуальные курсы...",
        'rates_error': "Не удалось получить курсы валют. Попробуйте позже.",
        'rates_choose_base': "Выберите базовую валюту:",
        'rates_table_title': "💱 Курсы валют — база {base} (по состоянию на {date})",
        'rates_trend_note': "_Тренд по сравнению с прошлой проверкой курсов. При первой проверке тренда ещё нет._",
        'rates_btn_convert': "🔄 Конвертировать сумму",
        'rates_btn_change_base': "🌍 Сменить базовую валюту",
        'convert_prompt': "Введите сумму и валюту (например, '100 EUR') для конвертации в {base}:",
        'convert_bad_format': "Не удалось распознать. Используйте формат '100 EUR'.",
        'convert_unknown_currency': "Неизвестная валюта. Поддерживаются: {currencies}",
        'convert_result': "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        'market_msg': (
            "📊 **Базовые ставки по странам Европы**\n\n"
            "Здесь указаны ориентировочные тарифы для расчета.\n"
            "• **FTL** (полная фура) — цена за 1 км пути.\n"
            "• **LTL** (догруз) — цена за 1 кг веса на 1 км пути.\n\n"
            "🇵🇱 **Польша:** FTL 1.30 USD/км | LTL 0.0020 USD/кг·км\n"
            "🇩🇪 **Германия:** FTL 1.70 USD/км | LTL 0.0028 USD/кг·км\n"
            "🇺🇦 **Украина:** FTL 1.00 USD/км | LTL 0.0018 USD/кг·км\n"
            "🇫🇷 **Франция:** FTL 1.80 USD/км | LTL 0.0030 USD/кг·км\n"
            "🇮🇹 **Италия:** FTL 1.75 USD/км | LTL 0.0027 USD/кг·км\n"
            "🇪🇸 **Испания:** FTL 1.60 USD/км | LTL 0.0025 USD/кг·км\n"
            "🇨🇿 **Чехия:** FTL 1.40 USD/км | LTL 0.0022 USD/кг·км\n\n"
            "_💡 Итоговая ставка при расчете маршрута может отличаться, так как бот автоматически применяет коэффициент стоимости топлива на сегодняшний день._"
        ),
        'help_msg': "❓ **Что я умею:**\n\n📍 **Расчет маршрута** — введи два города, вес груза и тип загрузки, чтобы узнать расстояние и ставку.\n💱 **Курсы валют** — выбери базовую валюту и смотри курсы с трендом и конвертером.\n📊 **Ставки рынка** — ориентировочные средние ставки.\n🌐 **Язык** — меняй язык в любой момент.\n\nПросто нажми кнопку ниже!",
    },
    'uk': {
        'start': "Привіт, {name}! 👋\n\nЯ твій Logistic Assistant. Моє завдання — допомагати тобі швидко та ефективно управляти логістикою.\n\n**Ось що я вмію:**\n📍 **Розрахунок маршруту:** Дізнатися відстань та прорахувати ставку на рейс.\n💱 **Курси валют:** Отримати актуальні курси обміну.\n📊 **Ставки ринку:** Подивитися поточні середні ставки (наприклад, за кг або км).\n\nОбери потрібну дію в меню нижче!",
        'btn_calc': "Розрахунок маршруту",
        'btn_rates': "Курси валют",
        'btn_market': "Ставки ринку",
        'btn_lang': "🌐 Мова",
        'btn_help': "❓ Допомога",
        'choose_lang': "Оберіть мову:",
        'lang_set': "Мову змінено на Українську!",
        'calc_msg': "Введіть маршрут у форматі 'Місто А - Місто Б' (наприклад, Краків - Берлін):",
        'calc_bad_format': "Не вдалося розпізнати маршрут. Використовуйте формат 'Місто А - Місто Б'.",
        'calc_not_found': "Не вдалося знайти одне з міст. Перевірте написання і спробуйте ще раз.",
        'calc_ask_weight': "📦 Enter the cargo weight in kg (e.g. 1200):",
        'calc_weight_bad_format': "Please enter a valid positive number, e.g. 1200",
        'calc_ask_type': "Is this a full truck load or partial?",
        'btn_ftl': "🚛 FTL (full truck)",
        'btn_ltl': "📦 LTL (partial load)",
        'calc_result_ftl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n🚛 Type: FTL\n💰 Rate: {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, {country} tariff)",
        'calc_result_ltl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n📦 Type: LTL\n💰 Rate: {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, min {min_charge:.0f} USD)",
        'calc_approx_note': "_(приблизна відстань по прямій — сервіс маршрутизації недоступний)_",
        'rates_msg': "Отримую актуальні курси...",
        'rates_error': "Не вдалося отримати курси валют. Спробуйте пізніше.",
        'rates_choose_base': "Оберіть базову валюту:",
        'rates_table_title': "💱 Курси валют — база {base} (станом на {date})",
        'rates_trend_note': "_Тренд порівняно з попередньою перевіркою курсів. При першій перевірці тренду ще немає._",
        'rates_btn_convert': "🔄 Конвертувати суму",
        'rates_btn_change_base': "🌍 Змінити базову валюту",
        'convert_prompt': "Введіть суму та валюту (наприклад, '100 EUR') для конвертації у {base}:",
        'convert_bad_format': "Не вдалося розпізнати. Використовуйте формат '100 EUR'.",
        'convert_unknown_currency': "Невідома валюта. Підтримуються: {currencies}",
        'convert_result': "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        'market_msg': (
            "📊 **Базові ставки по країнах Європи**\n\n"
            "Тут вказані орієнтовні тарифи для розрахунку.\n"
            "• **FTL** (повна фура) — ціна за 1 км шляху.\n"
            "• **LTL** (довантаження) — ціна за 1 кг ваги на 1 км шляху.\n\n"
            "🇵🇱 **Польща:** FTL 1.30 USD/км | LTL 0.0020 USD/кг·км\n"
            "🇩🇪 **Німеччина:** FTL 1.70 USD/км | LTL 0.0028 USD/кг·км\n"
            "🇺🇦 **Україна:** FTL 1.00 USD/км | LTL 0.0018 USD/кг·км\n"
            "🇫🇷 **Франція:** FTL 1.80 USD/км | LTL 0.0030 USD/кг·км\n"
            "🇮🇹 **Італія:** FTL 1.75 USD/км | LTL 0.0027 USD/кг·км\n"
            "🇪🇸 **Іспанія:** FTL 1.60 USD/км | LTL 0.0025 USD/кг·км\n"
            "🇨🇿 **Чехія:** FTL 1.40 USD/км | LTL 0.0022 USD/кг·км\n\n"
            "_💡 Підсумкова ставка при розрахунку маршруту може відрізнятися, оскільки бот автоматично застосовує коефіцієнт вартості пального на сьогоднішній день._"
        ),
        'help_msg': "❓ What I can do (this section is in English — translation coming soon).",
    },
    'pl': {
        'start': "Cześć, {name}! 👋\n\nJestem twoim Logistic Assistant. Moim celem jest pomoc w szybkim i efektywnym zarządzaniu logistyką.\n\n**Oto co potrafię:**\n📍 **Kalkulacja trasy:** Poznaj odległość i oblicz stawkę za fracht.\n💱 **Kursy walut:** Sprawdź aktualne kursy wymiany.\n📊 **Stawki rynkowe:** Zobacz aktualne średnie stawki (np. za kg lub km).\n\nWybierz opcję z menu poniżej!",
        'btn_calc': "Kalkulacja trasy",
        'btn_rates': "Kursy walut",
        'btn_market': "Stawki rynkowe",
        'btn_lang': "🌐 Język",
        'btn_help': "❓ Pomoc",
        'choose_lang': "Wybierz język:",
        'lang_set': "Język zmieniony na Polski!",
        'calc_msg': "Wprowadź trasę w formacie 'Miasto A - Miasto B' (np. Kraków - Berlin):",
        'calc_bad_format': "Nie udało się rozpoznać trasy. Użyj formatu 'Miasto A - Miasto B'.",
        'calc_not_found': "Nie udało się znaleźć jednego z miast. Sprawdź pisownię i spróbuj ponownie.",
        'calc_ask_weight': "📦 Enter the cargo weight in kg (e.g. 1200):",
        'calc_weight_bad_format': "Please enter a valid positive number, e.g. 1200",
        'calc_ask_type': "Is this a full truck load or partial?",
        'btn_ftl': "🚛 FTL (full truck)",
        'btn_ltl': "📦 LTL (partial load)",
        'calc_result_ftl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n🚛 Type: FTL\n💰 Rate: {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, {country} tariff)",
        'calc_result_ltl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n📦 Type: LTL\n💰 Rate: {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, min {min_charge:.0f} USD)",
        'calc_approx_note': "_(przybliżona odległość w linii prostej — usługa routingu niedostępna)_",
        'rates_msg': "Pobieranie aktualnych kursów walut...",
        'rates_error': "Nie udało się pobrać kursów walut. Spróbuj później.",
        'rates_choose_base': "Wybierz walutę bazową:",
        'rates_table_title': "💱 Kursy walut — waluta bazowa {base} (na dzień {date})",
        'rates_trend_note': "_Trend względem ostatniego sprawdzenia kursów. Przy pierwszym sprawdzeniu trend jeszcze niedostępny._",
        'rates_btn_convert': "🔄 Przelicz kwotę",
        'rates_btn_change_base': "🌍 Zmień walutę bazową",
        'convert_prompt': "Wpisz kwotę i walutę (np. '100 EUR'), aby przeliczyć na {base}:",
        'convert_bad_format': "Nie udało się rozpoznać. Użyj formatu '100 EUR'.",
        'convert_unknown_currency': "Nieznana waluta. Obsługiwane: {currencies}",
        'convert_result': "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        'market_msg': (
            "📊 **Bazowe stawki według krajów Europy**\n\n"
            "Poniżej znajdują się orientacyjne taryfy do obliczeń.\n"
            "• **FTL** (całe auto) — cena za 1 km trasy.\n"
            "• **LTL** (doładunek) — cena za 1 kg wagi na 1 km trasy.\n\n"
            "🇵🇱 **Polska:** FTL 1.30 USD/km | LTL 0.0020 USD/kg·km\n"
            "🇩🇪 **Niemcy:** FTL 1.70 USD/km | LTL 0.0028 USD/kg·km\n"
            "🇺🇦 **Ukraina:** FTL 1.00 USD/km | LTL 0.0018 USD/kg·km\n"
            "🇫🇷 **Francja:** FTL 1.80 USD/km | LTL 0.0030 USD/kg·km\n"
            "🇮🇹 **Włochy:** FTL 1.75 USD/km | LTL 0.0027 USD/kg·km\n"
            "🇪🇸 **Hiszpania:** FTL 1.60 USD/km | LTL 0.0025 USD/kg·km\n"
            "🇨🇿 **Czechy:** FTL 1.40 USD/km | LTL 0.0022 USD/kg·km\n\n"
            "_💡 Końcowa stawka przy obliczaniu trasy może się różnić, ponieważ bot automatycznie stosuje aktualny dodatek paliwowy (Fuel Surcharge)._"
        ),
        'help_msg': "❓ What I can do (this section is in English — translation coming soon).",
    },
    'de': {
        'start': "Hallo, {name}! 👋\n\nIch bin dein Logistic Assistant. Mein Ziel ist es, dir bei der schnellen und effizienten Verwaltung deiner Logistik zu helfen.\n\n**Das kann ich tun:**\n📍 **Routenberechnung:** Finde die Entfernung heraus und berechne die Frachtrate.\n💱 **Wechselkurse:** Hol dir die aktuellen Wechselkurse.\n📊 **Marktpreise:** Sieh dir die aktuellen Durchschnittspreise an.\n\nWähle unten eine Option, um zu beginnen!",
        'btn_calc': "Routenberechnung",
        'btn_rates': "Wechselkurse",
        'btn_market': "Marktpreise",
        'btn_lang': "🌐 Sprache",
        'btn_help': "❓ Hilfe",
        'choose_lang': "Wähle deine Sprache:",
        'lang_set': "Sprache auf Deutsch geändert!",
        'calc_msg': "Gib deine Route als 'Stadt A - Stadt B' ein (z.B. Krakau - Berlin):",
        'calc_bad_format': "Konnte das nicht erkennen. Bitte im Format 'Stadt A - Stadt B'.",
        'calc_not_found': "Eine der Städte wurde nicht gefunden. Bitte Schreibweise prüfen und erneut versuchen.",
        'calc_ask_weight': "📦 Enter the cargo weight in kg (e.g. 1200):",
        'calc_weight_bad_format': "Please enter a valid positive number, e.g. 1200",
        'calc_ask_type': "Is this a full truck load or partial?",
        'btn_ftl': "🚛 FTL (full truck)",
        'btn_ltl': "📦 LTL (partial load)",
        'calc_result_ftl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n🚛 Type: FTL\n💰 Rate: {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, {country} tariff)",
        'calc_result_ltl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n📦 Type: LTL\n💰 Rate: {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, min {min_charge:.0f} USD)",
        'calc_approx_note': "_(ungefähre Luftlinie — Routing-Dienst nicht verfügbar)_",
        'rates_msg': "Aktuelle Wechselkurse werden abgerufen...",
        'rates_error': "Wechselkurse konnten nicht abgerufen werden. Bitte später erneut versuchen.",
        'rates_choose_base': "Wähle die Basiswährung:",
        'rates_table_title': "💱 Wechselkurse — Basis {base} (Stand {date})",
        'rates_trend_note': "_Trend im Vergleich zur letzten Kursabfrage. Beim ersten Abruf gibt es noch keinen Trend._",
        'rates_btn_convert': "🔄 Betrag umrechnen",
        'rates_btn_change_base': "🌍 Basiswährung ändern",
        'convert_prompt': "Gib Betrag und Zielwährung ein (z.B. '100 EUR'), um in {base} umzurechnen:",
        'convert_bad_format': "Konnte das nicht erkennen. Bitte im Format '100 EUR'.",
        'convert_unknown_currency': "Unbekannte Währung. Unterstützt: {currencies}",
        'convert_result': "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        'market_msg': (
            "📊 **Basis-Frachtraten nach Ländern**\n\n"
            "Dies sind die Richt-Tarife für die Berechnungen.\n"
            "• **FTL** (Komplette Ladung) — Preis pro 1 km.\n"
            "• **LTL** (Teilladung) — Preis pro 1 kg pro 1 km.\n\n"
            "🇵🇱 **Polen:** FTL 1.30 USD/km | LTL 0.0020 USD/kg·km\n"
            "🇩🇪 **Deutschland:** FTL 1.70 USD/km | LTL 0.0028 USD/kg·km\n"
            "🇺🇦 **Ukraine:** FTL 1.00 USD/km | LTL 0.0018 USD/kg·km\n"
            "🇫🇷 **Frankreich:** FTL 1.80 USD/km | LTL 0.0030 USD/kg·km\n"
            "🇮🇹 **Italien:** FTL 1.75 USD/km | LTL 0.0027 USD/kg·km\n"
            "🇪🇸 **Spanien:** FTL 1.60 USD/km | LTL 0.0025 USD/kg·km\n"
            "🇨🇿 **Tschechien:** FTL 1.40 USD/km | LTL 0.0022 USD/kg·km\n\n"
            "_💡 Die endgültige Rate bei der Routenberechnung kann abweichen, da der Bot automatisch einen aktuellen Treibstoffzuschlag (Fuel Surcharge) anwendet._"
        ),
        'help_msg': "❓ What I can do (this section is in English — translation coming soon).",
    },
    'fr': {
        'start': "Bonjour, {name} ! 👋\n\nJe suis votre Logistic Assistant. Mon but est de vous aider à gérer votre logistique rapidement et efficacement.\n\n**Voici ce que je peux faire :**\n📍 **Calcul d'itinéraire :** Découvrez la distance et calculez le taux de fret.\n💱 **Taux de change :** Obtenez les taux de change actuels.\n📊 **Taux du marché :** Consultez les tarifs moyens actuels.\n\nChoisissez une option ci-dessous pour commencer !",
        'btn_calc': "Calcul d'itinéraire",
        'btn_rates': "Taux de change",
        'btn_market': "Taux du marché",
        'btn_lang': "🌐 Langue",
        'btn_help': "❓ Aide",
        'choose_lang': "Choisissez votre langue :",
        'lang_set': "Langue changée en Français !",
        'calc_msg': "Entrez l'itinéraire au format 'Ville A - Ville B' (ex. Cracovie - Berlin) :",
        'calc_bad_format': "Format non reconnu. Utilisez 'Ville A - Ville B'.",
        'calc_not_found': "Impossible de trouver l'une des villes. Vérifiez l'orthographe et réessayez.",
        'calc_ask_weight': "📦 Enter the cargo weight in kg (e.g. 1200):",
        'calc_weight_bad_format': "Please enter a valid positive number, e.g. 1200",
        'calc_ask_type': "Is this a full truck load or partial?",
        'btn_ftl': "🚛 FTL (full truck)",
        'btn_ltl': "📦 LTL (partial load)",
        'calc_result_ftl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n🚛 Type: FTL\n💰 Rate: {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, {country} tariff)",
        'calc_result_ltl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n📦 Type: LTL\n💰 Rate: {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, min {min_charge:.0f} USD)",
        'calc_approx_note': "_(distance approximative à vol d'oiseau — service d'itinéraire indisponible)_",
        'rates_msg': "Récupération des taux de change...",
        'rates_error': "Impossible de récupérer les taux de change. Réessayez plus tard.",
        'rates_choose_base': "Choisissez la devise de base :",
        'rates_table_title': "💱 Taux de change — base {base} (au {date})",
        'rates_trend_note': "_Tendance par rapport à la dernière vérification. Pas de tendance lors du premier contrôle._",
        'rates_btn_convert': "🔄 Convertir un montant",
        'rates_btn_change_base': "🌍 Changer de devise de base",
        'convert_prompt': "Entrez le montant et la devise cible (ex. '100 EUR') pour convertir en {base} :",
        'convert_bad_format': "Format non reconnu. Utilisez '100 EUR'.",
        'convert_unknown_currency': "Devise inconnue. Prises en charge : {currencies}",
        'convert_result': "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        'market_msg': (
            "📊 **Tarifs de fret de base par pays**\n\n"
            "Ce sont les tarifs de référence utilisés pour les calculs.\n"
            "• **FTL** (Camion complet) — prix pour 1 km.\n"
            "• **LTL** (Charge partielle) — prix pour 1 kg par 1 km.\n\n"
            "🇵🇱 **Pologne :** FTL 1.30 USD/km | LTL 0.0020 USD/kg·km\n"
            "🇩🇪 **Allemagne :** FTL 1.70 USD/km | LTL 0.0028 USD/kg·km\n"
            "🇺🇦 **Ukraine :** FTL 1.00 USD/km | LTL 0.0018 USD/kg·km\n"
            "🇫🇷 **France :** FTL 1.80 USD/km | LTL 0.0030 USD/kg·km\n"
            "🇮🇹 **Italie :** FTL 1.75 USD/km | LTL 0.0027 USD/kg·km\n"
            "🇪🇸 **Espagne :** FTL 1.60 USD/km | LTL 0.0025 USD/kg·km\n"
            "🇨🇿 **Tchéquie :** FTL 1.40 USD/km | LTL 0.0022 USD/kg·km\n\n"
            "_💡 Le tarif final calculé peut varier, car le bot applique automatiquement une surcharge carburant basée sur les prix actuels du diesel._"
        ),
        'help_msg': "❓ What I can do (this section is in English — translation coming soon).",
    },
    'it': {
        'start': "Ciao, {name}! 👋\n\nSono il tuo Logistic Assistant. Il mio obiettivo è aiutarti a gestire la logistica in modo rapido ed efficiente.\n\n**Ecco cosa posso fare:**\n📍 **Calcolo del percorso:** Scopri la distanza e calcola la tariffa di trasporto.\n💱 **Tassi di cambio:** Ottieni i tassi di cambio attuali.\n📊 **Tariffe di mercato:** Visualizza le tariffe medie attuali.\n\nScegli un'opzione qui sotto per iniziare!",
        'btn_calc': "Calcolo del percorso",
        'btn_rates': "Tassi di cambio",
        'btn_market': "Tariffe di mercato",
        'btn_lang': "🌐 Lingua",
        'btn_help': "❓ Aiuto",
        'choose_lang': "Scegli la tua lingua:",
        'lang_set': "Lingua impostata su Italiano!",
        'calc_msg': "Inserisci il percorso come 'Città A - Città B' (es. Cracovia - Berlino):",
        'calc_bad_format': "Formato non riconosciuto. Usa 'Città A - Città B'.",
        'calc_not_found': "Non è stato possibile trovare una delle città. Controlla l'ortografia e riprova.",
        'calc_ask_weight': "📦 Enter the cargo weight in kg (e.g. 1200):",
        'calc_weight_bad_format': "Please enter a valid positive number, e.g. 1200",
        'calc_ask_type': "Is this a full truck load or partial?",
        'btn_ftl': "🚛 FTL (full truck)",
        'btn_ltl': "📦 LTL (partial load)",
        'calc_result_ftl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n🚛 Type: FTL\n💰 Rate: {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, {country} tariff)",
        'calc_result_ltl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n📦 Type: LTL\n💰 Rate: {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, min {min_charge:.0f} USD)",
        'calc_approx_note': "_(distanza approssimativa in linea d'aria — servizio di routing non disponibile)_",
        'rates_msg': "Recupero dei tassi di cambio...",
        'rates_error': "Impossibile recuperare i tassi di cambio. Riprova più tardi.",
        'rates_choose_base': "Scegli la valuta di base:",
        'rates_table_title': "💱 Tassi di cambio — base {base} (al {date})",
        'rates_trend_note': "_Trend rispetto all'ultimo controllo. Al primo controllo non c'è ancora un trend._",
        'rates_btn_convert': "🔄 Converti importo",
        'rates_btn_change_base': "🌍 Cambia valuta di base",
        'convert_prompt': "Inserisci l'importo e la valuta (es. '100 EUR') per convertire in {base}:",
        'convert_bad_format': "Formato non riconosciuto. Usa '100 EUR'.",
        'convert_unknown_currency': "Valuta sconosciuta. Supportate: {currencies}",
        'convert_result': "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        'market_msg': (
            "📊 **Tariffe di base del trasporto merci per paese**\n\n"
            "Queste sono le tariffe di riferimento utilizzate per i calcoli.\n"
            "• **FTL** (Camion completo) — prezzo per 1 km.\n"
            "• **LTL** (Carico parziale) — prezzo per 1 kg per 1 km.\n\n"
            "🇵🇱 **Polonia:** FTL 1.30 USD/km | LTL 0.0020 USD/kg·km\n"
            "🇩🇪 **Germania:** FTL 1.70 USD/km | LTL 0.0028 USD/kg·km\n"
            "🇺🇦 **Ucraina:** FTL 1.00 USD/km | LTL 0.0018 USD/kg·km\n"
            "🇫🇷 **Francia:** FTL 1.80 USD/km | LTL 0.0030 USD/kg·km\n"
            "🇮🇹 **Italia:** FTL 1.75 USD/km | LTL 0.0027 USD/kg·km\n"
            "🇪🇸 **Spagna:** FTL 1.60 USD/km | LTL 0.0025 USD/kg·km\n"
            "🇨🇿 **Cechia:** FTL 1.40 USD/km | LTL 0.0022 USD/kg·km\n\n"
            "_💡 La tariffa finale calcolata può variare poiché il bot applica automaticamente un supplemento carburante in tempo reale basato sui prezzi odierni del diesel._"
        ),
        'help_msg': "❓ What I can do (this section is in English — translation coming soon).",
    },
    'es': {
        'start': "¡Hola, {name}! 👋\n\nSoy tu Logistic Assistant. Mi objetivo es ayudarte a gestionar tu logística de forma rápida y eficiente.\n\n**Esto es lo que puedo hacer:**\n📍 **Cálculo de ruta:** Descubre la distancia y calcula la tarifa de flete.\n💱 **Tipos de cambio:** Obtén los tipos de cambio actuales.\n📊 **Tarifas del mercado:** Ve las tarifas promedio actuales.\n\n¡Elige una opción abajo para empezar!",
        'btn_calc': "Cálculo de ruta",
        'btn_rates': "Tipos de cambio",
        'btn_market': "Tarifas del mercado",
        'btn_lang': "🌐 Idioma",
        'btn_help': "❓ Ayuda",
        'choose_lang': "Elige tu idioma:",
        'lang_set': "¡Idioma cambiado a Español!",
        'calc_msg': "Ingresa la ruta como 'Ciudad A - Ciudad B' (ej. Cracovia - Berlín):",
        'calc_bad_format': "No pude reconocer eso. Usa el formato 'Ciudad A - Ciudad B'.",
        'calc_not_found': "No pude encontrar una de las ciudades. Revisa la ortografía e intenta de nuevo.",
        'calc_ask_weight': "📦 Enter the cargo weight in kg (e.g. 1200):",
        'calc_weight_bad_format': "Please enter a valid positive number, e.g. 1200",
        'calc_ask_type': "Is this a full truck load or partial?",
        'btn_ftl': "🚛 FTL (full truck)",
        'btn_ltl': "📦 LTL (partial load)",
        'calc_result_ftl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n🚛 Type: FTL\n💰 Rate: {rate:.2f} USD ({price_per_km:.2f} USD/km × {distance:.0f} km, {country} tariff)",
        'calc_result_ltl': "📍 Route: {origin} → {destination}\n📏 Distance: {distance:.0f} km\n📦 Weight: {weight:.0f} kg\n📦 Type: LTL\n💰 Rate: {rate:.2f} USD ({price_per_kg_km:.4f} USD/kg·km × {weight:.0f} kg × {distance:.0f} km, min {min_charge:.0f} USD)",
        'calc_approx_note': "_(distancia aproximada en línea recta — servicio de rutas no disponible)_",
        'rates_msg': "Obteniendo los tipos de cambio actuales...",
        'rates_error': "No se pudieron obtener los tipos de cambio. Inténtalo más tarde.",
        'rates_choose_base': "Elige la moneda base:",
        'rates_table_title': "💱 Tipos de cambio — base {base} (al {date})",
        'rates_trend_note': "_Tendencia respecto a la última comprobación. En la primera comprobación aún no hay tendencia._",
        'rates_btn_convert': "🔄 Convertir importe",
        'rates_btn_change_base': "🌍 Cambiar moneda base",
        'convert_prompt': "Ingresa el importe y la moneda (ej. '100 EUR') para convertir a {base}:",
        'convert_bad_format': "No pude reconocer eso. Usa el formato '100 EUR'.",
        'convert_unknown_currency': "Moneda desconocida. Soportadas: {currencies}",
        'convert_result': "{amount:.2f} {from_cur} = {converted:.2f} {to_cur}",
        'market_msg': (
            "📊 **Tarifas base de flete por país**\n\n"
            "Estas son las tarifas de referencia utilizadas para los cálculos.\n"
            "• **FTL** (Camión completo) — precio por 1 km.\n"
            "• **LTL** (Carga parcial) — precio por 1 kg por 1 km.\n\n"
            "🇵🇱 **Polonia:** FTL 1.30 USD/km | LTL 0.0020 USD/kg·km\n"
            "🇩🇪 **Alemania:** FTL 1.70 USD/km | LTL 0.0028 USD/kg·km\n"
            "🇺🇦 **Ucrania:** FTL 1.00 USD/km | LTL 0.0018 USD/kg·km\n"
            "🇫🇷 **Francia:** FTL 1.80 USD/km | LTL 0.0030 USD/kg·km\n"
            "🇮🇹 **Italia:** FTL 1.75 USD/km | LTL 0.0027 USD/kg·km\n"
            "🇪🇸 **España:** FTL 1.60 USD/km | LTL 0.0025 USD/kg·km\n"
            "🇨🇿 **Chequia:** FTL 1.40 USD/km | LTL 0.0022 USD/kg·km\n\n"
            "_💡 La tarifa final calculada puede variar, ya que el bot aplica automáticamente un recargo por combustible basado en los precios actuales del diésel._"
        ),
        'help_msg': "❓ What I can do (this section is in English — translation coming soon).",
    },
}

# Every menu-button label across every language — used so FSM state handlers
# (waiting for a route, waiting for a conversion amount, etc.) know to let a
# button press fall through to its own handler instead of swallowing it as input.
ALL_MENU_BUTTON_TEXTS = {
    TEXTS[l][key] for l in TEXTS for key in ('btn_calc', 'btn_rates', 'btn_market', 'btn_lang', 'btn_help')
}


def tr(lang: str, key: str) -> str:
    """Look up a text key for lang, falling back to English if missing."""
    return TEXTS.get(lang, TEXTS['en']).get(key, TEXTS['en'][key])


def get_keyboard(lang: str) -> types.ReplyKeyboardMarkup:
    return types.ReplyKeyboardMarkup(
        keyboard=[
            [types.KeyboardButton(text=tr(lang, 'btn_calc')), types.KeyboardButton(text=tr(lang, 'btn_rates'))],
            [types.KeyboardButton(text=tr(lang, 'btn_market')), types.KeyboardButton(text=tr(lang, 'btn_lang'))],
            [types.KeyboardButton(text=tr(lang, 'btn_help'))],
        ],
        resize_keyboard=True
    )


def user_lang(user_id: int) -> str:
    return users_lang.get(user_id, 'en')


@dp.message(CommandStart())
async def start_cmd(message: types.Message, state: FSMContext):
    await state.clear()
    lang = user_lang(message.from_user.id)
    await message.answer(
        tr(lang, 'start').format(name=message.from_user.first_name),
        reply_markup=get_keyboard(lang)
    )


@dp.message(F.text.in_([tr(l, 'btn_help') for l in TEXTS]))
async def help_btn(message: types.Message, state: FSMContext):
    await state.clear()
    lang = user_lang(message.from_user.id)
    await message.answer(tr(lang, 'help_msg'), reply_markup=get_keyboard(lang))


@dp.message(F.text.in_([tr(l, 'btn_lang') for l in TEXTS]))
async def lang_btn(message: types.Message, state: FSMContext):
    await state.clear()
    ikb = types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text="\U0001F1EC\U0001F1E7 English", callback_data="lang_en"),
         types.InlineKeyboardButton(text="\U0001F1F7\U0001F1FA Русский", callback_data="lang_ru")],
        [types.InlineKeyboardButton(text="\U0001F1FA\U0001F1E6 Українська", callback_data="lang_uk"),
         types.InlineKeyboardButton(text="\U0001F1F5\U0001F1F1 Polski", callback_data="lang_pl")],
        [types.InlineKeyboardButton(text="\U0001F1E9\U0001F1EA Deutsch", callback_data="lang_de"),
         types.InlineKeyboardButton(text="\U0001F1EB\U0001F1F7 Français", callback_data="lang_fr")],
        [types.InlineKeyboardButton(text="\U0001F1EE\U0001F1F9 Italiano", callback_data="lang_it"),
         types.InlineKeyboardButton(text="\U0001F1EA\U0001F1F8 Español", callback_data="lang_es")]
    ])
    lang = user_lang(message.from_user.id)
    await message.answer(tr(lang, 'choose_lang'), reply_markup=ikb)


@dp.callback_query(F.data.startswith("lang_"))
async def set_lang(callback: types.CallbackQuery):
    selected_lang = callback.data.split("_", 1)[1]
    users_lang[callback.from_user.id] = selected_lang
    await callback.message.delete()
    await callback.message.answer(tr(selected_lang, 'lang_set'))
    await callback.message.answer(
        tr(selected_lang, 'start').format(name=callback.from_user.first_name),
        reply_markup=get_keyboard(selected_lang)
    )
    await callback.answer()


@dp.message(F.text.in_([tr(l, 'btn_calc') for l in TEXTS]))
async def calc_route_btn(message: types.Message, state: FSMContext):
    lang = user_lang(message.from_user.id)
    await state.set_state(RouteStates.waiting_for_route)
    await message.answer(tr(lang, 'calc_msg'))


async def geocode(session: aiohttp.ClientSession, city: str) -> tuple[float, float, str] | None:
    """Look up a city's coordinates + country via the free OpenStreetMap Nominatim API."""
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": city, "format": "json", "limit": 1, "addressdetails": 1}
    headers = {"User-Agent": "logistics-bot/1.0"}
    async with session.get(url, params=params, headers=headers, timeout=10) as resp:
        if resp.status != 200:
            return None
        data = await resp.json()
        if not data:
            return None
        item = data[0]
        country = item.get("address", {}).get("country", "default")
        return float(item["lat"]), float(item["lon"]), country


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Straight-line distance — used only as a fallback if road routing fails."""
    from math import radians, sin, cos, sqrt, atan2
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
    """
    Real driving distance/duration via the free public OSRM demo server.
    Note: this is a free demo instance — rate-limited, no uptime guarantee.
    For production traffic, self-host OSRM or use a paid provider instead.
    """
    lat1, lon1 = origin_coords
    lat2, lon2 = destination_coords
    url = f"https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}"
    params = {"overview": "false"}
    try:
        async with session.get(url, params=params, timeout=10) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            if data.get("code") != "Ok" or not data.get("routes"):
                return None
            route = data["routes"][0]
            return route["distance"] / 1000, route["duration"] / 60
    except Exception:
        logging.exception("OSRM routing request failed")
        return None


async def fetch_fuel_multiplier(session: aiohttp.ClientSession, country: str) -> tuple[float, float] | None:
    """
    Returns (multiplier, diesel_price_eur_per_l) for the given country, or None
    if the country isn't covered or the request fails. multiplier is how much
    to scale the baseline FTL rate to reflect today's real diesel price.
    """
    iso2 = COUNTRY_TO_ISO2.get(country)
    if not iso2:
        return None
    try:
        async with session.get(FUEL_PRICE_API_URL, params={"source": "logistics-bot"}, timeout=10) as resp:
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
            multiplier = diesel_price / REFERENCE_DIESEL_EUR_PER_L
            multiplier = max(FUEL_MULTIPLIER_MIN, min(FUEL_MULTIPLIER_MAX, multiplier))
            return multiplier, diesel_price
    except Exception:
        logging.exception("Failed to fetch live fuel prices")
        return None


@dp.message(RouteStates.waiting_for_route, ~F.text.in_(ALL_MENU_BUTTON_TEXTS))
async def process_route(message: types.Message, state: FSMContext):
    lang = user_lang(message.from_user.id)
    raw = message.text or ""
    separator = next((sep for sep in ["-", "\u2013", "\u2192", " to ", " до ", " - "] if sep in raw), None)

    if not separator:
        await message.answer(tr(lang, 'calc_bad_format'))
        return

    origin, destination = [part.strip() for part in raw.split(separator, 1)]
    if not origin or not destination:
        await message.answer(tr(lang, 'calc_bad_format'))
        return

    async with aiohttp.ClientSession() as session:
        origin_geo = await geocode(session, origin)
        destination_geo = await geocode(session, destination)

    if not origin_geo or not destination_geo:
        await message.answer(tr(lang, 'calc_not_found'))
        return

    origin_lat, origin_lon, origin_country = origin_geo
    dest_lat, dest_lon, _ = destination_geo

    async with aiohttp.ClientSession() as session:
        road_result = await get_road_route(session, (origin_lat, origin_lon), (dest_lat, dest_lon))

    if road_result:
        distance, duration_min = road_result
        approx = False
    else:
        distance = haversine_km(origin_lat, origin_lon, dest_lat, dest_lon)
        duration_min = None
        approx = True

    # Stash everything we need for the next two steps (weight, then FTL/LTL)
    await state.update_data(
        origin=origin, destination=destination, distance=distance,
        duration_min=duration_min, approx=approx, origin_country=origin_country,
    )
    await state.set_state(RouteStates.waiting_for_weight)
    await message.answer(tr(lang, 'calc_ask_weight'))


@dp.message(RouteStates.waiting_for_weight, ~F.text.in_(ALL_MENU_BUTTON_TEXTS))
async def process_weight(message: types.Message, state: FSMContext):
    lang = user_lang(message.from_user.id)
    try:
        weight = float((message.text or "").strip().replace(",", "."))
        if weight <= 0:
            raise ValueError
    except ValueError:
        await message.answer(tr(lang, 'calc_weight_bad_format'))
        return

    await state.update_data(weight=weight)

    ikb = types.InlineKeyboardMarkup(inline_keyboard=[[
        types.InlineKeyboardButton(text=tr(lang, 'btn_ftl'), callback_data="loadtype_ftl"),
        types.InlineKeyboardButton(text=tr(lang, 'btn_ltl'), callback_data="loadtype_ltl"),
    ]])
    await message.answer(tr(lang, 'calc_ask_type'), reply_markup=ikb)


@dp.callback_query(F.data.startswith("loadtype_"))
async def process_load_type(callback: types.CallbackQuery, state: FSMContext):
    lang = user_lang(callback.from_user.id)
    load_type = callback.data.split("_", 1)[1]  # "ftl" or "ltl"
    data = await state.get_data()

    # --- ПРЕДОХРАНИТЕЛЬ ---
    if not data or "origin" not in data:
        await callback.answer("⏳ Session expired or bot restarted. Please start a new route calculation from the menu.", show_alert=True)
        return
    # -------------------------------------

    origin = data["origin"]
    destination = data["destination"]
    distance = data["distance"]
    weight = data["weight"]
    origin_country = data.get("origin_country", "default")
    approx = data.get("approx", False)
    duration_min = data.get("duration_min")

    if load_type == "ftl":
        base_price_per_km = FTL_RATE_PER_KM_BY_COUNTRY.get(origin_country, FTL_RATE_PER_KM_BY_COUNTRY["default"])

        async with aiohttp.ClientSession() as session:
            fuel_result = await fetch_fuel_multiplier(session, origin_country)

        if fuel_result:
            multiplier, diesel_price = fuel_result
            price_per_km = base_price_per_km * multiplier
            fuel_note = f"\n\u26FD Diesel: {diesel_price:.3f} EUR/L (rate \u00d7{multiplier:.2f} vs baseline)"
        else:
            price_per_km = base_price_per_km
            fuel_note = ""

        rate = distance * price_per_km
        text = tr(lang, 'calc_result_ftl').format(
            origin=origin, destination=destination, distance=distance,
            weight=weight, rate=rate, price_per_km=price_per_km, country=origin_country,
        ) + fuel_note
    else:
        # Получаем ставку LTL для страны старта (или default, если страны нет в списке)
        base_ltl_rate = LTL_RATE_PER_KG_KM_BY_COUNTRY.get(origin_country, LTL_RATE_PER_KG_KM_BY_COUNTRY["default"])
        
        # Считаем итоговую цену, но не меньше LTL_MIN_CHARGE_USD
        rate = max(distance * weight * base_ltl_rate, LTL_MIN_CHARGE_USD)
        
        # Формируем текст ответа
        text = tr(lang, 'calc_result_ltl').format(
            origin=origin, destination=destination, distance=distance,
            weight=weight, rate=rate, price_per_kg_km=base_ltl_rate, min_charge=LTL_MIN_CHARGE_USD,
        )

    if duration_min is not None:
        hours, minutes = divmod(int(duration_min), 60)
        text += f"\n\u23F1 {hours}h {minutes}m" if hours else f"\n\u23F1 {minutes}m"
    if approx:
        text += "\n" + tr(lang, 'calc_approx_note')

    await state.clear()
    await callback.answer()
    await callback.message.edit_text(text)
    await callback.message.answer(tr(lang, 'calc_msg') if False else "\u2705", reply_markup=get_keyboard(lang))


def _load_rate_history() -> dict:
    if not os.path.exists(RATE_HISTORY_FILE):
        return {}
    try:
        with open(RATE_HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        logging.exception("Failed to read rate history file")
        return {}


def _save_rate_history(data: dict) -> None:
    try:
        with open(RATE_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        logging.exception("Failed to write rate history file")


async def fetch_live_rates(session: aiohttp.ClientSession, base: str) -> dict | None:
    try:
        async with session.get(f"https://open.er-api.com/v6/latest/{base}", timeout=10) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            if data.get("result") != "success":
                return None
            return data["rates"]
    except Exception:
        logging.exception("Failed to fetch live exchange rates")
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
    buttons = [types.InlineKeyboardButton(text=cur, callback_data=f"{callback_prefix}_{cur}") for cur in SUPPORTED_CURRENCIES]
    rows = [buttons[i:i + 4] for i in range(0, len(buttons), 4)]
    return types.InlineKeyboardMarkup(inline_keyboard=rows)


def rates_action_keyboard(lang: str, base: str) -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text=tr(lang, 'rates_btn_convert'), callback_data=f"rconvert_{base}")],
        [types.InlineKeyboardButton(text=tr(lang, 'rates_btn_change_base'), callback_data="rchangebase")]
    ])


@dp.message(F.text.in_([tr(l, 'btn_rates') for l in TEXTS]))
async def rates_btn(message: types.Message, state: FSMContext):
    await state.clear()
    lang = user_lang(message.from_user.id)
    await message.answer(tr(lang, 'rates_choose_base'), reply_markup=base_currency_keyboard("rbase"))


@dp.callback_query(F.data.startswith("rbase_"))
async def rates_base_selected(callback: types.CallbackQuery, state: FSMContext):
    base = callback.data.split("_", 1)[1]
    lang = user_lang(callback.from_user.id)
    await callback.answer()
    await callback.message.edit_text(tr(lang, 'rates_msg'))

    result = await get_rates_with_trend(base)
    if not result:
        await callback.message.edit_text(tr(lang, 'rates_error'))
        return

    current, trend, date_str = result
    table = format_rates_table(current, trend)
    title = tr(lang, 'rates_table_title').format(base=base, date=date_str)
    text = f"{title}\n\n```\n{table}\n```\n\n{tr(lang, 'rates_trend_note')}"

    await state.update_data(base=base, rates=current)
    await callback.message.edit_text(text, reply_markup=rates_action_keyboard(lang, base))


@dp.callback_query(F.data == "rchangebase")
async def rates_change_base(callback: types.CallbackQuery, state: FSMContext):
    lang = user_lang(callback.from_user.id)
    await callback.answer()
    await callback.message.edit_text(tr(lang, 'rates_choose_base'), reply_markup=base_currency_keyboard("rbase"))


@dp.callback_query(F.data.startswith("rconvert_"))
async def rates_convert_start(callback: types.CallbackQuery, state: FSMContext):
    base = callback.data.split("_", 1)[1]
    lang = user_lang(callback.from_user.id)
    data = await state.get_data()
    await state.set_data({**data, "base": base})
    await state.set_state(RatesStates.waiting_for_amount)
    await callback.answer()
    await callback.message.answer(tr(lang, 'convert_prompt').format(base=base))


@dp.message(RatesStates.waiting_for_amount, ~F.text.in_(ALL_MENU_BUTTON_TEXTS))
async def rates_convert_process(message: types.Message, state: FSMContext):
    lang = user_lang(message.from_user.id)
    data = await state.get_data()
    base = data.get("base", "USD")
    rates = data.get("rates") or {}

    parts = (message.text or "").strip().split()
    if len(parts) != 2:
        await message.answer(tr(lang, 'convert_bad_format'))
        return

    amount_str, target = parts
    target = target.upper()
    try:
        amount = float(amount_str.replace(",", "."))
    except ValueError:
        await message.answer(tr(lang, 'convert_bad_format'))
        return

    if target == base:
        converted = amount
        from_cur = base
        to_cur = target
    elif target in rates:
        # ПЕРЕВОДИМ ИЗ ВВЕДЕННОЙ ВАЛЮТЫ В БАЗОВУЮ
        # rates[target] — это сколько 'target' содержится в 1 'base'
        converted = amount / rates[target]
        from_cur = target
        to_cur = base
    else:
        await message.answer(tr(lang, 'convert_unknown_currency').format(currencies=", ".join(SUPPORTED_CURRENCIES)))
        return

    await state.set_state(None)
    await message.answer(
        tr(lang, 'convert_result').format(amount=amount, from_cur=from_cur, converted=converted, to_cur=to_cur),
        reply_markup=rates_action_keyboard(lang, base)
    )


@dp.message(F.text.in_([tr(l, 'btn_market') for l in TEXTS]))
async def market_btn(message: types.Message, state: FSMContext):
    await state.clear()
    lang = user_lang(message.from_user.id)
    await message.answer(tr(lang, 'market_msg'))


async def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not set. Add it to your .env file: BOT_TOKEN=123456:ABC-DEF...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())