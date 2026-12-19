"""Route & Freight Quote workflow: OSRM routing, equipment profiles, BAF, EC 561/2006, CO2 & client offers."""

import html
import re

from aiogram import F, Router, types
from aiogram.enums import ChatAction
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from bot.config import EQUIPMENT_PROFILES
from bot.handlers.common import get_prefs, safe_edit_markup, safe_edit_text
from bot.i18n import ALL_MENU_BUTTON_TEXTS, all_button_texts, tr
from bot.keyboards import cancel_inline_keyboard, equipment_keyboard, quote_actions_keyboard
from bot.services.freight import FreightQuote, calculate_freight_quote
from bot.services.routing import parse_route_input, resolve_route
from bot.storage import storage

router = Router(name="route")


class RouteStates(StatesGroup):
    waiting_for_route = State()
    waiting_for_weight = State()


def parse_weight_kg(raw: str) -> float | None:
    cleaned = (raw or "").strip().lower()
    cleaned = re.sub(r"\s*(kg|кг)\s*$", "", cleaned)
    cleaned = cleaned.replace(" ", "").replace(",", ".")
    try:
        value = float(cleaned)
    except ValueError:
        return None
    if value <= 0 or value > 100_000:
        return None
    return value


def format_quote_card(quote: FreightQuote, lang: str) -> str:
    origin_esc = html.escape(quote.origin)
    dest_esc = html.escape(quote.destination)
    o_cc = html.escape(quote.origin_iso2 or quote.origin_country)
    d_cc = html.escape(quote.dest_iso2 or quote.dest_country)
    approx = tr(lang, "quote_approx_tag") if quote.approx_distance else ""
    eq_label = tr(lang, f"eq_short_{quote.equipment}")

    lines = [
        tr(lang, "quote_header").format(ref=quote.quote_ref),
        "",
        tr(lang, "quote_lane").format(origin=origin_esc, o_cc=o_cc, destination=dest_esc, d_cc=d_cc),
        tr(lang, "quote_dist").format(distance=quote.distance_km, approx=approx).rstrip(),
        tr(lang, "quote_cargo").format(weight=quote.weight_kg, eq_label=eq_label),
    ]

    if quote.transit.ec561_applied:
        lines.append(
            tr(lang, "quote_transit_ec").format(
                total_h=quote.transit.total_hours,
                days=quote.transit.transit_days,
                drive_h=quote.transit.driving_hours,
                rests=quote.transit.daily_rests_count,
            )
        )
    else:
        lines.append(
            tr(lang, "quote_transit_van").format(
                total_h=quote.transit.total_hours,
                days=quote.transit.transit_days,
                drive_h=quote.transit.driving_hours,
            )
        )

    lines.append("")
    lines.append(tr(lang, "quote_breakdown"))
    lines.append(tr(lang, "quote_base").format(base=quote.base_freight_eur))
    if quote.equipment_surcharge_eur > 0:
        lines.append(tr(lang, "quote_eq_sur").format(sur=quote.equipment_surcharge_eur))
    if quote.diesel_eur_per_l is not None:
        baf_sign = "+" if quote.fuel_surcharge_eur >= 0 else "-"
        lines.append(
            tr(lang, "quote_baf").format(
                diesel=quote.diesel_eur_per_l,
                baf_sign=baf_sign,
                baf_abs=abs(quote.fuel_surcharge_eur),
            )
        )

    lines.append("")
    lines.append(
        tr(lang, "quote_total").format(
            eur=quote.total_eur,
            per_km=quote.effective_eur_per_km,
        )
    )

    extra_cur = ""
    if quote.user_currency not in ("EUR", "USD"):
        extra_cur = f" · <b>{quote.total_user_currency:,.2f} {quote.user_currency}</b>"
    lines.append(tr(lang, "quote_fx_line").format(usd=quote.total_usd, extra_cur=extra_cur))
    lines.append(tr(lang, "quote_co2").format(co2=quote.co2_kg))

    if quote.weight_exceeds_limit:
        lines.append("")
        lines.append(
            tr(lang, "quote_weight_warn").format(
                weight=quote.weight_kg,
                max_kg=quote.max_weight_kg,
            )
        )

    return "\n".join(lines)


