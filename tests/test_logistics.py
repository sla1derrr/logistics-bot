"""Unit and integration tests for Logistic Assistant v2.0."""

import os
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from aiohttp.test_utils import TestClient, TestServer

from bot.config import COUNTRY_TARIFFS, SUPPORTED_LANGUAGES
from bot.handlers.cargo import format_cargo_result, parse_eur_pallet_input
from bot.handlers.reference import format_incoterm_card, format_market_table
from bot.handlers.route import format_commercial_offer, format_quote_card, parse_weight_kg
from bot.i18n import ALL_MENU_BUTTON_TEXTS, TEXTS, tr
from bot.keyboards import (
    base_currency_keyboard,
    cancel_inline_keyboard,
    cargo_mode_keyboard,
    cargo_result_keyboard,
    equipment_keyboard,
    history_item_keyboard,
    history_list_keyboard,
    incoterm_detail_keyboard,
    incoterms_keyboard,
    main_menu_inline_keyboard,
    main_menu_keyboard,
    quote_actions_keyboard,
    rates_action_keyboard,
    settings_keyboard,
)
from bot.services.cargo import calculate_cargo, calculate_eur_pallets, parse_custom_cargo
from bot.services.freight import (
    calculate_freight_quote,
    compute_fuel_factor,
    estimate_co2_kg,
    get_corridor_tariffs,
)
from bot.services.incoterms import INCOTERMS_2020, responsibility_bar
from bot.services.routing import estimate_truck_transit, parse_route_input
from bot.storage import Storage
from main import build_webhook_secret, create_bot, create_dispatcher, create_webhook_app


class TestRoutingAndEC561(unittest.TestCase):
    def test_parse_route_input_handles_hyphenated_cities(self):
        self.assertEqual(parse_route_input("Bielsko-Biała - Berlin"), ("Bielsko-Biała", "Berlin"))
        self.assertEqual(parse_route_input("Warsaw → Milan"), ("Warsaw", "Milan"))
        self.assertEqual(parse_route_input("Киев до Краков"), ("Киев", "Краков"))
        self.assertEqual(parse_route_input("Krakow-Berlin"), ("Krakow", "Berlin"))
        self.assertIsNone(parse_route_input("Warsaw"))
        self.assertIsNone(parse_route_input(" - "))

    def test_ec561_short_haul(self):
        t = estimate_truck_transit(288.0, "ftl")  # 4.0h driving @ 72 km/h
        self.assertTrue(t.ec561_applied)
        self.assertEqual(t.driving_hours, 4.0)
        self.assertEqual(t.breaks_count, 0)
        self.assertEqual(t.daily_rests_count, 0)
        self.assertEqual(t.transit_days, 1)

    def test_ec561_single_day_with_break(self):
        t = estimate_truck_transit(576.0, "ftl")  # 8.0h driving -> 1x 45m break
        self.assertEqual(t.breaks_count, 1)
        self.assertEqual(t.daily_rests_count, 0)
        self.assertAlmostEqual(t.total_hours, 8.8, places=1)

    def test_ec561_multi_day_long_haul(self):
        t = estimate_truck_transit(1440.0, "ftl")  # 20.0h driving -> 2 daily rests (11h), 2 breaks (0.75h)
        self.assertEqual(t.daily_rests_count, 2)
        self.assertEqual(t.breaks_count, 2)
        self.assertEqual(t.driving_days, 3)
        self.assertEqual(t.transit_days, 2)
        self.assertAlmostEqual(t.total_hours, 43.5, places=1)

    def test_ltl_includes_hub_consolidation_buffer(self):
        t_ltl = estimate_truck_transit(325.0, "ltl")  # 5.0h driving + 0.75h break + 12h hub buffer
        self.assertAlmostEqual(t_ltl.total_hours, 17.8, places=1)

    def test_express_van_exempt_from_ec561_rests(self):
        t_van = estimate_truck_transit(880.0, "express")  # 10.0h @ 88 km/h
        self.assertFalse(t_van.ec561_applied)
        self.assertEqual(t_van.daily_rests_count, 0)
        self.assertLess(t_van.total_hours, estimate_truck_transit(880.0, "ftl").total_hours)


