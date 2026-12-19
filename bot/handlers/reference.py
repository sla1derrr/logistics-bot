"""Reference tools: European market tariffs + live diesel monitor, and interactive Incoterms 2020 guide."""

from aiogram import F, Router, types
from aiogram.enums import ChatAction
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from bot.config import COUNTRY_TARIFFS
from bot.handlers.common import get_prefs, safe_edit_text
from bot.i18n import all_button_texts, tr
from bot.keyboards import incoterm_detail_keyboard, incoterms_keyboard, main_menu_inline_keyboard
from bot.services.freight import fetch_all_diesel_prices_eur
from bot.services.incoterms import INCOTERMS_2020, responsibility_bar

router = Router(name="reference")


def format_market_table(diesel_map: dict[str, float]) -> str:
    rows = ["CC   FTL/km   LTL/kg·km  Diesel"]
    rows.append("-------------------------------")
    for iso2, (ftl, ltl, _flag, _name) in COUNTRY_TARIFFS.items():
        diesel = diesel_map.get(iso2)
        diesel_str = f"€{diesel:.2f}/L" if diesel is not None else "   —"
        rows.append(f"{iso2:<4} €{ftl:>4.2f}   €{ltl:.4f}   {diesel_str}")
    return "\n".join(rows)


def format_incoterm_card(code: str, lang: str) -> str | None:
    rule = INCOTERMS_2020.get(code.upper())
    if not rule:
        return None

    loc = lang if lang in ("ru", "uk", "pl") else "en"
    risk_text = getattr(rule, f"risk_{loc}")
    summary_text = getattr(rule, f"summary_{loc}")

    mode_text = tr(lang, "inco_mode_any" if rule.mode == "any" else "inco_mode_sea")
    seller_lbl = tr(lang, "inco_seller")
    buyer_lbl = tr(lang, "inco_buyer")

    freight_payer = seller_lbl if rule.freight_payer == "seller" else buyer_lbl
    export_c = seller_lbl if rule.export_customs == "seller" else buyer_lbl
    import_c = seller_lbl if rule.import_customs == "seller" else buyer_lbl
    insurance = tr(lang, "inco_required" if rule.insurance_req else "inco_optional")

    seller_pct = rule.seller_share * 10
    buyer_pct = 100 - seller_pct

    return tr(lang, "inco_card").format(
        code=rule.code,
        name=rule.name,
        mode_text=mode_text,
        bar=responsibility_bar(rule.seller_share),
        seller_lbl=seller_lbl,
        seller_pct=seller_pct,
        buyer_lbl=buyer_lbl,
        buyer_pct=buyer_pct,
        risk=risk_text,
        freight_payer=freight_payer,
        export_c=export_c,
        import_c=import_c,
        insurance=insurance,
        summary=summary_text,
    )


@router.message(Command("market"))
@router.message(F.text.in_(all_button_texts("btn_market")))
async def cmd_market(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]

    await message.bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    diesel_map = await fetch_all_diesel_prices_eur()
    table = format_market_table(diesel_map)

    await message.answer(
        f"{tr(lang, 'market_header')}\n<pre>{table}</pre>\n{tr(lang, 'market_footer')}",
        reply_markup=main_menu_inline_keyboard(lang),
    )


@router.message(Command("incoterms"))
@router.message(F.text.in_(all_button_texts("btn_incoterms")))
async def cmd_incoterms(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]
    await message.answer(
        tr(lang, "incoterms_title"),
        reply_markup=incoterms_keyboard(lang),
    )


@router.callback_query(F.data == "inco_list")
async def cb_incoterms_list(callback: types.CallbackQuery) -> None:
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    await callback.answer()
    await safe_edit_text(
        callback.message,
        tr(lang, "incoterms_title"),
        reply_markup=incoterms_keyboard(lang),
    )


@router.callback_query(F.data.startswith("inco_"))
async def cb_incoterm_detail(callback: types.CallbackQuery) -> None:
    code = callback.data.split("_", 1)[1].upper()
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]

    card = format_incoterm_card(code, lang)
    if not card:
        await callback.answer()
        return

    await callback.answer()
    await safe_edit_text(
        callback.message,
        card,
        reply_markup=incoterm_detail_keyboard(lang),
    )