def format_commercial_offer(quote: FreightQuote, lang: str) -> str:
    origin_esc = html.escape(quote.origin)
    dest_esc = html.escape(quote.destination)
    o_cc = html.escape(quote.origin_iso2 or quote.origin_country)
    d_cc = html.escape(quote.dest_iso2 or quote.dest_country)
    eq_label = tr(lang, f"eq_short_{quote.equipment}")
    extra_cur = (
        f" · <b>{quote.total_user_currency:,.2f} {quote.user_currency}</b>"
        if quote.user_currency not in ("EUR", "USD")
        else ""
    )

    transit_line = (
        tr(lang, "quote_transit_ec").format(
            total_h=quote.transit.total_hours,
            days=quote.transit.transit_days,
            drive_h=quote.transit.driving_hours,
            rests=quote.transit.daily_rests_count,
        )
        if quote.transit.ec561_applied
        else tr(lang, "quote_transit_van").format(
            total_h=quote.transit.total_hours,
            days=quote.transit.transit_days,
            drive_h=quote.transit.driving_hours,
        )
    )

    return "\n".join(
        [
            tr(lang, "client_offer_title"),
            f"<code>Ref: #{quote.quote_ref}</code>",
            "",
            tr(lang, "quote_lane").format(origin=origin_esc, o_cc=o_cc, destination=dest_esc, d_cc=d_cc),
            tr(lang, "quote_dist").format(distance=quote.distance_km, approx="").rstrip(),
            tr(lang, "quote_cargo").format(weight=quote.weight_kg, eq_label=eq_label),
            transit_line,
            "",
            tr(lang, "quote_total").format(eur=quote.total_eur, per_km=quote.effective_eur_per_km),
            tr(lang, "quote_fx_line").format(usd=quote.total_usd, extra_cur=extra_cur),
            tr(lang, "quote_co2").format(co2=quote.co2_kg),
            "",
            tr(lang, "client_offer_footer"),
        ]
    )


@router.message(Command("route"))
@router.message(F.text.in_(all_button_texts("btn_calc")))
async def start_route_calc(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]
    await state.set_state(RouteStates.waiting_for_route)
    await message.answer(tr(lang, "calc_msg"), reply_markup=cancel_inline_keyboard(lang))


@router.callback_query(F.data == "qnew")
async def cb_new_route(callback: types.CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    await state.set_state(RouteStates.waiting_for_route)
    await callback.answer()
    if callback.message:
        await callback.message.answer(tr(lang, "calc_msg"), reply_markup=cancel_inline_keyboard(lang))


@router.message(
    RouteStates.waiting_for_route,
    F.text,
    ~F.text.in_(ALL_MENU_BUTTON_TEXTS),
    ~F.text.startswith("/"),
)
async def process_route_input(message: types.Message, state: FSMContext) -> None:
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]

    parsed = parse_route_input(message.text or "")
    if not parsed:
        await message.answer(tr(lang, "calc_bad_format"), reply_markup=cancel_inline_keyboard(lang))
        return

    origin_text, dest_text = parsed
    await message.bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    status_msg = await message.answer(tr(lang, "calc_working"))

    geometry = await resolve_route(origin_text, dest_text)
    if not geometry:
        await safe_edit_text(
            status_msg,
            tr(lang, "calc_not_found"),
            reply_markup=cancel_inline_keyboard(lang),
        )
        return

    data = await state.get_data()
    prefilled_weight = data.get("prefilled_weight")

    await state.update_data(
        origin=geometry.origin.display_name,
        destination=geometry.destination.display_name,
        origin_country=geometry.origin.country,
        origin_iso2=geometry.origin.country_code,
        dest_country=geometry.destination.country,
        dest_iso2=geometry.destination.country_code,
        distance_km=geometry.distance_km,
        approx_distance=geometry.approx,
    )

    origin_esc = html.escape(geometry.origin.display_name)
    dest_esc = html.escape(geometry.destination.display_name)

    if prefilled_weight:
        weight = float(prefilled_weight)
        await state.update_data(weight_kg=weight, prefilled_weight=None)
        await state.set_state(None)
        await safe_edit_text(
            status_msg,
            tr(lang, "calc_ask_type").format(origin=origin_esc, destination=dest_esc, weight=weight),
            reply_markup=equipment_keyboard(lang, prefix="eq"),
        )
        return

    await state.set_state(RouteStates.waiting_for_weight)
    await safe_edit_text(
        status_msg,
        tr(lang, "calc_ask_weight").format(
            origin=origin_esc,
            destination=dest_esc,
            distance=geometry.distance_km,
        ),
        reply_markup=cancel_inline_keyboard(lang),
    )