class TestCargoEngineering(unittest.TestCase):
    def test_eur_pallets_ldm_and_chargeable_weight(self):
        m = calculate_eur_pallets(10, 4500.0, height_cm=160.0, stackable=False)
        self.assertEqual(m.ldm, 4.0)
        self.assertEqual(m.eur_pallets_equiv, 10.0)
        self.assertEqual(m.road_chargeable_kg, 7000.0)  # 4.0 LDM * 1750 kg
        self.assertEqual(m.billed_by, "ldm")
        self.assertEqual(m.recommended_equipment, "ltl")
        self.assertEqual(m.trailers_needed, 1)

    def test_stackable_halves_floor_ldm(self):
        non_stack = calculate_eur_pallets(10, 4000.0, height_cm=110.0, stackable=False)
        stack = calculate_eur_pallets(10, 4000.0, height_cm=110.0, stackable=True)
        self.assertEqual(non_stack.ldm, 4.0)
        self.assertEqual(stack.ldm, 2.0)  # 2 layers fit in 2.70m trailer
        self.assertEqual(stack.billed_by, "actual")

    def test_heavy_cargo_recommends_ftl(self):
        m = calculate_eur_pallets(24, 22000.0, height_cm=180.0, stackable=False)
        self.assertEqual(m.billed_by, "actual")
        self.assertEqual(m.recommended_equipment, "ftl")
        self.assertGreater(m.trailer_fill_pct, 90.0)

    def test_multi_trailer_calculation(self):
        m = calculate_eur_pallets(40, 18000.0, height_cm=180.0, stackable=False)
        self.assertEqual(m.ldm, 16.0)
        self.assertEqual(m.trailers_needed, 2)

    def test_express_van_recommendation(self):
        m = calculate_eur_pallets(2, 800.0, height_cm=140.0, stackable=False)
        self.assertEqual(m.recommended_equipment, "express")

    def test_cargo_parsers_and_formatting(self):
        self.assertEqual(parse_custom_cargo("120x80x140 6 350"), (120.0, 80.0, 140.0, 6, 350.0))
        self.assertEqual(parse_custom_cargo("120×80×140 6 350,5"), (120.0, 80.0, 140.0, 6, 350.5))
        self.assertIsNone(parse_custom_cargo("120x80 -1 300"))
        self.assertEqual(parse_eur_pallet_input("10 4500"), (10, 4500.0, 160.0))
        self.assertEqual(parse_eur_pallet_input("12 6000 180"), (12, 6000.0, 180.0))
        self.assertIsNone(parse_eur_pallet_input("0 1000"))

        m = calculate_cargo(120, 80, 140, 6, 350)
        for lang in ("en", "ru", "uk", "pl"):
            rendered = format_cargo_result(m, lang)
            self.assertIn("LDM", rendered)


