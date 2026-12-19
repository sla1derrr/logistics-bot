"""Saved lanes & quote history handlers with 1-tap live re-quoting."""

import html

from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from bot.handlers.common import get_prefs, safe_edit_markup, safe_edit_text
from bot.handlers.route import format_quote_card
from bot.i18n import all_button_texts, tr
from bot.keyboards import (
    history_item_keyboard,
    history_list_keyboard,
    main_menu_inline_keyboard,
    quote_actions_keyboard,
)
from bot.services.freight import calculate_freight_quote
from bot.storage import storage

router = Router(name="history")


def build_history_view(user_id: int, lang: str) -> tuple[str, types.InlineKeyboardMarkup]:
    quotes = storage.list_quotes(user_id, limit=8)
    if not quotes:
        return tr(lang, "history_empty"), main_menu_inline_keyboard(lang)
    return tr(lang, "history_title"), history_list_keyboard(quotes, lang)


def format_saved_summary(row: dict, lang: str) -> str:
    origin_esc = html.escape(row["origin"])
    dest_esc = html.escape(row["destination"])
    o_cc = html.escape(row.get("origin_iso2") or row.get("origin_country") or "EU")
    d_cc = html.escape(row.get("dest_iso2") or row.get("dest_country") or "EU")
    eq_label = tr(lang, f"eq_short_{row['equipment']}")
    per_km = float(row["rate_eur"]) / max(float(row["distance_km"]), 1.0)
    created_day = (row.get("created_at") or "")[:10]

    lines = [
        tr(lang, "quote_header").format(ref=row["quote_ref"]) + (f" · <i>{created_day}</i>" if created_day else ""),
        "",
        tr(lang, "quote_lane").format(origin=origin_esc, o_cc=o_cc, destination=dest_esc, d_cc=d_cc),
        tr(lang, "quote_dist").format(distance=float(row["distance_km"]), approx="").rstrip(),
        tr(lang, "quote_cargo").format(weight=float(row["weight_kg"]), eq_label=eq_label),
        "",
        tr(lang, "quote_total").format(eur=float(row["rate_eur"]), per_km=per_km),
        tr(lang, "quote_fx_line").format(usd=float(row["rate_usd"]), extra_cur=""),
    ]
    return "\n".join(lines)


@router.message(Command("history"))
@router.message(F.text.in_(all_button_texts("btn_history")))
async def cmd_history(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(message.from_user)
    text, kb = build_history_view(message.from_user.id, prefs["lang"])
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data == "hlist")
async def cb_history_list(callback: types.CallbackQuery) -> None:
    prefs = get_prefs(callback.from_user)
    text, kb = build_history_view(callback.from_user.id, prefs["lang"])
    await callback.answer()
    await safe_edit_text(callback.message, text, reply_markup=kb)


@router.callback_query(F.data.startswith("hview_"))
async def cb_history_view(callback: types.CallbackQuery) -> None:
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
        format_saved_summary(row, lang),
        reply_markup=history_item_keyboard(lang, quote_id, is_saved=bool(row["is_saved"])),
    )


@router.callback_query(F.data.startswith("hsave_"))
async def cb_history_toggle_save(callback: types.CallbackQuery) -> None:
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
    await safe_edit_markup(callback.message, history_item_keyboard(lang, quote_id, is_saved=new_state))


@router.callback_query(F.data.startswith("hrequote_"))
async def cb_history_requote(callback: types.CallbackQuery) -> None:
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


@router.callback_query(F.data.startswith("hdel_"))
async def cb_history_delete(callback: types.CallbackQuery) -> None:
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    try:
        quote_id = int(callback.data.split("_", 1)[1])
    except ValueError:
        await callback.answer()
        return

    storage.delete_quote(callback.from_user.id, quote_id)
    await callback.answer(tr(lang, "quote_deleted"))
    text, kb = build_history_view(callback.from_user.id, lang)
    await safe_edit_text(callback.message, text, reply_markup=kb)
