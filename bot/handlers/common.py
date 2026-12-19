"""Common handlers: /start, /help, /settings (language & currency), cancel action, shared helpers."""

import html

from aiogram import F, Router, types
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext

from bot.config import QUOTE_CURRENCIES, SUPPORTED_LANGUAGES
from bot.i18n import LANG_NAMES, all_button_texts, tr
from bot.keyboards import main_menu_inline_keyboard, main_menu_keyboard, settings_keyboard
from bot.storage import storage

router = Router(name="common")


def get_prefs(user: types.User | None) -> dict[str, str]:
    if not user:
        return {"lang": "en", "currency": "EUR"}
    return storage.get_user_prefs(user.id, getattr(user, "language_code", None))


async def safe_edit_text(
    message: types.Message | None,
    text: str,
    reply_markup: types.InlineKeyboardMarkup | None = None,
) -> None:
    if not message:
        return
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc).lower():
            return
        await message.answer(text, reply_markup=reply_markup)


async def safe_edit_markup(
    message: types.Message | None,
    reply_markup: types.InlineKeyboardMarkup | None = None,
) -> None:
    if not message:
        return
    try:
        await message.edit_reply_markup(reply_markup=reply_markup)
    except TelegramBadRequest:
        pass


@router.message(CommandStart())
@router.message(F.text.in_(all_button_texts("btn_main_menu")))
async def cmd_start(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]
    first_name = html.escape((message.from_user.first_name if message.from_user else "") or "there")
    await message.answer(
        tr(lang, "start").format(name=first_name),
        reply_markup=main_menu_keyboard(lang),
    )


@router.callback_query(F.data == "go_main_menu")
async def cb_go_main_menu(callback: types.CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    first_name = html.escape((callback.from_user.first_name if callback.from_user else "") or "there")
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            tr(lang, "start").format(name=first_name),
            reply_markup=main_menu_keyboard(lang),
        )


@router.message(Command("help"))
@router.message(F.text.in_(all_button_texts("btn_help")))
async def cmd_help(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]
    await message.answer(tr(lang, "help_msg"), reply_markup=main_menu_inline_keyboard(lang))


@router.message(Command("settings", "language"))
@router.message(F.text.in_(all_button_texts("btn_settings")))
async def cmd_settings(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]
    currency = prefs["currency"]
    await message.answer(
        tr(lang, "settings_title").format(
            lang_name=LANG_NAMES.get(lang, lang.upper()),
            currency=currency,
        ),
        reply_markup=settings_keyboard(lang, currency),
    )


@router.callback_query(F.data.startswith("setlang_"))
async def cb_set_language(callback: types.CallbackQuery) -> None:
    lang = callback.data.split("_", 1)[1]
    if lang not in SUPPORTED_LANGUAGES:
        await callback.answer()
        return

    prefs = storage.set_user_prefs(callback.from_user.id, lang=lang)
    currency = prefs["currency"]
    await callback.answer(tr(lang, "lang_set"))

    await safe_edit_text(
        callback.message,
        tr(lang, "settings_title").format(
            lang_name=LANG_NAMES.get(lang, lang.upper()),
            currency=currency,
        ),
        reply_markup=settings_keyboard(lang, currency),
    )
    if callback.message:
        await callback.message.answer(
            tr(lang, "lang_set"),
            reply_markup=main_menu_keyboard(lang),
        )


@router.callback_query(F.data.startswith("setcur_"))
async def cb_set_currency(callback: types.CallbackQuery) -> None:
    currency = callback.data.split("_", 1)[1].upper()
    if currency not in QUOTE_CURRENCIES:
        await callback.answer()
        return

    prefs = storage.set_user_prefs(callback.from_user.id, currency=currency)
    lang = prefs["lang"]
    await callback.answer(tr(lang, "currency_set").format(currency=currency))

    await safe_edit_text(
        callback.message,
        tr(lang, "settings_title").format(
            lang_name=LANG_NAMES.get(lang, lang.upper()),
            currency=currency,
        ),
        reply_markup=settings_keyboard(lang, currency),
    )


@router.callback_query(F.data == "action_cancel")
async def cb_cancel(callback: types.CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    await callback.answer()
    await safe_edit_text(
        callback.message,
        tr(lang, "cancelled"),
        reply_markup=main_menu_inline_keyboard(lang),
    )