@router.message(
    RouteStates.waiting_for_weight,
    F.text,
    ~F.text.in_(ALL_MENU_BUTTON_TEXTS),
    ~F.text.startswith("/"),
)
async def process_weight_input(message: types.Message, state: FSMContext) -> None:
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]

    weight = parse_weight_kg(message.text or "")
    if weight is None:
        await message.answer(tr(lang, "calc_weight_bad_format"), reply_markup=cancel_inline_keyboard(lang))
        return

    data = await state.get_data()
    if not data.get("distance_km"):
        await state.clear()
        await message.answer(tr(lang, "session_expired"))
        return

    await state.update_data(weight_kg=weight)
    await state.set_state(None)
    await message.answer(
        tr(lang, "calc_ask_type").format(
            origin=html.escape(data["origin"]),
            destination=html.escape(data["destination"]),
            weight=weight,
        ),
        reply_markup=equipment_keyboard(lang, prefix="eq"),
    )


@router.callback_query(F.data.startswith("eq_"))
async def cb_select_equipment(callback: types.CallbackQuery, state: FSMContext) -> None:
    eq = callback.data.split("_", 1)[1]
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]

    if eq not in EQUIPMENT_PROFILES:
        await callback.answer()
        return

    data = await state.get_data()
    if not data.get("distance_km") or not data.get("weight_kg"):
        await callback.answer(tr(lang, "session_expired"), show_alert=True)
        return

    await callback.answer()
    quote = await calculate_freight_quote(
        origin=data["origin"],
        destination=data["destination"],
        origin_country=data.get("origin_country", "default"),
        origin_iso2=data.get("origin_iso2", ""),
        dest_country=data.get("dest_country", "default"),
        dest_iso2=data.get("dest_iso2", ""),
        distance_km=float(data["distance_km"]),
        weight_kg=float(data["weight_kg"]),
        equipment=eq,
        user_currency=prefs["currency"],
        approx_distance=bool(data.get("approx_distance", False)),
    )

    quote_id = storage.add_quote(
        user_id=callback.from_user.id,
        quote_ref=quote.quote_ref,
        origin=quote.origin,
        destination=quote.destination,
        origin_country=quote.origin_country,
        origin_iso2=quote.origin_iso2,
        dest_country=quote.dest_country,
        dest_iso2=quote.dest_iso2,
        distance_km=quote.distance_km,
        approx_distance=quote.approx_distance,
        weight_kg=quote.weight_kg,
        equipment=quote.equipment,
        rate_eur=quote.total_eur,
        rate_usd=quote.total_usd,
    )
    await state.clear()

    await safe_edit_text(
        callback.message,
        format_quote_card(quote, lang),
        reply_markup=quote_actions_keyboard(lang, quote_id, is_saved=False),
    )