class TestFreightPricing(unittest.IsolatedAsyncioTestCase):
    def test_corridor_tariff_blending(self):
        ftl, ltl = get_corridor_tariffs("PL", "DE")
        self.assertAlmostEqual(ftl, round(0.65 * 1.22 + 0.35 * 1.62, 4), places=4)
        self.assertGreater(ftl, COUNTRY_TARIFFS["PL"][0])
        self.assertLess(ftl, COUNTRY_TARIFFS["DE"][0])
        self.assertGreater(ltl, 0)

    def test_fuel_baf_factor(self):
        pct_base, mult_base = compute_fuel_factor(1.60)
        self.assertAlmostEqual(pct_base, 0.0, places=5)
        self.assertAlmostEqual(mult_base, 1.0, places=5)

        pct_high, mult_high = compute_fuel_factor(1.76)  # +10% diesel -> +3.2% BAF
        self.assertAlmostEqual(pct_high, 0.032, places=4)
        self.assertAlmostEqual(mult_high, 1.032, places=4)

        pct_clamped, _ = compute_fuel_factor(99.0)
        self.assertAlmostEqual(pct_clamped, (1.45 - 1.0) * 0.32, places=4)

    def test_co2_estimates(self):
        ftl = estimate_co2_kg(1000.0, 20000.0, "ftl")
        reefer = estimate_co2_kg(1000.0, 20000.0, "reefer")
        van = estimate_co2_kg(1000.0, 800.0, "express")
        ltl = estimate_co2_kg(1000.0, 2000.0, "ltl")
        self.assertGreater(reefer, ftl)
        self.assertLess(van, ftl)
        self.assertAlmostEqual(ltl, 124.0, places=1)

    @patch("bot.services.freight.fetch_all_diesel_prices_eur", new_callable=AsyncMock)
    @patch("bot.services.freight.get_eur_rates", new_callable=AsyncMock)
    async def test_quote_calculation_all_equipment_profiles(self, mock_fx, mock_diesel):
        mock_diesel.return_value = {"PL": 1.60, "DE": 1.76}
        mock_fx.return_value = {"EUR": 1.0, "USD": 1.10, "PLN": 4.30}

        q_ftl = await calculate_freight_quote(
            origin="Krakow", destination="Berlin",
            origin_country="Poland", origin_iso2="PL",
            dest_country="Germany", dest_iso2="DE",
            distance_km=600.0, weight_kg=18000.0,
            equipment="ftl", user_currency="PLN",
        )
        self.assertAlmostEqual(q_ftl.fuel_surcharge_eur, 0.0, places=2)
        self.assertEqual(q_ftl.equipment_surcharge_eur, 0.0)
        self.assertAlmostEqual(q_ftl.total_usd, round(q_ftl.total_eur * 1.10, 2), places=1)
        self.assertAlmostEqual(q_ftl.total_user_currency, round(q_ftl.total_eur * 4.30, 2), places=1)
        self.assertFalse(q_ftl.weight_exceeds_limit)

        q_reefer = await calculate_freight_quote(
            origin="Krakow", destination="Berlin",
            origin_country="Poland", origin_iso2="PL",
            dest_country="Germany", dest_iso2="DE",
            distance_km=600.0, weight_kg=18000.0,
            equipment="reefer", user_currency="EUR",
        )
        self.assertGreater(q_reefer.equipment_surcharge_eur, 0)
        self.assertAlmostEqual(q_reefer.total_eur, round(q_ftl.total_eur * 1.24, 2), places=1)

        q_van_over = await calculate_freight_quote(
            origin="Krakow", destination="Berlin",
            origin_country="Poland", origin_iso2="PL",
            dest_country="Germany", dest_iso2="DE",
            distance_km=600.0, weight_kg=5000.0,
            equipment="express", user_currency="EUR",
        )
        self.assertTrue(q_van_over.weight_exceeds_limit)

        q_ltl_min = await calculate_freight_quote(
            origin="Krakow", destination="Katowice",
            origin_country="Poland", origin_iso2="PL",
            dest_country="Poland", dest_iso2="PL",
            distance_km=80.0, weight_kg=50.0,
            equipment="ltl", user_currency="EUR",
        )
        self.assertGreaterEqual(q_ltl_min.base_freight_eur, 55.0)

        # Ensure formatting escapes HTML safely across languages
        q_xss = await calculate_freight_quote(
            origin="<script>alert(1)</script>", destination="Berlin",
            origin_country="Poland", origin_iso2="PL",
            dest_country="Germany", dest_iso2="DE",
            distance_km=600.0, weight_kg=1200.0,
            equipment="ftl", user_currency="PLN",
        )
        for lang in ("en", "ru", "uk", "pl"):
            card = format_quote_card(q_xss, lang)
            offer = format_commercial_offer(q_xss, lang)
            self.assertNotIn("<script>", card)
            self.assertIn("&lt;script&gt;", card)
            self.assertNotIn("<script>", offer)

    def test_parse_weight_kg(self):
        self.assertEqual(parse_weight_kg("1200"), 1200.0)
        self.assertEqual(parse_weight_kg("1 500,5 kg"), 1500.5)
        self.assertEqual(parse_weight_kg("24000 кг"), 24000.0)
        self.assertIsNone(parse_weight_kg("-10"))
        self.assertIsNone(parse_weight_kg("0"))
        self.assertIsNone(parse_weight_kg("abc"))


class TestIncotermsAndI18n(unittest.TestCase):
    def test_all_11_incoterms_complete(self):
        self.assertEqual(len(INCOTERMS_2020), 11)
        self.assertTrue(INCOTERMS_2020["CIP"].insurance_req)
        self.assertTrue(INCOTERMS_2020["CIF"].insurance_req)
        self.assertEqual(INCOTERMS_2020["DDP"].import_customs, "seller")
        self.assertEqual(len(responsibility_bar(6)), 10)

        for code in INCOTERMS_2020:
            for lang in ("en", "ru", "uk", "pl", "de"):
                card = format_incoterm_card(code, lang)
                self.assertIsNotNone(card)
                self.assertIn(code, card)

    def test_i18n_fallback_and_market_table(self):
        en_keys = set(TEXTS["en"].keys())
        for lang in SUPPORTED_LANGUAGES:
            for key in en_keys:
                self.assertTrue(bool(tr(lang, key)))

        table = format_market_table({"PL": 1.48, "DE": 1.65})
        for iso2 in COUNTRY_TARIFFS:
            self.assertIn(iso2, table)
        self.assertIn("€1.48/L", table)

    def test_main_menu_button_everywhere(self):
        for lang in SUPPORTED_LANGUAGES:
            self.assertIn(tr(lang, "btn_main_menu"), ALL_MENU_BUTTON_TEXTS)

        reply_kb = main_menu_keyboard("ru")
        self.assertTrue(reply_kb.is_persistent)
        reply_texts = [btn.text for row in reply_kb.keyboard for btn in row]
        self.assertIn("🏠 Главное меню", reply_texts)

        sample_quote = [{"id": 1, "origin": "A", "destination": "B", "equipment": "ftl", "rate_eur": 500.0}]
        inline_kbs = [
            main_menu_inline_keyboard("ru"),
            cancel_inline_keyboard("ru"),
            equipment_keyboard("ru"),
            quote_actions_keyboard("ru", 1),
            cargo_mode_keyboard("ru"),
            cargo_result_keyboard("ru"),
            settings_keyboard("ru", "EUR"),
            base_currency_keyboard("ru"),
            rates_action_keyboard("ru", "EUR"),
            incoterms_keyboard("ru"),
            incoterm_detail_keyboard("ru"),
            history_list_keyboard(sample_quote, "ru"),
            history_item_keyboard("ru", 1, False),
        ]
        for kb in inline_kbs:
            callbacks = [btn.callback_data for row in kb.inline_keyboard for btn in row]
            self.assertIn("go_main_menu", callbacks)


