"""Reply and inline keyboards for Logistic Assistant."""

from aiogram import types

from bot.config import QUOTE_CURRENCIES, SUPPORTED_CURRENCIES
from bot.i18n import LANG_NAMES, tr
from bot.services.incoterms import INCOTERMS_ANY_MODE, INCOTERMS_SEA_MODE


def _main_menu_btn(lang: str) -> types.InlineKeyboardButton:
    return types.InlineKeyboardButton(text=tr(lang, "btn_main_menu"), callback_data="go_main_menu")


def main_menu_keyboard(lang: str) -> types.ReplyKeyboardMarkup:
    return types.ReplyKeyboardMarkup(
        keyboard=[
            [types.KeyboardButton(text=tr(lang, "btn_calc")), types.KeyboardButton(text=tr(lang, "btn_cargo"))],
            [types.KeyboardButton(text=tr(lang, "btn_rates")), types.KeyboardButton(text=tr(lang, "btn_market"))],
            [types.KeyboardButton(text=tr(lang, "btn_incoterms")), types.KeyboardButton(text=tr(lang, "btn_history"))],
            [types.KeyboardButton(text=tr(lang, "btn_settings")), types.KeyboardButton(text=tr(lang, "btn_help"))],
            [types.KeyboardButton(text=tr(lang, "btn_main_menu"))],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


def main_menu_inline_keyboard(lang: str) -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup(inline_keyboard=[[_main_menu_btn(lang)]])


def cancel_inline_keyboard(lang: str) -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup(
        inline_keyboard=[
            [
                types.InlineKeyboardButton(text=tr(lang, "btn_cancel"), callback_data="action_cancel"),
                _main_menu_btn(lang),
            ]
        ]
    )


def equipment_keyboard(lang: str, prefix: str = "eq") -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup(
        inline_keyboard=[
            [
                types.InlineKeyboardButton(text=tr(lang, "eq_ftl"), callback_data=f"{prefix}_ftl"),
                types.InlineKeyboardButton(text=tr(lang, "eq_ltl"), callback_data=f"{prefix}_ltl"),
            ],
            [
                types.InlineKeyboardButton(text=tr(lang, "eq_reefer"), callback_data=f"{prefix}_reefer"),
                types.InlineKeyboardButton(text=tr(lang, "eq_adr"), callback_data=f"{prefix}_adr"),
            ],
            [
                types.InlineKeyboardButton(text=tr(lang, "eq_express"), callback_data=f"{prefix}_express"),
            ],
            [
                types.InlineKeyboardButton(text=tr(lang, "btn_cancel"), callback_data="action_cancel"),
                _main_menu_btn(lang),
            ],
        ]
    )


def quote_actions_keyboard(lang: str, quote_id: int, is_saved: bool = False) -> types.InlineKeyboardMarkup:
    save_label = tr(lang, "btn_saved_quote") if is_saved else tr(lang, "btn_save_quote")
    return types.InlineKeyboardMarkup(
        inline_keyboard=[
            [
                types.InlineKeyboardButton(text=tr(lang, "btn_switch_eq"), callback_data=f"qswitch_{quote_id}"),
                types.InlineKeyboardButton(text=tr(lang, "btn_client_quote"), callback_data=f"qoffer_{quote_id}"),
            ],
            [
                types.InlineKeyboardButton(text=save_label, callback_data=f"qsave_{quote_id}"),
                types.InlineKeyboardButton(text=tr(lang, "btn_new_route"), callback_data="qnew"),
            ],
            [_main_menu_btn(lang)],
        ]
    )


def cargo_mode_keyboard(lang: str) -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup(
        inline_keyboard=[
            [types.InlineKeyboardButton(text=tr(lang, "btn_cargo_eur"), callback_data="cmode_eur")],
            [types.InlineKeyboardButton(text=tr(lang, "btn_cargo_custom"), callback_data="cmode_custom")],
            [
                types.InlineKeyboardButton(text=tr(lang, "btn_cancel"), callback_data="action_cancel"),
                _main_menu_btn(lang),
            ],
        ]
    )


def cargo_result_keyboard(lang: str) -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup(
        inline_keyboard=[
            [types.InlineKeyboardButton(text=tr(lang, "btn_route_from_cargo"), callback_data="cargo_to_route")],
            [types.InlineKeyboardButton(text=tr(lang, "btn_toggle_stack"), callback_data="cargo_toggle_stack")],
            [_main_menu_btn(lang)],
        ]
    )


def settings_keyboard(lang: str, current_currency: str) -> types.InlineKeyboardMarkup:
    lang_rows = [
        [
            types.InlineKeyboardButton(text=LANG_NAMES["en"], callback_data="setlang_en"),
            types.InlineKeyboardButton(text=LANG_NAMES["ru"], callback_data="setlang_ru"),
        ],
        [
            types.InlineKeyboardButton(text=LANG_NAMES["uk"], callback_data="setlang_uk"),
            types.InlineKeyboardButton(text=LANG_NAMES["pl"], callback_data="setlang_pl"),
        ],
        [
            types.InlineKeyboardButton(text=LANG_NAMES["de"], callback_data="setlang_de"),
            types.InlineKeyboardButton(text=LANG_NAMES["fr"], callback_data="setlang_fr"),
        ],
        [
            types.InlineKeyboardButton(text=LANG_NAMES["it"], callback_data="setlang_it"),
            types.InlineKeyboardButton(text=LANG_NAMES["es"], callback_data="setlang_es"),
        ],
    ]
    cur_row = [
        types.InlineKeyboardButton(
            text=f"✓ {cur}" if cur == current_currency else cur,
            callback_data=f"setcur_{cur}",
        )
        for cur in QUOTE_CURRENCIES
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=lang_rows + [cur_row, [_main_menu_btn(lang)]])


def base_currency_keyboard(lang: str = "en", callback_prefix: str = "rbase") -> types.InlineKeyboardMarkup:
    buttons = [
        types.InlineKeyboardButton(text=cur, callback_data=f"{callback_prefix}_{cur}")
        for cur in SUPPORTED_CURRENCIES
    ]
    rows = [buttons[i:i + 4] for i in range(0, len(buttons), 4)]
    rows.append([_main_menu_btn(lang)])
    return types.InlineKeyboardMarkup(inline_keyboard=rows)


def rates_action_keyboard(lang: str, base: str) -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup(
        inline_keyboard=[
            [types.InlineKeyboardButton(text=tr(lang, "rates_btn_convert"), callback_data=f"rconvert_{base}")],
            [types.InlineKeyboardButton(text=tr(lang, "rates_btn_change_base"), callback_data="rchangebase")],
            [_main_menu_btn(lang)],
        ]
    )


def incoterms_keyboard(lang: str = "en") -> types.InlineKeyboardMarkup:
    row1 = [types.InlineKeyboardButton(text=c, callback_data=f"inco_{c}") for c in INCOTERMS_ANY_MODE[:4]]
    row2 = [types.InlineKeyboardButton(text=c, callback_data=f"inco_{c}") for c in INCOTERMS_ANY_MODE[4:]]
    row3 = [types.InlineKeyboardButton(text=f"🚢 {c}", callback_data=f"inco_{c}") for c in INCOTERMS_SEA_MODE]
    return types.InlineKeyboardMarkup(inline_keyboard=[row1, row2, row3, [_main_menu_btn(lang)]])


def incoterm_detail_keyboard(lang: str) -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup(
        inline_keyboard=[
            [
                types.InlineKeyboardButton(text=tr(lang, "btn_inco_back"), callback_data="inco_list"),
                _main_menu_btn(lang),
            ]
        ]
    )


def history_list_keyboard(quotes: list[dict], lang: str = "en") -> types.InlineKeyboardMarkup:
    rows = []
    for q in quotes:
        star = "★ " if q.get("is_saved") else ""
        label = f"{star}{q['origin']} → {q['destination']} ({q['equipment'].upper()} · €{q['rate_eur']:.0f})"
        rows.append([types.InlineKeyboardButton(text=label[:60], callback_data=f"hview_{q['id']}")])
    rows.append([_main_menu_btn(lang)])
    return types.InlineKeyboardMarkup(inline_keyboard=rows)


def history_item_keyboard(lang: str, quote_id: int, is_saved: bool) -> types.InlineKeyboardMarkup:
    save_label = tr(lang, "btn_saved_quote") if is_saved else tr(lang, "btn_save_quote")
    return types.InlineKeyboardMarkup(
        inline_keyboard=[
            [
                types.InlineKeyboardButton(text=tr(lang, "btn_requote"), callback_data=f"hrequote_{quote_id}"),
                types.InlineKeyboardButton(text=save_label, callback_data=f"hsave_{quote_id}"),
            ],
            [
                types.InlineKeyboardButton(text=tr(lang, "btn_delete_quote"), callback_data=f"hdel_{quote_id}"),
                types.InlineKeyboardButton(text="◀️", callback_data="hlist"),
            ],
            [_main_menu_btn(lang)],
        ]
    )