@router.callback_query(F.data.startswith("qswitch_"))
async def cb_switch_equipment_menu(callback: types.CallbackQuery) -> None:
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    try:
        quote_id = int(callback.data.split("_", 1)[1])
    except ValueError:
        await callback.answer()
        return

    row = storage.get_quote(callback.from_user.id, quote_id)
    if not row:
        await callback.answer(tr(lang, "session_expired"), show_alert=True)
        return

    await callback.answer()
    await safe_edit_text(
        callback.message,
        tr(lang, "calc_ask_type").format(
            origin=html.escape(row["origin"]),
            destination=html.escape(row["destination"]),
            weight=row["weight_kg"],
        ),
        reply_markup=equipment_keyboard(lang, prefix=f"qeq:{quote_id}"),
    )


@router.callback_query(F.data.startswith("qeq:"))
async def cb_switch_equipment_apply(callback: types.CallbackQuery) -> None:
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    try:
        payload = callback.data.split(":", 1)[1]
        quote_id_str, eq = payload.rsplit("_", 1)
        quote_id = int(quote_id_str)
    except ValueError:
        await callback.answer()
        return

    if eq not in EQUIPMENT_PROFILES:
        await callback.answer()
        return

    row = storage.get_quote(callback.from_user.id, quote_id)
    if not row:
        await callback.answer(tr(lang, "session_expired"), show_alert=True)
        return

    await callback.answer()
    quote = await calculate_freight_quote(
        origin=row["origin"],
        destination=row["destination"],
        origin_country=row["origin_country"],
        origin_iso2=row["origin_iso2"],
        dest_country=row.get("dest_country", ""),
        dest_iso2=row.get("dest_iso2", ""),
        distance_km=float(row["distance_km"]),
        weight_kg=float(row["weight_kg"]),
        equipment=eq,
        user_currency=prefs["currency"],
        approx_distance=bool(row.get("approx_distance", 0)),
    )

    storage.update_quote(
        user_id=callback.from_user.id,
        quote_id=quote_id,
        quote_ref=quote.quote_ref,
        equipment=quote.equipment,
        rate_eur=quote.total_eur,
        rate_usd=quote.total_usd,
    )

    await safe_edit_text(
        callback.message,
        format_quote_card(quote, lang),
        reply_markup=quote_actions_keyboard(lang, quote_id, is_saved=bool(row["is_saved"])),
    )


@router.callback_query(F.data.startswith("qoffer_"))
async def cb_client_offer(callback: types.CallbackQuery) -> None:
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    try:
        quote_id = int(callback.data.split("_", 1)[1])
    except ValueError:
        await callback.answer()
        return

    row = storage.get_quote(callback.from_user.id, quote_id)
    if not row:
        await callback.answer(tr(lang, "session_expired"), show_alert=True)
        return

    await callback.answer()
    quote = await calculate_freight_quote(
        origin=row["origin"],
        destination=row["destination"],
        origin_country=row["origin_country"],
        origin_iso2=row["origin_iso2"],
        dest_country=row.get("dest_country", ""),
        dest_iso2=row.get("dest_iso2", ""),
        distance_km=float(row["distance_km"]),
        weight_kg=float(row["weight_kg"]),
        equipment=row["equipment"],
        user_currency=prefs["currency"],
        approx_distance=bool(row.get("approx_distance", 0)),
    )
    if callback.message:
        await callback.message.answer(format_commercial_offer(quote, lang))


@router.callback_query(F.data.startswith("qsave_"))
async def cb_toggle_save_quote(callback: types.CallbackQuery) -> None:
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    try:
        quote_id = int(callback.data.split("_", 1)[1])
    except ValueError:
        await callback.answer()
        return

    new_state = storage.toggle_saved_quote(callback.from_user.id, quote_id)
    if new_state is None:
        await callback.answer(tr(lang, "session_expired"), show_alert=True)
        return

    toast = tr(lang, "quote_saved_toast") if new_state else tr(lang, "quote_unsaved_toast")
    await callback.answer(toast)
    await safe_edit_markup(callback.message, quote_actions_keyboard(lang, quote_id, is_saved=new_state))