class TestSQLiteStorage(unittest.IsolatedAsyncioTestCase):
    async def test_prefs_quotes_and_fx_trends(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db = Storage(os.path.join(tmpdir, "test.db"))

            # Auto-detect language & currency on first visit
            p_pl = db.get_user_prefs(101, "pl-PL")
            self.assertEqual(p_pl, {"lang": "pl", "currency": "PLN"})
            p_uk = db.get_user_prefs(102, "uk")
            self.assertEqual(p_uk, {"lang": "uk", "currency": "UAH"})

            updated = db.set_user_prefs(101, lang="en", currency="EUR")
            self.assertEqual(updated, {"lang": "en", "currency": "EUR"})
            self.assertEqual(db.get_user_prefs(101), {"lang": "en", "currency": "EUR"})

            # Quotes CRUD & saved priority ordering
            q1 = db.add_quote(
                user_id=101, quote_ref="LA-260101-AAAA",
                origin="Krakow", destination="Berlin",
                origin_country="Poland", origin_iso2="PL",
                dest_country="Germany", dest_iso2="DE",
                distance_km=600, weight_kg=12000, equipment="ftl",
                rate_eur=820.0, rate_usd=885.6,
            )
            q2 = db.add_quote(
                user_id=101, quote_ref="LA-260101-BBBB",
                origin="Warsaw", destination="Milan",
                origin_country="Poland", origin_iso2="PL",
                dest_country="Italy", dest_iso2="IT",
                distance_km=1400, weight_kg=18000, equipment="reefer",
                rate_eur=2400.0, rate_usd=2592.0,
            )
            self.assertTrue(db.toggle_saved_quote(101, q1))
            listed = db.list_quotes(101)
            self.assertEqual(listed[0]["id"], q1)  # Saved lane floats to top
            self.assertEqual(listed[1]["id"], q2)

            self.assertTrue(db.update_quote(101, q1, "LA-260101-CCCC", "adr", 1050.0, 1134.0))
            fetched = db.get_quote(101, q1)
            self.assertEqual(fetched["equipment"], "adr")
            self.assertEqual(fetched["rate_eur"], 1050.0)

            self.assertTrue(db.delete_quote(101, q2))
            self.assertIsNone(db.get_quote(101, q2))

            # FX trend calculation across two days
            trend_day1 = await db.update_and_diff_fx("EUR", "2026-12-18", {"USD": 1.00, "PLN": 4.00})
            self.assertEqual(trend_day1, {})
            trend_day2 = await db.update_and_diff_fx("EUR", "2026-12-19", {"USD": 1.05, "PLN": 3.90})
            self.assertAlmostEqual(trend_day2["USD"], 5.0, places=3)
            self.assertAlmostEqual(trend_day2["PLN"], -2.5, places=3)


class TestWebhookHealthApp(unittest.IsolatedAsyncioTestCase):
    async def test_health_and_root_endpoints(self):
        fake_token = "123456789:AABBCCDDEEFFGGHHIIJJKKLLMMNNOOPPQQ"
        bot = create_bot(fake_token)
        dp = create_dispatcher()
        secret = build_webhook_secret(fake_token)
        app = create_webhook_app(bot, dp, "https://example.onrender.com", "/webhook", secret)
        # Skip real Telegram set_webhook call during offline smoke test
        app.on_startup.clear()

        async with TestClient(TestServer(app)) as client:
            resp = await client.get("/health")
            self.assertEqual(resp.status, 200)
            payload = await resp.json()
            self.assertEqual(payload["status"], "ok")
            self.assertEqual(payload["version"], "2.0")

            head_resp = await client.head("/health")
            self.assertEqual(head_resp.status, 200)

            root_resp = await client.get("/")
            self.assertEqual(root_resp.status, 200)

        await bot.session.close()


if __name__ == "__main__":
    unittest.main()
