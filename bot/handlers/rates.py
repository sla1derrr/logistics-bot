"""Live FX exchange rates with daily SQLite trend diffs and interactive converter."""

from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from bot.config import SUPPORTED_CURRENCIES
from bot.handlers.common import get_prefs, safe_edit_text
from bot.i18n import ALL_MENU_BUTTON_TEXTS, all_button_texts, tr
from bot.keyboards import (
    base_currency_keyboard,
    cancel_inline_keyboard,
    main_menu_inline_keyboard,
    rates_action_keyboard,
)
from bot.services.rates import fetch_live_rates, format_rates_table, get_rates_with_trend

router = Router(name="rates")


class RatesStates(StatesGroup):
    waiting_for_amount = State()


@router.message(Command("rates"))
@router.message(F.text.in_(all_button_texts("btn_rates")))
async def cmd_rates(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]
    await message.answer(
        tr(lang, "rates_choose_base"),
        reply_markup=base_currency_keyboard(lang, "rbase"),
    )


@router.callback_query(F.data == "rchangebase")
async def cb_change_base(callback: types.CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    await callback.answer()
    await safe_edit_text(
        callback.message,
        tr(lang, "rates_choose_base"),
        reply_markup=base_currency_keyboard(lang, "rbase"),
    )


@router.callback_query(F.data.startswith("rbase_"))
async def cb_rates_base(callback: types.CallbackQuery, state: FSMContext) -> None:
    base = callback.data.split("_", 1)[1].upper()
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]

    if base not in SUPPORTED_CURRENCIES:
        await callback.answer()
        return

    await callback.answer()
    await safe_edit_text(callback.message, tr(lang, "rates_msg"))

    result = await get_rates_with_trend(base)
    if not result:
        await safe_edit_text(
            callback.message,
            tr(lang, "rates_error"),
            reply_markup=main_menu_inline_keyboard(lang),
        )
        return

    current, trend, today = result
    await state.update_data(base=base, rates=current)

    table = format_rates_table(current, trend)
    title = tr(lang, "rates_table_title").format(base=base, date=today)
    note = tr(lang, "rates_trend_note")
    await safe_edit_text(
        callback.message,
        f"{title}\n\n<pre>{table}</pre>\n\n{note}",
        reply_markup=rates_action_keyboard(lang, base),
    )


@router.callback_query(F.data.startswith("rconvert_"))
async def cb_rates_convert_start(callback: types.CallbackQuery, state: FSMContext) -> None:
    base = callback.data.split("_", 1)[1].upper()
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]

    await state.update_data(base=base)
    await state.set_state(RatesStates.waiting_for_amount)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            tr(lang, "convert_prompt").format(base=base),
            reply_markup=cancel_inline_keyboard(lang),
        )


@router.message(
    RatesStates.waiting_for_amount,
    F.text,
    ~F.text.in_(ALL_MENU_BUTTON_TEXTS),
    ~F.text.startswith("/"),
)
async def process_rates_convert(message: types.Message, state: FSMContext) -> None:
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]
    data = await state.get_data()
    base = data.get("base", prefs["currency"])
    rates = data.get("rates") or {}

    parts = (message.text or "").strip().split()
    if len(parts) != 2:
        await message.answer(tr(lang, "convert_bad_format"), reply_markup=cancel_inline_keyboard(lang))
        return

    amount_str, target = parts[0], parts[1].upper()
    try:
        amount = float(amount_str.replace(",", "."))
        if amount < 0:
            raise ValueError("negative")
    except ValueError:
        await message.answer(tr(lang, "convert_bad_format"), reply_markup=cancel_inline_keyboard(lang))
        return

    if target != base and target in SUPPORTED_CURRENCIES and target not in rates:
        live_rates = await fetch_live_rates(base)
        if live_rates:
            rates = {c: live_rates[c] for c in SUPPORTED_CURRENCIES if c in live_rates and c != base}
            await state.update_data(rates=rates)

    if target == base:
        converted = amount
    elif target in rates and rates[target]:
        converted = amount / rates[target]
    else:
        await message.answer(
            tr(lang, "convert_unknown_currency").format(currencies=", ".join(SUPPORTED_CURRENCIES)),
            reply_markup=cancel_inline_keyboard(lang),
        )
        return

    await state.set_state(None)
    await message.answer(
        tr(lang, "convert_result").format(
            amount=amount,
            from_cur=target,
            converted=converted,
            to_cur=base,
        ),
        reply_markup=rates_action_keyboard(lang, base),
    )
