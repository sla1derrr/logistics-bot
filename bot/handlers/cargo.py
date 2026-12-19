"""Cargo, LDM, trailer fill & chargeable weight calculator handlers."""

from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from bot.handlers.common import get_prefs, safe_edit_text
from bot.handlers.route import RouteStates
from bot.i18n import ALL_MENU_BUTTON_TEXTS, all_button_texts, tr
from bot.keyboards import cancel_inline_keyboard, cargo_mode_keyboard, cargo_result_keyboard
from bot.services.cargo import CargoMetrics, calculate_cargo, calculate_eur_pallets, parse_custom_cargo

router = Router(name="cargo")


class CargoStates(StatesGroup):
    waiting_eur_pallets = State()
    waiting_custom_dims = State()


def format_cargo_result(m: CargoMetrics, lang: str) -> str:
    stack_label = tr(lang, "cargo_stack_yes" if m.stackable else "cargo_stack_no")
    billed_note = tr(lang, f"cargo_billed_{m.billed_by}")
    trailers_note = (
        tr(lang, "cargo_trailers_multi").format(n=m.trailers_needed)
        if m.trailers_needed > 1
        else ""
    )
    rec_eq = tr(lang, f"eq_short_{m.recommended_equipment}")

    return tr(lang, "cargo_result").format(
        qty=m.quantity,
        l=m.length_cm,
        w=m.width_cm,
        h=m.height_cm,
        stack_label=stack_label,
        gross=m.total_weight_kg,
        cbm=m.total_cbm,
        ldm=m.ldm,
        eur_eq=m.eur_pallets_equiv,
        fill=m.trailer_fill_pct,
        trailers_note=trailers_note,
        road_kg=m.road_chargeable_kg,
        billed_note=billed_note,
        air_kg=m.air_chargeable_kg,
        rec_eq=rec_eq,
    )


def parse_eur_pallet_input(raw: str) -> tuple[int, float, float] | None:
    tokens = (raw or "").strip().replace(",", ".").split()
    if len(tokens) not in (2, 3):
        return None
    try:
        count = int(float(tokens[0]))
        total_weight = float(tokens[1])
        height_cm = float(tokens[2]) if len(tokens) == 3 else 160.0
    except ValueError:
        return None
    if count <= 0 or count > 1000 or total_weight <= 0 or total_weight > 500_000:
        return None
    if height_cm < 10 or height_cm > 400:
        return None
    return count, total_weight, height_cm


@router.message(Command("cargo"))
@router.message(F.text.in_(all_button_texts("btn_cargo")))
async def cmd_cargo(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]
    await message.answer(tr(lang, "cargo_menu"), reply_markup=cargo_mode_keyboard(lang))


@router.callback_query(F.data == "cmode_eur")
async def cb_cargo_eur_mode(callback: types.CallbackQuery, state: FSMContext) -> None:
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    await state.set_state(CargoStates.waiting_eur_pallets)
    await callback.answer()
    await safe_edit_text(
        callback.message,
        tr(lang, "cargo_ask_pallets"),
        reply_markup=cancel_inline_keyboard(lang),
    )


@router.callback_query(F.data == "cmode_custom")
async def cb_cargo_custom_mode(callback: types.CallbackQuery, state: FSMContext) -> None:
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    await state.set_state(CargoStates.waiting_custom_dims)
    await callback.answer()
    await safe_edit_text(
        callback.message,
        tr(lang, "cargo_ask_custom"),
        reply_markup=cancel_inline_keyboard(lang),
    )


@router.message(
    CargoStates.waiting_eur_pallets,
    F.text,
    ~F.text.in_(ALL_MENU_BUTTON_TEXTS),
    ~F.text.startswith("/"),
)
async def process_eur_pallets(message: types.Message, state: FSMContext) -> None:
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]

    parsed = parse_eur_pallet_input(message.text or "")
    if not parsed:
        await message.answer(tr(lang, "cargo_bad_input"), reply_markup=cancel_inline_keyboard(lang))
        return

    count, total_weight, height_cm = parsed
    metrics = calculate_eur_pallets(count, total_weight, height_cm, stackable=False)
    await state.set_state(None)
    await state.update_data(
        cargo_mode="eur",
        pallet_count=count,
        total_weight=total_weight,
        height_cm=height_cm,
        stackable=False,
        road_chargeable_kg=metrics.road_chargeable_kg,
    )
    await message.answer(
        format_cargo_result(metrics, lang),
        reply_markup=cargo_result_keyboard(lang),
    )


@router.message(
    CargoStates.waiting_custom_dims,
    F.text,
    ~F.text.in_(ALL_MENU_BUTTON_TEXTS),
    ~F.text.startswith("/"),
)
async def process_custom_dims(message: types.Message, state: FSMContext) -> None:
    prefs = get_prefs(message.from_user)
    lang = prefs["lang"]

    parsed = parse_custom_cargo(message.text or "")
    if not parsed:
        await message.answer(tr(lang, "cargo_bad_input"), reply_markup=cancel_inline_keyboard(lang))
        return

    l_cm, w_cm, h_cm, qty, unit_kg = parsed
    metrics = calculate_cargo(l_cm, w_cm, h_cm, qty, unit_kg, stackable=False)
    await state.set_state(None)
    await state.update_data(
        cargo_mode="custom",
        l_cm=l_cm,
        w_cm=w_cm,
        h_cm=h_cm,
        qty=qty,
        unit_kg=unit_kg,
        stackable=False,
        road_chargeable_kg=metrics.road_chargeable_kg,
    )
    await message.answer(
        format_cargo_result(metrics, lang),
        reply_markup=cargo_result_keyboard(lang),
    )


@router.callback_query(F.data == "cargo_toggle_stack")
async def cb_toggle_stackable(callback: types.CallbackQuery, state: FSMContext) -> None:
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    data = await state.get_data()
    mode = data.get("cargo_mode")
    if not mode:
        await callback.answer(tr(lang, "session_expired"), show_alert=True)
        return

    new_stackable = not bool(data.get("stackable", False))
    if mode == "eur":
        metrics = calculate_eur_pallets(
            int(data["pallet_count"]),
            float(data["total_weight"]),
            float(data["height_cm"]),
            stackable=new_stackable,
        )
    else:
        metrics = calculate_cargo(
            float(data["l_cm"]),
            float(data["w_cm"]),
            float(data["h_cm"]),
            int(data["qty"]),
            float(data["unit_kg"]),
            stackable=new_stackable,
        )

    await state.update_data(stackable=new_stackable, road_chargeable_kg=metrics.road_chargeable_kg)
    await callback.answer()
    await safe_edit_text(
        callback.message,
        format_cargo_result(metrics, lang),
        reply_markup=cargo_result_keyboard(lang),
    )


@router.callback_query(F.data == "cargo_to_route")
async def cb_cargo_to_route(callback: types.CallbackQuery, state: FSMContext) -> None:
    prefs = get_prefs(callback.from_user)
    lang = prefs["lang"]
    data = await state.get_data()
    road_kg = data.get("road_chargeable_kg")
    if not road_kg:
        await callback.answer(tr(lang, "session_expired"), show_alert=True)
        return

    weight = float(road_kg)
    await state.clear()
    await state.set_state(RouteStates.waiting_for_route)
    await state.update_data(prefilled_weight=weight)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            tr(lang, "calc_msg_with_weight").format(weight=weight),
            reply_markup=cancel_inline_keyboard(lang),
        )
