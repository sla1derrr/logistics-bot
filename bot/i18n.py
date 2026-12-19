"""8-language localization dictionary and formatting helpers for Logistic Assistant."""

from bot.config import SUPPORTED_LANGUAGES

TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "start": (
            "Hello, <b>{name}</b>! 👋\n\n"
            "Welcome to <b>Logistic Assistant</b> — an engineering toolkit for European road freight, "
            "cargo planning, and dispatch operations.\n\n"
            "📍 <b>Route &amp; Freight Quote</b> — OSRM routing, FTL/LTL/Reefer/ADR/Express pricing, "
            "live diesel BAF, EC 561/2006 transit time &amp; CO₂ footprint.\n"
            "📦 <b>Cargo &amp; LDM</b> — CBM, Loading Meters (LDM), trailer fill %, Road &amp; Air chargeable weight.\n"
            "💱 <b>Exchange Rates</b> — live FX table with daily trends &amp; quick converter.\n"
            "📊 <b>Market &amp; Fuel</b> — 18 European country tariffs + live diesel prices.\n"
            "📘 <b>Incoterms® 2020</b> — interactive reference for all 11 ICC rules.\n"
            "📜 <b>My Quotes</b> — saved lanes &amp; 1-tap re-quoting.\n\n"
            "Choose a tool below to get started:"
        ),
        "btn_calc": "📍 Route & Freight",
        "btn_cargo": "📦 Cargo & LDM",
        "btn_rates": "💱 Exchange Rates",
        "btn_market": "📊 Market & Fuel",
        "btn_incoterms": "📘 Incoterms 2020",
        "btn_history": "📜 My Quotes",
        "btn_settings": "⚙️ Language & Currency",
        "btn_help": "❓ Help",
        "btn_main_menu": "🏠 Main Menu",
        "btn_cancel": "❌ Cancel",
        "cancelled": "Action cancelled. Choose an option from the menu.",
        "session_expired": "⏳ Session expired. Please start a new calculation from the menu.",

        # Settings & Language
        "settings_title": (
            "⚙️ <b>Preferences</b>\n\n"
            "🌐 Language: <b>{lang_name}</b>\n"
            "💱 Display quote currency: <b>{currency}</b>\n\n"
            "Select a language or preferred quote currency below:"
        ),
        "lang_set": "✅ Language updated to English.",
        "currency_set": "✅ Default quote currency set to {currency}.",
        "currency_section": "💱 Preferred Quote Currency",

        # Route & Freight
        "calc_msg": (
            "📍 <b>Route &amp; Freight Calculator</b>\n\n"
            "Enter the lane as <code>City A - City B</code>\n"
            "<i>Examples: Krakow - Berlin · Warsaw - Milan · Kyiv - Rotterdam</i>"
        ),
        "calc_msg_with_weight": (
            "📍 <b>Route Calculator</b> (cargo chargeable weight: <b>{weight:.0f} kg</b>)\n\n"
            "Enter the lane as <code>City A - City B</code>:"
        ),
        "calc_working": "⏳ Calculating road route, live fuel surcharge &amp; transit schedule...",
        "calc_bad_format": "Could not parse the route. Use format <code>City A - City B</code> (e.g. <code>Krakow - Berlin</code>).",
        "calc_not_found": "Could not locate one of those cities. Check spelling or add country (e.g. <code>Krakow, Poland - Berlin</code>).",
        "calc_ask_weight": (
            "🛣 Route found: <b>{origin} → {destination}</b> (<b>{distance:.0f} km</b>)\n\n"
            "📦 Enter cargo gross/chargeable weight in <b>kg</b> (e.g. <code>1200</code> or <code>18000</code>):"
        ),
        "calc_weight_bad_format": "Enter a valid positive weight in kg (1 to 100,000), e.g. <code>1200</code>.",
        "calc_ask_type": (
            "🚚 Select transport mode &amp; equipment for <b>{origin} → {destination}</b> ({weight:.0f} kg):"
        ),
        "eq_ftl": "🚛 FTL (Curtainsider 24t)",
        "eq_ltl": "📦 LTL (Partial / Groupage)",
        "eq_reefer": "❄️ Reefer (-20..+15°C)",
        "eq_adr": "☣️ ADR (Hazardous)",
        "eq_express": "⚡ Express Van (3.5t)",
        "eq_short_ftl": "FTL Curtainsider",
        "eq_short_ltl": "LTL Groupage",
        "eq_short_reefer": "FTL Reefer",
        "eq_short_adr": "FTL ADR",
        "eq_short_express": "Express Van 3.5t",
        "quote_header": "📄 <b>Freight Quote</b> <code>#{ref}</code>",
        "quote_lane": "📍 <b>Lane:</b> {origin} ({o_cc}) → {destination} ({d_cc})",
        "quote_dist": "📏 <b>Distance:</b> {distance:.0f} km {approx}",
        "quote_cargo": "📦 <b>Weight:</b> {weight:,.0f} kg · <b>Service:</b> {eq_label}",
        "quote_transit_ec": "⏱ <b>Est. Transit (EC 561/2006):</b> ~{total_h:.1f} h ({days} d · {drive_h:.1f} h driving, {rests} daily rest)",
        "quote_transit_van": "⏱ <b>Est. Transit (Express 3.5t):</b> ~{total_h:.1f} h ({days} d · {drive_h:.1f} h driving)",
        "quote_breakdown": "💶 <b>Cost Breakdown</b>",
        "quote_base": "   • Base freight: <b>€{base:,.2f}</b>",
        "quote_eq_sur": "   • Equipment / ADR surcharge: <b>+€{sur:,.2f}</b>",
        "quote_baf": "   • Live Diesel BAF ({diesel:.2f} €/L): <b>{baf_sign}€{baf_abs:,.2f}</b>",
        "quote_total": "💰 <b>Estimated Total:</b> <b>€{eur:,.2f}</b> (€{per_km:.2f}/km)",
        "quote_fx_line": "   ≈ <b>${usd:,.2f} USD</b>{extra_cur}",
        "quote_co2": "🌱 <b>Est. Emissions (GLEC):</b> ~{co2:,.1f} kg CO₂e",
        "quote_weight_warn": "⚠️ <i>Note: {weight:,.0f} kg exceeds standard payload for this vehicle ({max_kg:,} kg). Consider switching to FTL or splitting loads.</i>",
        "quote_approx_tag": "(est. road distance)",
        "btn_switch_eq": "🔄 Change Mode",
        "btn_client_quote": "📋 Client Offer",
        "btn_save_quote": "⭐ Save Lane",
        "btn_saved_quote": "★ Saved",
        "btn_new_route": "📍 New Route",
        "quote_saved_toast": "⭐ Saved to My Quotes",
        "quote_unsaved_toast": "Removed from saved lanes",
        "client_offer_title": "📋 <b>COMMERCIAL FREIGHT QUOTE</b>",
        "client_offer_footer": "<i>Indicative quote valid 48h · Subject to capacity &amp; customs clearance. Generated by Logistic Assistant.</i>",

        # Cargo & LDM Calculator
        "cargo_menu": (
            "📦 <b>Cargo, LDM &amp; Chargeable Weight Calculator</b>\n\n"
            "Calculate volume (CBM), European Loading Meters (LDM), 13.6m trailer utilization, "
            "and Road/Air chargeable weight.\n\n"
            "Choose input mode:"
        ),
        "btn_cargo_eur": "🧱 EUR-Pallets (120×80 cm)",
        "btn_cargo_custom": "📐 Custom Dimensions",
        "cargo_ask_pallets": (
            "🧱 <b>EUR-Pallet Preset (120 × 80 cm)</b>\n\n"
            "Enter <code>pallet_count total_weight_kg</code> (optional: <code>height_cm</code>)\n"
            "<i>Examples: <code>10 4500</code> or <code>12 6000 180</code></i>"
        ),
        "cargo_ask_custom": (
            "📐 <b>Custom Cargo Dimensions</b>\n\n"
            "Enter <code>L W H qty unit_weight_kg</code> (dimensions in cm)\n"
            "<i>Example: <code>120x80x140 6 350</code> (6 units, 120×80×140 cm, 350 kg each)</i>"
        ),
        "cargo_bad_input": "Could not parse cargo parameters. Follow the example above (positive numbers only).",
        "cargo_result": (
            "📦 <b>Cargo &amp; Space Analysis</b>\n\n"
            "📐 <b>Units:</b> {qty} × ({l:.0f}×{w:.0f}×{h:.0f} cm) · {stack_label}\n"
            "⚖️ <b>Gross Weight:</b> {gross:,.0f} kg\n"
            "🧊 <b>Volume:</b> {cbm:.2f} m³ (CBM)\n"
            "📏 <b>Loading Meters:</b> <b>{ldm:.2f} LDM</b> (~{eur_eq:.1f} EUR-pallets)\n"
            "🚛 <b>13.6m Trailer Fill:</b> <b>{fill:.1f}%</b> {trailers_note}\n\n"
            "🧮 <b>Chargeable Weight</b>\n"
            "   • Road EU (1 LDM = 1,750 kg / 1 m³ = 333 kg): <b>{road_kg:,.0f} kg</b> ({billed_note})\n"
            "   • Air IATA (1 m³ = 167 kg): <b>{air_kg:,.0f} kg</b>\n\n"
            "💡 <b>Recommended service:</b> <b>{rec_eq}</b>"
        ),
        "cargo_stack_yes": "Stackable",
        "cargo_stack_no": "Non-stackable",
        "cargo_billed_actual": "billed by actual weight",
        "cargo_billed_ldm": "billed by LDM floor space",
        "cargo_billed_volume": "billed by CBM volume",
        "cargo_trailers_multi": "({n} trailers required)",
        "btn_toggle_stack": "📚 Toggle Stackable",
        "btn_route_from_cargo": "📍 Quote Route with this Cargo",

        # Exchange Rates
        "rates_msg": "⏳ Fetching live exchange rates...",
        "rates_error": "Could not fetch exchange rates right now. Please try again shortly.",
        "rates_choose_base": "💱 Choose base currency:",
        "rates_table_title": "💱 <b>Exchange Rates — Base {base}</b> ({date})",
        "rates_trend_note": "<i>Trend vs previous stored trading day.</i>",
        "rates_btn_convert": "🔄 Convert Amount",
        "rates_btn_change_base": "🌍 Change Base",
        "convert_prompt": "Enter amount and currency (e.g. <code>1500 EUR</code> or <code>4500 PLN</code>) to convert to <b>{base}</b>:",
        "convert_bad_format": "Use format <code>1500 EUR</code> (amount + 3-letter currency code).",
        "convert_unknown_currency": "Unknown currency. Supported: {currencies}",
        "convert_result": "💱 <b>{amount:,.2f} {from_cur}</b> = <b>{converted:,.2f} {to_cur}</b>",

        # Market & Fuel
        "market_header": (
            "📊 <b>European Road Freight Tariffs &amp; Live Diesel</b>\n\n"
            "<i>Base EUR tariffs (blended 65% origin / 35% destination on cross-border lanes). "
            "Fuel BAF baseline: €1.60/L.</i>\n"
        ),
        "market_footer": (
            "\n<b>Equipment multipliers:</b>\n"
            "• 🚛 FTL Curtainsider: ×1.00 (up to 24t)\n"
            "• ❄️ Reefer (-20..+15°C): ×1.24\n"
            "• ☣️ ADR Hazardous: ×1.28\n"
            "• ⚡ Express Van 3.5t: ×0.68 (up to 1.2t)\n"
            "• 📦 LTL Groupage: min €55 + live BAF"
        ),

        # Incoterms 2020
        "incoterms_title": (
            "📘 <b>Incoterms® 2020 Reference</b>\n\n"
            "Tap any of the 11 official ICC rules to inspect risk transfer, freight payer, "
            "customs duties, and Seller vs. Buyer responsibility split:"
        ),
        "inco_mode_any": "Any transport mode (Road, Rail, Air, Multimodal)",
        "inco_mode_sea": "Sea &amp; Inland Waterway only",
        "inco_seller": "Seller",
        "inco_buyer": "Buyer",
        "inco_required": "Required",
        "inco_optional": "Optional",
        "inco_card": (
            "📘 <b>{code} — {name}</b> (Incoterms® 2020)\n"
            "<i>{mode_text}</i>\n\n"
            "<b>Responsibility split:</b>\n"
            "{bar}\n"
            "🟩 {seller_lbl} ({seller_pct}%) · 🟦 {buyer_lbl} ({buyer_pct}%)\n\n"
            "⚡ <b>Risk transfers:</b> {risk}\n"
            "🚚 <b>Main freight paid by:</b> {freight_payer}\n"
            "🛃 <b>Export customs:</b> {export_c} · <b>Import customs:</b> {import_c}\n"
            "🛡 <b>Mandatory cargo insurance:</b> {insurance}\n\n"
            "💡 {summary}"
        ),
        "btn_inco_back": "◀️ All Incoterms",

        # History / Saved Quotes
        "history_title": "📜 <b>My Quotes &amp; Saved Lanes</b>\n\nTap any quote to re-calculate with fresh live fuel &amp; FX rates:",
        "history_empty": (
            "📜 <b>No quotes yet</b>\n\n"
            "Calculate your first route via <b>📍 Route &amp; Freight</b> — recent quotes and starred lanes will appear here."
        ),
        "btn_requote": "🔄 Re-quote Live",
        "btn_delete_quote": "🗑 Delete",
        "quote_deleted": "Quote removed.",

        # Help
        "help_msg": (
            "❓ <b>Logistic Assistant — Quick Guide</b>\n\n"
            "• /route — Calculate freight quote (FTL, LTL, Reefer, ADR, Express Van) with EC 561/2006 transit &amp; CO₂\n"
            "• /cargo — Calculate CBM, LDM, EUR-pallets, trailer fill % &amp; chargeable weight\n"
            "• /rates — Live FX exchange rates with daily trend &amp; converter\n"
            "• /market — 18 European freight corridors + live diesel prices\n"
            "• /incoterms — Interactive Incoterms® 2020 guide (11 rules)\n"
            "• /history — Saved lanes &amp; recent quotes\n"
            "• /settings — Change language (8 languages) &amp; quote currency\n\n"
            "<i>Tip: Use the inline buttons under any quote to switch equipment or export a ready-to-send client offer.</i>"
        ),
    },

    "ru": {
        "start": (
            "Привет, <b>{name}</b>! 👋\n\n"
            "Добро пожаловать в <b>Logistic Assistant</b> — профессиональный инструмент для расчёта "
            "европейских грузоперевозок, планирования загрузки и работы логиста.\n\n"
            "📍 <b>Маршрут и ставка</b> — OSRM-маршрут, FTL/LTL/Реф/ADR/Экспресс-бус, живой дизель BAF, "
            "время доставки по нормам ЕС 561/2006 и выбросы CO₂.\n"
            "📦 <b>Груз и LDM</b> — объём (CBM), погрузочные метры (LDM), % заполнения фуры и оплачиваемый вес.\n"
            "💱 <b>Курсы валют</b> — живые курсы с дневным трендом и быстрым конвертером.\n"
            "📊 <b>Рынок и дизель</b> — базовые тарифы по 18 странам Европы + живые цены на топливо.\n"
            "📘 <b>Incoterms® 2020</b> — интерактивный справочник по всем 11 правилам.\n"
            "📜 <b>Мои расчёты</b> — сохранённые направления и пересчёт в 1 клик.\n\n"
            "Выберите нужный инструмент в меню ниже:"
        ),
        "btn_calc": "📍 Маршрут и ставка",
        "btn_cargo": "📦 Груз и LDM",
        "btn_rates": "💱 Курсы валют",
        "btn_market": "📊 Рынок и дизель",
        "btn_incoterms": "📘 Incoterms 2020",
        "btn_history": "📜 Мои расчёты",
        "btn_settings": "⚙️ Язык и валюта",
        "btn_help": "❓ Помощь",
        "btn_main_menu": "🏠 Главное меню",
        "btn_cancel": "❌ Отмена",
        "cancelled": "Действие отменено. Выберите раздел в меню.",
        "session_expired": "⏳ Сессия устарела. Начните новый расчёт из меню.",

        "settings_title": (
            "⚙️ <b>Настройки</b>\n\n"
            "🌐 Язык интерфейса: <b>{lang_name}</b>\n"
            "💱 Валюта расчётов: <b>{currency}</b>\n\n"
            "Выберите язык или предпочитаемую валюту ниже:"
        ),
        "lang_set": "✅ Язык изменён на Русский.",
        "currency_set": "✅ Валюта расчётов изменена на {currency}.",
        "currency_section": "💱 Валюта расчёта ставок",

        "calc_msg": (
            "📍 <b>Калькулятор маршрута и фрахта</b>\n\n"
            "Введите маршрут в формате <code>Город А - Город Б</code>\n"
            "<i>Примеры: Краков - Берлин · Варшава - Милан · Киев - Роттердам</i>"
        ),
        "calc_msg_with_weight": (
            "📍 <b>Расчёт маршрута</b> (оплачиваемый вес груза: <b>{weight:.0f} кг</b>)\n\n"
            "Введите маршрут в формате <code>Город А - Город Б</code>:"
        ),
        "calc_working": "⏳ Строю автомаршрут, подгружаю дизель и график по нормам ЕС...",
        "calc_bad_format": "Не удалось распознать маршрут. Используйте формат <code>Город А - Город Б</code>.",
        "calc_not_found": "Не удалось найти один из городов. Проверьте написание или укажите страну.",
        "calc_ask_weight": (
            "🛣 Маршрут найден: <b>{origin} → {destination}</b> (<b>{distance:.0f} км</b>)\n\n"
            "📦 Введите вес груза в <b>кг</b> (например, <code>1200</code> или <code>18000</code>):"
        ),
        "calc_weight_bad_format": "Введите корректный положительный вес в кг (от 1 до 100 000), например <code>1200</code>.",
        "calc_ask_type": (
            "🚚 Выберите тип перевозки и транспорта для <b>{origin} → {destination}</b> ({weight:.0f} кг):"
        ),
        "eq_ftl": "🚛 FTL (Тент 24т)",
        "eq_ltl": "📦 LTL (Сборный / догруз)",
        "eq_reefer": "❄️ Рефрижератор (-20..+15°C)",
        "eq_adr": "☣️ ADR (Опасный груз)",
        "eq_express": "⚡ Экспресс-бус (3.5т)",
        "eq_short_ftl": "FTL Тент",
        "eq_short_ltl": "LTL Догруз",
        "eq_short_reefer": "FTL Рефрижератор",
        "eq_short_adr": "FTL ADR",
        "eq_short_express": "Экспресс-бус 3.5т",
        "quote_header": "📄 <b>Расчёт ставки</b> <code>#{ref}</code>",
        "quote_lane": "📍 <b>Маршрут:</b> {origin} ({o_cc}) → {destination} ({d_cc})",
        "quote_dist": "📏 <b>Расстояние:</b> {distance:.0f} км {approx}",
        "quote_cargo": "📦 <b>Вес:</b> {weight:,.0f} кг · <b>Тип:</b> {eq_label}",
        "quote_transit_ec": "⏱ <b>Срок доставки (ЕС 561/2006):</b> ~{total_h:.1f} ч ({days} дн. · {drive_h:.1f} ч езды, {rests} отст.)",
        "quote_transit_van": "⏱ <b>Срок доставки (Экспресс 3.5т):</b> ~{total_h:.1f} ч ({days} дн. · {drive_h:.1f} ч езды)",
        "quote_breakdown": "💶 <b>Структура стоимости</b>",
        "quote_base": "   • Базовый фрахт: <b>€{base:,.2f}</b>",
        "quote_eq_sur": "   • Надбавка за транспорт / ADR: <b>+€{sur:,.2f}</b>",
        "quote_baf": "   • Топливный BAF ({diesel:.2f} €/л): <b>{baf_sign}€{baf_abs:,.2f}</b>",
        "quote_total": "💰 <b>Итоговая ставка:</b> <b>€{eur:,.2f}</b> (€{per_km:.2f}/км)",
        "quote_fx_line": "   ≈ <b>${usd:,.2f} USD</b>{extra_cur}",
        "quote_co2": "🌱 <b>Выбросы CO₂ (GLEC):</b> ~{co2:,.1f} кг CO₂e",
        "quote_weight_warn": "⚠️ <i>Внимание: {weight:,.0f} кг превышает лимит для этого транспорта ({max_kg:,} кг). Выберите FTL или разбейте партию.</i>",
        "quote_approx_tag": "(оценочный путь)",
        "btn_switch_eq": "🔄 Сменить транспорт",
        "btn_client_quote": "📋 Оферта клиенту",
        "btn_save_quote": "⭐ Сохранить",
        "btn_saved_quote": "★ Сохранено",
        "btn_new_route": "📍 Новый маршрут",
        "quote_saved_toast": "⭐ Сохранено в «Мои расчёты»",
        "quote_unsaved_toast": "Убрано из избранного",
        "client_offer_title": "📋 <b>КОММЕРЧЕСКОЕ ПРЕДЛОЖЕНИЕ НА ПЕРЕВОЗКУ</b>",
        "client_offer_footer": "<i>Ориентировочная ставка, действует 48 ч · Без учёта таможенного оформления. Сформировано в Logistic Assistant.</i>",

        "cargo_menu": (
            "📦 <b>Калькулятор груза, LDM и оплачиваемого веса</b>\n\n"
            "Считает объём (CBM), погрузочные метры (LDM), процент загрузки стандартной фуры 13.6м "
            "и оплачиваемый вес (авто и авиа).\n\n"
            "Выберите способ ввода:"
        ),
        "btn_cargo_eur": "🧱 Европаллеты (120×80 см)",
        "btn_cargo_custom": "📐 Свои габариты",
        "cargo_ask_pallets": (
            "🧱 <b>Европаллеты (120 × 80 см)</b>\n\n"
            "Введите <code>кол-во общий_вес_кг</code> (опционально: <code>высота_см</code>)\n"
            "<i>Примеры: <code>10 4500</code> или <code>12 6000 180</code></i>"
        ),
        "cargo_ask_custom": (
            "📐 <b>Произвольные габариты груза</b>\n\n"
            "Введите <code>Д Ш В кол-во вес_1_места_кг</code> (габариты в см)\n"
            "<i>Пример: <code>120x80x140 6 350</code> (6 мест по 120×80×140 см, по 350 кг каждое)</i>"
        ),
        "cargo_bad_input": "Не удалось распознать параметры груза. Проверьте формат по примеру выше.",
        "cargo_result": (
            "📦 <b>Анализ груза и загрузки фуры</b>\n\n"
            "📐 <b>Места:</b> {qty} × ({l:.0f}×{w:.0f}×{h:.0f} см) · {stack_label}\n"
            "⚖️ <b>Фактический вес:</b> {gross:,.0f} кг\n"
            "🧊 <b>Объём:</b> {cbm:.2f} м³ (CBM)\n"
            "📏 <b>Погрузочные метры:</b> <b>{ldm:.2f} LDM</b> (~{eur_eq:.1f} EUR-паллет)\n"
            "🚛 <b>Заполнение фуры 13.6м:</b> <b>{fill:.1f}%</b> {trailers_note}\n\n"
            "🧮 <b>Оплачиваемый вес</b>\n"
            "   • Авто ЕС (1 LDM = 1 750 кг / 1 м³ = 333 кг): <b>{road_kg:,.0f} кг</b> ({billed_note})\n"
            "   • Авиа IATA (1 м³ = 167 кг): <b>{air_kg:,.0f} кг</b>\n\n"
            "💡 <b>Рекомендуемый транспорт:</b> <b>{rec_eq}</b>"
        ),
        "cargo_stack_yes": "Штабелируемый",
        "cargo_stack_no": "Нештабелируемый",
        "cargo_billed_actual": "по фактическому весу",
        "cargo_billed_ldm": "по погрузочным метрам LDM",
        "cargo_billed_volume": "по объёмному весу CBM",
        "cargo_trailers_multi": "(потребуется фур: {n})",
        "btn_toggle_stack": "📚 Штабелирование вкл/выкл",
        "btn_route_from_cargo": "📍 Рассчитать маршрут с этим грузом",

        "rates_msg": "⏳ Загружаю актуальные курсы валют...",
        "rates_error": "Не удалось получить курсы валют. Попробуйте позже.",
        "rates_choose_base": "💱 Выберите базовую валюту:",
        "rates_table_title": "💱 <b>Курсы валют — база {base}</b> ({date})",
        "rates_trend_note": "<i>Тренд относительно предыдущего зафиксированного дня.</i>",
        "rates_btn_convert": "🔄 Конвертировать сумму",
        "rates_btn_change_base": "🌍 Сменить базу",
        "convert_prompt": "Введите сумму и валюту (например, <code>1500 EUR</code> или <code>4500 PLN</code>) для перевода в <b>{base}</b>:",
        "convert_bad_format": "Используйте формат <code>1500 EUR</code> (сумма и код валюты).",
        "convert_unknown_currency": "Неизвестная валюта. Поддерживаются: {currencies}",
        "convert_result": "💱 <b>{amount:,.2f} {from_cur}</b> = <b>{converted:,.2f} {to_cur}</b>",

        "market_header": (
            "📊 <b>Тарифы по Европе и живые цены на дизель</b>\n\n"
            "<i>Базовые тарифы в EUR (для международных рейсов: 65% страна отправления + 35% назначения). "
            "База BAF: €1.60/л.</i>\n"
        ),
        "market_footer": (
            "\n<b>Коэффициенты транспорта:</b>\n"
            "• 🚛 FTL Тент: ×1.00 (до 24т)\n"
            "• ❄️ Рефрижератор (-20..+15°C): ×1.24\n"
            "• ☣️ ADR Опасный груз: ×1.28\n"
            "• ⚡ Экспресс-бус 3.5т: ×0.68 (до 1.2т)\n"
            "• 📦 LTL Догруз: мин. €55 + живой BAF"
        ),

        "incoterms_title": (
            "📘 <b>Справочник Incoterms® 2020</b>\n\n"
            "Нажмите на любое из 11 правил, чтобы посмотреть переход риска, оплату фрахта, "
            "таможню и распределение ответственности Продавец / Покупатель:"
        ),
        "inco_mode_any": "Любой вид транспорта (авто, ж/д, авиа, мультимодальный)",
        "inco_mode_sea": "Только морской и внутренний водный транспорт",
        "inco_seller": "Продавец",
        "inco_buyer": "Покупатель",
        "inco_required": "Обязательно",
        "inco_optional": "По желанию",
        "inco_card": (
            "📘 <b>{code} — {name}</b> (Incoterms® 2020)\n"
            "<i>{mode_text}</i>\n\n"
            "<b>Распределение ответственности:</b>\n"
            "{bar}\n"
            "🟩 {seller_lbl} ({seller_pct}%) · 🟦 {buyer_lbl} ({buyer_pct}%)\n\n"
            "⚡ <b>Переход риска:</b> {risk}\n"
            "🚚 <b>Основной фрахт оплачивает:</b> {freight_payer}\n"
            "🛃 <b>Экспорт:</b> {export_c} · <b>Импорт:</b> {import_c}\n"
            "🛡 <b>Обязательное страхование:</b> {insurance}\n\n"
            "💡 {summary}"
        ),
        "btn_inco_back": "◀️ Все правила Incoterms",

        "history_title": "📜 <b>Мои расчёты и избранные маршруты</b>\n\nНажмите на любой рейс для мгновенного пересчёта по свежим курсам и дизелю:",
        "history_empty": (
            "📜 <b>История пока пуста</b>\n\n"
            "Рассчитайте первый рейс через <b>📍 Маршрут и ставка</b> — последние расчёты и избранное появятся здесь."
        ),
        "btn_requote": "🔄 Пересчитать сейчас",
        "btn_delete_quote": "🗑 Удалить",
        "quote_deleted": "Запись удалена.",

        "help_msg": (
            "❓ <b>Logistic Assistant — Справка</b>\n\n"
            "• /route — Расчёт ставки (FTL, LTL, Реф, ADR, Экспресс) + срок по ЕС 561/2006 и CO₂\n"
            "• /cargo — Калькулятор CBM, LDM, европаллет, заполнения фуры и оплачиваемого веса\n"
            "• /rates — Актуальные курсы валют с дневным трендом и конвертером\n"
            "• /market — Базовые тарифы по 18 странам Европы + живой дизель\n"
            "• /incoterms — Интерактивный справочник Incoterms® 2020\n"
            "• /history — Сохранённые маршруты и история расчётов\n"
            "• /settings — Выбор языка (8 языков) и валюты расчёта\n\n"
            "<i>Совет: под каждым расчётом можно в 1 клик сменить тип транспорта или сформировать оферту для клиента.</i>"
        ),
    },

    "uk": {
        "start": (
            "Привіт, <b>{name}</b>! 👋\n\n"
            "Ласкаво просимо до <b>Logistic Assistant</b> — професійного інструменту для розрахунку "
            "європейських вантажоперевезень, планування завантаження та роботи логіста.\n\n"
            "📍 <b>Маршрут і ставка</b> — OSRM-маршрут, FTL/LTL/Реф/ADR/Експрес-бус, актуальний дизель BAF, "
            "час доставки за нормами ЄС 561/2006 та викиди CO₂.\n"
            "📦 <b>Вантаж і LDM</b> — об’єм (CBM), вантажні метри (LDM), % заповнення фури та оплачувана вага.\n"
            "💱 <b>Курси валют</b> — актуальні курси з трендом і швидким конвертером.\n"
            "📊 <b>Ринок і дизель</b> — тарифи по 18 країнах Європи + живі ціни на пальне.\n"
            "📘 <b>Incoterms® 2020</b> — інтерактивний довідник усіх 11 правил.\n"
            "📜 <b>Мої розрахунки</b> — збережені напрямки та перерахунок в 1 клік.\n\n"
            "Оберіть потрібний інструмент нижче:"
        ),
        "btn_calc": "📍 Маршрут і ставка",
        "btn_cargo": "📦 Вантаж і LDM",
        "btn_rates": "💱 Курси валют",
        "btn_market": "📊 Ринок і дизель",
        "btn_incoterms": "📘 Incoterms 2020",
        "btn_history": "📜 Мої розрахунки",
        "btn_settings": "⚙️ Мова і валюта",
        "btn_help": "❓ Допомога",
        "btn_main_menu": "🏠 Головне меню",
        "btn_cancel": "❌ Скасувати",
        "cancelled": "Дію скасовано. Оберіть розділ у меню.",
        "session_expired": "⏳ Сесія застаріла. Почніть новий розрахунок із меню.",
        "settings_title": (
            "⚙️ <b>Налаштування</b>\n\n"
            "🌐 Мова інтерфейсу: <b>{lang_name}</b>\n"
            "💱 Валюта розрахунків: <b>{currency}</b>\n\n"
            "Оберіть мову або валюту нижче:"
        ),
        "lang_set": "✅ Мову змінено на Українську.",
        "currency_set": "✅ Валюту розрахунків змінено на {currency}.",
        "calc_msg": (
            "📍 <b>Калькулятор маршруту і фрахту</b>\n\n"
            "Введіть маршрут у форматі <code>Місто А - Місто Б</code>\n"
            "<i>Приклади: Краків - Берлін · Київ - Варшава · Львів - Мілан</i>"
        ),
        "calc_msg_with_weight": (
            "📍 <b>Розрахунок маршруту</b> (оплачувана вага вантажу: <b>{weight:.0f} кг</b>)\n\n"
            "Введіть маршрут у форматі <code>Місто А - Місто Б</code>:"
        ),
        "calc_working": "⏳ Будую автомаршрут, завантажую ціни на дизель та графік ЄС...",
        "calc_bad_format": "Не вдалося розпізнати маршрут. Використовуйте формат <code>Місто А - Місто Б</code>.",
        "calc_not_found": "Не вдалося знайти одне з міст. Перевірте написання або додайте країну.",
        "calc_ask_weight": (
            "🛣 Маршрут знайдено: <b>{origin} → {destination}</b> (<b>{distance:.0f} км</b>)\n\n"
            "📦 Введіть вагу вантажу в <b>кг</b> (наприклад, <code>1200</code>):"
        ),
        "calc_weight_bad_format": "Введіть коректну додатну вагу в кг, наприклад <code>1200</code>.",
        "calc_ask_type": "🚚 Оберіть тип транспорту для <b>{origin} → {destination}</b> ({weight:.0f} кг):",
        "eq_ftl": "🚛 FTL (Тент 24т)",
        "eq_ltl": "📦 LTL (Довантаження)",
        "eq_reefer": "❄️ Рефрижератор (-20..+15°C)",
        "eq_adr": "☣️ ADR (Небезпечний)",
        "eq_express": "⚡ Експрес-бус (3.5т)",
        "eq_short_ftl": "FTL Тент",
        "eq_short_ltl": "LTL Довантаження",
        "eq_short_reefer": "FTL Рефрижератор",
        "eq_short_adr": "FTL ADR",
        "eq_short_express": "Експрес-бус 3.5т",
        "quote_header": "📄 <b>Розрахунок ставки</b> <code>#{ref}</code>",
        "quote_lane": "📍 <b>Маршрут:</b> {origin} ({o_cc}) → {destination} ({d_cc})",
        "quote_dist": "📏 <b>Відстань:</b> {distance:.0f} км {approx}",
        "quote_cargo": "📦 <b>Вага:</b> {weight:,.0f} кг · <b>Тип:</b> {eq_label}",
        "quote_transit_ec": "⏱ <b>Термін доставки (ЄС 561/2006):</b> ~{total_h:.1f} год ({days} дн. · {drive_h:.1f} год руху, {rests} відп.)",
        "quote_transit_van": "⏱ <b>Термін доставки (Експрес 3.5т):</b> ~{total_h:.1f} год ({days} дн. · {drive_h:.1f} год руху)",
        "quote_breakdown": "💶 <b>Структура вартості</b>",
        "quote_base": "   • Базовий фрахт: <b>€{base:,.2f}</b>",
        "quote_eq_sur": "   • Надбавка за транспорт / ADR: <b>+€{sur:,.2f}</b>",
        "quote_baf": "   • Паливний BAF ({diesel:.2f} €/л): <b>{baf_sign}€{baf_abs:,.2f}</b>",
        "quote_total": "💰 <b>Підсумкова ставка:</b> <b>€{eur:,.2f}</b> (€{per_km:.2f}/км)",
        "quote_fx_line": "   ≈ <b>${usd:,.2f} USD</b>{extra_cur}",
        "quote_co2": "🌱 <b>Викиди CO₂ (GLEC):</b> ~{co2:,.1f} кг CO₂e",
        "quote_weight_warn": "⚠️ <i>Увага: {weight:,.0f} кг перевищує ліміт цього авто ({max_kg:,} кг). Оберіть FTL або розділіть вантаж.</i>",
        "quote_approx_tag": "(орієнтовний шлях)",
        "btn_switch_eq": "🔄 Змінити транспорт",
        "btn_client_quote": "📋 Оферта клієнту",
        "btn_save_quote": "⭐ Зберегти",
        "btn_saved_quote": "★ Збережено",
        "btn_new_route": "📍 Новий маршрут",
        "quote_saved_toast": "⭐ Збережено в «Мої розрахунки»",
        "quote_unsaved_toast": "Прибрано з обраного",
        "client_offer_title": "📋 <b>КОМЕРЦІЙНА ПРОПОЗИЦІЯ НА ПЕРЕВЕЗЕННЯ</b>",
        "client_offer_footer": "<i>Орієнтовна ставка, чинна 48 год · Без митного оформлення. Створено в Logistic Assistant.</i>",
        "cargo_menu": (
            "📦 <b>Калькулятор вантажу, LDM та оплачуваної ваги</b>\n\n"
            "Розраховує об’єм (CBM), вантажні метри (LDM), % заповнення фури 13.6м та оплачувану вагу.\n\n"
            "Оберіть спосіб введення:"
        ),
        "btn_cargo_eur": "🧱 Європалети (120×80 см)",
        "btn_cargo_custom": "📐 Власні габарити",
        "cargo_ask_pallets": "🧱 Введіть <code>кількість загальна_вага_кг</code> (опціонально: <code>висота_см</code>)\n<i>Приклад: <code>10 4500</code></i>",
        "cargo_ask_custom": "📐 Введіть <code>Д Ш В кількість вага_1_місця_кг</code> (см)\n<i>Приклад: <code>120x80x140 6 350</code></i>",
        "cargo_bad_input": "Не вдалося розпізнати параметри вантажу. Перевірте формат за прикладом.",
        "cargo_result": (
            "📦 <b>Аналіз вантажу та завантаження фури</b>\n\n"
            "📐 <b>Місця:</b> {qty} × ({l:.0f}×{w:.0f}×{h:.0f} см) · {stack_label}\n"
            "⚖️ <b>Фактична вага:</b> {gross:,.0f} кг\n"
            "🧊 <b>Об’єм:</b> {cbm:.2f} м³ (CBM)\n"
            "📏 <b>Вантажні метри:</b> <b>{ldm:.2f} LDM</b> (~{eur_eq:.1f} EUR-палет)\n"
            "🚛 <b>Заповнення фури 13.6м:</b> <b>{fill:.1f}%</b> {trailers_note}\n\n"
            "🧮 <b>Оплачувана вага</b>\n"
            "   • Авто ЄС (1 LDM = 1 750 кг / 1 м³ = 333 кг): <b>{road_kg:,.0f} кг</b> ({billed_note})\n"
            "   • Авіа IATA (1 м³ = 167 кг): <b>{air_kg:,.0f} кг</b>\n\n"
            "💡 <b>Рекомендований транспорт:</b> <b>{rec_eq}</b>"
        ),
        "cargo_stack_yes": "Штабельований",
        "cargo_stack_no": "Нештабельований",
        "cargo_billed_actual": "за фактичною вагою",
        "cargo_billed_ldm": "за вантажними метрами LDM",
        "cargo_billed_volume": "за об’ємною вагою CBM",
        "cargo_trailers_multi": "(потрібно фур: {n})",
        "btn_toggle_stack": "📚 Штабелювання увімк/вимк",
        "btn_route_from_cargo": "📍 Розрахувати маршрут із цим вантажем",
        "rates_msg": "⏳ Завантажую актуальні курси валют...",
        "rates_error": "Не вдалося отримати курси валют. Спробуйте пізніше.",
        "rates_choose_base": "💱 Оберіть базову валюту:",
        "rates_table_title": "💱 <b>Курси валют — база {base}</b> ({date})",
        "rates_trend_note": "<i>Тренд відносно попереднього збереженого дня.</i>",
        "rates_btn_convert": "🔄 Конвертувати суму",
        "rates_btn_change_base": "🌍 Змінити базу",
        "convert_prompt": "Введіть суму та валюту (наприклад, <code>1500 EUR</code>) для конвертації у <b>{base}</b>:",
        "convert_bad_format": "Використовуйте формат <code>1500 EUR</code>.",
        "convert_unknown_currency": "Невідома валюта. Підтримуються: {currencies}",
        "convert_result": "💱 <b>{amount:,.2f} {from_cur}</b> = <b>{converted:,.2f} {to_cur}</b>",
        "market_header": "📊 <b>Тарифи по Європі та живі ціни на дизель</b>\n\n<i>Базові тарифи в EUR (65% країна відправлення + 35% призначення). База BAF: €1.60/л.</i>\n",
        "market_footer": "\n<b>Коефіцієнти транспорту:</b>\n• 🚛 FTL Тент: ×1.00\n• ❄️ Рефрижератор: ×1.24\n• ☣️ ADR: ×1.28\n• ⚡ Експрес-бус 3.5т: ×0.68\n• 📦 LTL: мін. €55 + BAF",
        "incoterms_title": "📘 <b>Довідник Incoterms® 2020</b>\n\nОберіть будь-яке з 11 правил, щоб перевірити перехід ризику, оплату фрахту та митницю:",
        "inco_mode_any": "Будь-який вид транспорту (авто, залізниця, авіа)",
        "inco_mode_sea": "Лише морський та внутрішній водний транспорт",
        "inco_seller": "Продавець",
        "inco_buyer": "Покупець",
        "inco_required": "Обов’язково",
        "inco_optional": "Опціонально",
        "inco_card": (
            "📘 <b>{code} — {name}</b> (Incoterms® 2020)\n<i>{mode_text}</i>\n\n"
            "<b>Розподіл відповідальності:</b>\n{bar}\n🟩 {seller_lbl} ({seller_pct}%) · 🟦 {buyer_lbl} ({buyer_pct}%)\n\n"
            "⚡ <b>Перехід ризику:</b> {risk}\n"
            "🚚 <b>Основний фрахт сплачує:</b> {freight_payer}\n"
            "🛃 <b>Експорт:</b> {export_c} · <b>Імпорт:</b> {import_c}\n"
            "🛡 <b>Обов’язкове страхування:</b> {insurance}\n\n"
            "💡 {summary}"
        ),
        "btn_inco_back": "◀️ Усі правила Incoterms",
        "history_title": "📜 <b>Мої розрахунки та збережені маршрути</b>\n\nНатисніть на рейс для миттєвого перерахунку за свіжими курсами й дизелем:",
        "history_empty": "📜 <b>Історія поки порожня</b>\n\nРозрахуйте перший маршрут через <b>📍 Маршрут і ставка</b>.",
        "btn_requote": "🔄 Перерахувати зараз",
        "btn_delete_quote": "🗑 Видалити",
        "quote_deleted": "Запис видалено.",
        "help_msg": (
            "❓ <b>Logistic Assistant — Довідка</b>\n\n"
            "• /route — Розрахунок ставки (FTL, LTL, Реф, ADR, Експрес) + ЄС 561/2006 і CO₂\n"
            "• /cargo — Калькулятор CBM, LDM, європалет та оплачуваної ваги\n"
            "• /rates — Актуальні курси валют із трендом і конвертером\n"
            "• /market — Тарифи по 18 країнах Європи + живий дизель\n"
            "• /incoterms — Інтерактивний довідник Incoterms® 2020\n"
            "• /history — Збережені маршрути та історія\n"
            "• /settings — Мова (8 мов) та валюта розрахунку"
        ),
    },

    "pl": {
        "start": (
            "Cześć, <b>{name}</b>! 👋\n\n"
            "Witaj w <b>Logistic Assistant</b> — profesjonalnym narzędziu dla spedytorów i inżynierów logistyki "
            "do wyceny transportu drogowego w Europie.\n\n"
            "📍 <b>Trasa i fracht</b> — routing OSRM, wycena FTL/LTL/Chłodnia/ADR/Bus 3.5t, aktualny BAF diesla, "
            "czas jazdy wg EC 561/2006 oraz ślad węglowy CO₂.\n"
            "📦 <b>Ładunek i LDM</b> — CBM, metry ładowne (LDM), wypełnienie naczepy 13.6m i waga płatna.\n"
            "💱 <b>Kursy walut</b> — kursy na żywo z trendem dziennym i przelicznikiem.\n"
            "📊 <b>Rynek i diesel</b> — stawki w 18 krajach Europy + aktualne ceny paliwa.\n"
            "📘 <b>Incoterms® 2020</b> — interaktywny przewodnik po 11 regułach ICC.\n"
            "📜 <b>Moje wyceny</b> — zapisane trasy i szybkie przeliczanie.\n\n"
            "Wybierz narzędzie z menu poniżej:"
        ),
        "btn_calc": "📍 Trasa i fracht",
        "btn_cargo": "📦 Ładunek i LDM",
        "btn_rates": "💱 Kursy walut",
        "btn_market": "📊 Rynek i diesel",
        "btn_incoterms": "📘 Incoterms 2020",
        "btn_history": "📜 Moje wyceny",
        "btn_settings": "⚙️ Język i waluta",
        "btn_help": "❓ Pomoc",
        "btn_main_menu": "🏠 Menu główne",
        "btn_cancel": "❌ Anuluj",
        "cancelled": "Anulowano. Wybierz opcję z menu.",
        "session_expired": "⏳ Sesja wygasła. Rozpocznij nową wycenę z menu.",
        "settings_title": (
            "⚙️ <b>Ustawienia</b>\n\n"
            "🌐 Język: <b>{lang_name}</b>\n"
            "💱 Waluta wycen: <b>{currency}</b>\n\n"
            "Wybierz język lub domyślną walutę poniżej:"
        ),
        "lang_set": "✅ Język zmieniony na Polski.",
        "currency_set": "✅ Domyślna waluta wycen ustawiona na {currency}.",
        "calc_msg": (
            "📍 <b>Kalkulator trasy i frachtu</b>\n\n"
            "Wpisz trasę w formacie <code>Miasto A - Miasto B</code>\n"
            "<i>Przykłady: Kraków - Berlin · Warszawa - Mediolan · Gdańsk - Rotterdam</i>"
        ),
        "calc_msg_with_weight": (
            "📍 <b>Kalkulator trasy</b> (waga płatna ładunku: <b>{weight:.0f} kg</b>)\n\n"
            "Wpisz trasę jako <code>Miasto A - Miasto B</code>:"
        ),
        "calc_working": "⏳ Obliczam trasę, dodatek paliwowy BAF i czas jazdy EC 561/2006...",
        "calc_bad_format": "Nie rozpoznano trasy. Użyj formatu <code>Miasto A - Miasto B</code>.",
        "calc_not_found": "Nie znaleziono jednego z miast. Sprawdź pisownię lub dopisz kraj.",
        "calc_ask_weight": (
            "🛣 Znaleziono trasę: <b>{origin} → {destination}</b> (<b>{distance:.0f} km</b>)\n\n"
            "📦 Podaj wagę ładunku w <b>kg</b> (np. <code>1200</code> lub <code>18000</code>):"
        ),
        "calc_weight_bad_format": "Podaj poprawną wagę w kg (np. <code>1200</code>).",
        "calc_ask_type": "🚚 Wybierz typ pojazdu dla <b>{origin} → {destination}</b> ({weight:.0f} kg):",
        "eq_ftl": "🚛 FTL (Plandeka 24t)",
        "eq_ltl": "📦 LTL (Doładunek)",
        "eq_reefer": "❄️ Chłodnia (-20..+15°C)",
        "eq_adr": "☣️ ADR (Niebezpieczne)",
        "eq_express": "⚡ Bus Ekspres (3.5t)",
        "eq_short_ftl": "FTL Plandeka",
        "eq_short_ltl": "LTL Doładunek",
        "eq_short_reefer": "FTL Chłodnia",
        "eq_short_adr": "FTL ADR",
        "eq_short_express": "Bus Ekspres 3.5t",
        "quote_header": "📄 <b>Wycena frachtu</b> <code>#{ref}</code>",
        "quote_lane": "📍 <b>Trasa:</b> {origin} ({o_cc}) → {destination} ({d_cc})",
        "quote_dist": "📏 <b>Dystans:</b> {distance:.0f} km {approx}",
        "quote_cargo": "📦 <b>Waga:</b> {weight:,.0f} kg · <b>Usługa:</b> {eq_label}",
        "quote_transit_ec": "⏱ <b>Czas tranzytu (EC 561/2006):</b> ~{total_h:.1f} h ({days} dni · {drive_h:.1f} h jazdy, {rests} pauz dob.)",
        "quote_transit_van": "⏱ <b>Czas tranzytu (Bus 3.5t):</b> ~{total_h:.1f} h ({days} dni · {drive_h:.1f} h jazdy)",
        "quote_breakdown": "💶 <b>Struktura kosztu</b>",
        "quote_base": "   • Fracht bazowy: <b>€{base:,.2f}</b>",
        "quote_eq_sur": "   • Dopłata za sprzęt / ADR: <b>+€{sur:,.2f}</b>",
        "quote_baf": "   • Dodatek BAF ({diesel:.2f} €/l): <b>{baf_sign}€{baf_abs:,.2f}</b>",
        "quote_total": "💰 <b>Szacowana stawka:</b> <b>€{eur:,.2f}</b> (€{per_km:.2f}/km)",
        "quote_fx_line": "   ≈ <b>${usd:,.2f} USD</b>{extra_cur}",
        "quote_co2": "🌱 <b>Emisja CO₂ (GLEC):</b> ~{co2:,.1f} kg CO₂e",
        "quote_weight_warn": "⚠️ <i>Uwaga: {weight:,.0f} kg przekracza ładowność pojazdu ({max_kg:,} kg). Rozważ FTL lub podział partii.</i>",
        "quote_approx_tag": "(szacowany dystans)",
        "btn_switch_eq": "🔄 Zmień pojazd",
        "btn_client_quote": "📋 Oferta dla klienta",
        "btn_save_quote": "⭐ Zapisz trasę",
        "btn_saved_quote": "★ Zapisano",
        "btn_new_route": "📍 Nowa trasa",
        "quote_saved_toast": "⭐ Zapisano w «Moje wyceny»",
        "quote_unsaved_toast": "Usunięto z zapisanych",
        "client_offer_title": "📋 <b>OFERTA TRANSPORTOWA</b>",
        "client_offer_footer": "<i>Wycena orientacyjna ważna 48h · Bez odprawy celnej. Wygenerowano w Logistic Assistant.</i>",
        "cargo_menu": (
            "📦 <b>Kalkulator ładunku, LDM i wagi płatnej</b>\n\n"
            "Oblicz kubaturę (CBM), metry ładowne (LDM), wypełnienie naczepy 13.6m oraz wagę płatną (drogową i lotniczą).\n\n"
            "Wybierz sposób wprowadzania:"
        ),
        "btn_cargo_eur": "🧱 Europalety (120×80 cm)",
        "btn_cargo_custom": "📐 Własne wymiary",
        "cargo_ask_pallets": "🧱 Podaj <code>liczba_palet waga_całkowita_kg</code> (opcjonalnie: <code>wysokość_cm</code>)\n<i>Przykład: <code>10 4500</code></i>",
        "cargo_ask_custom": "📐 Podaj <code>D S W ilość waga_1_szt_kg</code> (cm)\n<i>Przykład: <code>120x80x140 6 350</code></i>",
        "cargo_bad_input": "Nie udało się odczytać wymiarów. Sprawdź format wg przykładu.",
        "cargo_result": (
            "📦 <b>Analiza przestrzeni i wagi płatnej</b>\n\n"
            "📐 <b>Jednostki:</b> {qty} × ({l:.0f}×{w:.0f}×{h:.0f} cm) · {stack_label}\n"
            "⚖️ <b>Waga brutto:</b> {gross:,.0f} kg\n"
            "🧊 <b>Objętość:</b> {cbm:.2f} m³ (CBM)\n"
            "📏 <b>Metry ładowne:</b> <b>{ldm:.2f} LDM</b> (~{eur_eq:.1f} EUR-palet)\n"
            "🚛 <b>Wypełnienie naczepy 13.6m:</b> <b>{fill:.1f}%</b> {trailers_note}\n\n"
            "🧮 <b>Waga płatna</b>\n"
            "   • Drogowa UE (1 LDM = 1 750 kg / 1 m³ = 333 kg): <b>{road_kg:,.0f} kg</b> ({billed_note})\n"
            "   • Lotnicza IATA (1 m³ = 167 kg): <b>{air_kg:,.0f} kg</b>\n\n"
            "💡 <b>Zalecany środek transportu:</b> <b>{rec_eq}</b>"
        ),
        "cargo_stack_yes": "Piętrowalne",
        "cargo_stack_no": "Niepiętrowalne",
        "cargo_billed_actual": "wg wagi rzeczywistej",
        "cargo_billed_ldm": "wg metrów ładownych LDM",
        "cargo_billed_volume": "wg wagi objętościowej CBM",
        "cargo_trailers_multi": "(wymagane naczepy: {n})",
        "btn_toggle_stack": "📚 Przełącz piętrowanie",
        "btn_route_from_cargo": "📍 Wyceń trasę dla tego ładunku",
        "rates_msg": "⏳ Pobieram aktualne kursy walut...",
        "rates_error": "Nie udało się pobrać kursów walut. Spróbuj później.",
        "rates_choose_base": "💱 Wybierz walutę bazową:",
        "rates_table_title": "💱 <b>Kursy walut — baza {base}</b> ({date})",
        "rates_trend_note": "<i>Trend względem poprzedniego zapisanego dnia.</i>",
        "rates_btn_convert": "🔄 Przelicz kwotę",
        "rates_btn_change_base": "🌍 Zmień bazę",
        "convert_prompt": "Wpisz kwotę i walutę (np. <code>1500 EUR</code>), aby przeliczyć na <b>{base}</b>:",
        "convert_bad_format": "Użyj formatu <code>1500 EUR</code>.",
        "convert_unknown_currency": "Nieznana waluta. Obsługiwane: {currencies}",
        "convert_result": "💱 <b>{amount:,.2f} {from_cur}</b> = <b>{converted:,.2f} {to_cur}</b>",
        "market_header": "📊 <b>Stawki frachtowe w Europie i aktualny diesel</b>\n\n<i>Bazowe stawki w EUR (65% kraj załadunku + 35% rozładunku). Baza BAF: €1.60/l.</i>\n",
        "market_footer": "\n<b>Mnożniki pojazdów:</b>\n• 🚛 FTL Plandeka: ×1.00\n• ❄️ Chłodnia: ×1.24\n• ☣️ ADR: ×1.28\n• ⚡ Bus Ekspres 3.5t: ×0.68\n• 📦 LTL: min. €55 + BAF",
        "incoterms_title": "📘 <b>Przewodnik Incoterms® 2020</b>\n\nWybierz dowolną z 11 reguł ICC, aby sprawdzić przejście ryzyka, fracht i odprawy celne:",
        "inco_mode_any": "Dowolny środek transportu (drogowy, kolej, lotniczy)",
        "inco_mode_sea": "Tylko transport morski i wodny śródlądowy",
        "inco_seller": "Sprzedający",
        "inco_buyer": "Kupujący",
        "inco_required": "Wymagane",
        "inco_optional": "Opcjonalne",
        "inco_card": (
            "📘 <b>{code} — {name}</b> (Incoterms® 2020)\n<i>{mode_text}</i>\n\n"
            "<b>Podział odpowiedzialności:</b>\n{bar}\n🟩 {seller_lbl} ({seller_pct}%) · 🟦 {buyer_lbl} ({buyer_pct}%)\n\n"
            "⚡ <b>Przejście ryzyka:</b> {risk}\n"
            "🚚 <b>Fracht główny opłaca:</b> {freight_payer}\n"
            "🛃 <b>Eksport:</b> {export_c} · <b>Import:</b> {import_c}\n"
            "🛡 <b>Obowiązkowe ubezpieczenie:</b> {insurance}\n\n"
            "💡 {summary}"
        ),
        "btn_inco_back": "◀️ Wszystkie reguły Incoterms",
        "history_title": "📜 <b>Moje wyceny i zapisane trasy</b>\n\nKliknij wycenę, aby przeliczyć ją po aktualnym kursie i cenie diesla:",
        "history_empty": "📜 <b>Brak wycen</b>\n\nOblicz pierwszą trasę przez <b>📍 Trasa i fracht</b>.",
        "btn_requote": "🔄 Przelicz teraz",
        "btn_delete_quote": "🗑 Usuń",
        "quote_deleted": "Usunięto wycenę.",
        "help_msg": (
            "❓ <b>Logistic Assistant — Pomoc</b>\n\n"
            "• /route — Kalkulacja frachtu (FTL, LTL, Chłodnia, ADR, Bus 3.5t) + EC 561/2006 i CO₂\n"
            "• /cargo — Kalkulator CBM, LDM, europalet i wagi płatnej\n"
            "• /rates — Kursy walut na żywo z trendem i przelicznikiem\n"
            "• /market — Stawki w 18 krajach Europy + żywe ceny diesla\n"
            "• /incoterms — Interaktywne Incoterms® 2020\n"
            "• /history — Zapisane trasy i historia wycen\n"
            "• /settings — Język (8 języków) i waluta"
        ),
    },

    "de": {
        "btn_calc": "📍 Route & Fracht",
        "btn_cargo": "📦 Ladung & LDM",
        "btn_rates": "💱 Wechselkurse",
        "btn_market": "📊 Markt & Diesel",
        "btn_incoterms": "📘 Incoterms 2020",
        "btn_history": "📜 Meine Angebote",
        "btn_settings": "⚙️ Sprache & Währung",
        "btn_help": "❓ Hilfe",
        "btn_main_menu": "🏠 Hauptmenü",
        "btn_cancel": "❌ Abbrechen",
        "lang_set": "✅ Sprache auf Deutsch geändert.",
        "currency_set": "✅ Standardwährung auf {currency} gesetzt.",
        "calc_msg": "📍 <b>Routen- &amp; Frachtrechner</b>\n\nGib die Route als <code>Stadt A - Stadt B</code> ein (z.B. <code>Krakow - Berlin</code>):",
        "calc_ask_weight": "🛣 Route: <b>{origin} → {destination}</b> (<b>{distance:.0f} km</b>)\n\n📦 Gib das Gewicht in <b>kg</b> ein (z.B. <code>1200</code>):",
        "calc_ask_type": "🚚 Wähle Fahrzeugtyp für <b>{origin} → {destination}</b> ({weight:.0f} kg):",
        "eq_ftl": "🚛 FTL (Plane 24t)",
        "eq_ltl": "📦 LTL (Teilladung)",
        "eq_reefer": "❄️ Kühl-LKW (-20..+15°C)",
        "eq_adr": "☣️ ADR (Gefahrgut)",
        "eq_express": "⚡ Express-Sprinter (3.5t)",
    },
    "fr": {
        "btn_calc": "📍 Itinéraire & Fret",
        "btn_cargo": "📦 Colis & LDM",
        "btn_rates": "💱 Taux de change",
        "btn_market": "📊 Marché & Diesel",
        "btn_incoterms": "📘 Incoterms 2020",
        "btn_history": "📜 Mes devis",
        "btn_settings": "⚙️ Langue & Devise",
        "btn_help": "❓ Aide",
        "btn_main_menu": "🏠 Menu principal",
        "btn_cancel": "❌ Annuler",
        "lang_set": "✅ Langue changée en Français.",
        "currency_set": "✅ Devise par défaut définie sur {currency}.",
        "calc_msg": "📍 <b>Calculateur d'itinéraire</b>\n\nEntrez <code>Ville A - Ville B</code> (ex. <code>Cracovie - Berlin</code>) :",
        "eq_ftl": "🚛 FTL (Complet 24t)",
        "eq_ltl": "📦 LTL (Groupage)",
        "eq_reefer": "❄️ Frigorifique",
        "eq_adr": "☣️ ADR (Dangereux)",
        "eq_express": "⚡ Fourgon Express (3.5t)",
    },
    "it": {
        "btn_calc": "📍 Percorso & Nolo",
        "btn_cargo": "📦 Carico & LDM",
        "btn_rates": "💱 Tassi di cambio",
        "btn_market": "📊 Mercato & Diesel",
        "btn_incoterms": "📘 Incoterms 2020",
        "btn_history": "📜 I miei preventivi",
        "btn_settings": "⚙️ Lingua & Valuta",
        "btn_help": "❓ Aiuto",
        "btn_main_menu": "🏠 Menu principale",
        "btn_cancel": "❌ Annulla",
        "lang_set": "✅ Lingua impostata su Italiano.",
        "currency_set": "✅ Valuta predefinita impostata su {currency}.",
        "calc_msg": "📍 <b>Calcolo percorso</b>\n\nInserisci <code>Città A - Città B</code> (es. <code>Cracovia - Berlino</code>):",
    },
    "es": {
        "btn_calc": "📍 Ruta y Flete",
        "btn_cargo": "📦 Carga y LDM",
        "btn_rates": "💱 Tipos de cambio",
        "btn_market": "📊 Mercado y Diésel",
        "btn_incoterms": "📘 Incoterms 2020",
        "btn_history": "📜 Mis cotizaciones",
        "btn_settings": "⚙️ Idioma y Moneda",
        "btn_help": "❓ Ayuda",
        "btn_main_menu": "🏠 Menú principal",
        "btn_cancel": "❌ Cancelar",
        "lang_set": "✅ Idioma cambiado a Español.",
        "currency_set": "✅ Moneda predeterminada cambiada a {currency}.",
        "calc_msg": "📍 <b>Calculadora de ruta</b>\n\nIngresa <code>Ciudad A - Ciudad B</code> (ej. <code>Cracovia - Berlín</code>):",
    },
}

LANG_NAMES: dict[str, str] = {
    "en": "🇬🇧 English",
    "ru": "🇷🇺 Русский",
    "uk": "🇺🇦 Українська",
    "pl": "🇵🇱 Polski",
    "de": "🇩🇪 Deutsch",
    "fr": "🇫🇷 Français",
    "it": "🇮🇹 Italiano",
    "es": "🇪🇸 Español",
}

MENU_BUTTON_KEYS = (
    "btn_calc",
    "btn_cargo",
    "btn_rates",
    "btn_market",
    "btn_incoterms",
    "btn_history",
    "btn_settings",
    "btn_help",
    "btn_main_menu",
)


def tr(lang: str, key: str) -> str:
    """Resolve localized string with clean fallback to English."""
    lang_dict = TEXTS.get(lang, TEXTS["en"])
    if key in lang_dict:
        return lang_dict[key]
    return TEXTS["en"].get(key, key)


def all_button_texts(key: str) -> list[str]:
    return list({tr(lang, key) for lang in SUPPORTED_LANGUAGES})


ALL_MENU_BUTTON_TEXTS: set[str] = {
    tr(lang, key)
    for lang in SUPPORTED_LANGUAGES
    for key in MENU_BUTTON_KEYS
}
