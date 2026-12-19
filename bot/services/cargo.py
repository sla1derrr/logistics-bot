"""Cargo engineering calculator: CBM, European Loading Meters (LDM), trailer utilization & chargeable weight."""

from dataclasses import dataclass
from math import ceil

from bot.config import (
    AIR_KG_PER_CBM,
    EUR_PALLET_L_CM,
    EUR_PALLET_W_CM,
    ROAD_KG_PER_CBM,
    ROAD_KG_PER_LDM,
    TRAILER_HEIGHT_M,
    TRAILER_MAX_LDM,
    TRAILER_MAX_PAYLOAD_KG,
    TRAILER_WIDTH_M,
)


@dataclass(frozen=True)
class CargoMetrics:
    length_cm: float
    width_cm: float
    height_cm: float
    quantity: int
    unit_weight_kg: float
    stackable: bool
    total_weight_kg: float
    total_cbm: float
    ldm: float
    eur_pallets_equiv: float
    trailer_fill_pct: float
    trailers_needed: int
    road_chargeable_kg: float
    air_chargeable_kg: float
    billed_by: str                # "actual" | "ldm" | "volume"
    recommended_equipment: str    # "express" | "ltl" | "ftl"


def calculate_cargo(
    length_cm: float,
    width_cm: float,
    height_cm: float,
    quantity: int,
    unit_weight_kg: float,
    stackable: bool = False,
) -> CargoMetrics:
    l_m = length_cm / 100.0
    w_m = width_cm / 100.0
    h_m = height_cm / 100.0

    total_weight_kg = quantity * unit_weight_kg
    total_cbm = l_m * w_m * h_m * quantity

    # Floor footprint positions considering vertical stackability inside 2.70m curtainsider
    if stackable and h_m > 0:
        max_stack = max(1, int(TRAILER_HEIGHT_M // h_m))
        floor_units = ceil(quantity / max_stack)
    else:
        floor_units = quantity

    # Standard EU road formula: LDM = (L_m * W_m * floor_units) / 2.40m trailer loading width
    ldm = (l_m * w_m * floor_units) / 2.40
    eur_pallets_equiv = ldm / 0.40

    ldm_ratio = ldm / TRAILER_MAX_LDM
    weight_ratio = total_weight_kg / TRAILER_MAX_PAYLOAD_KG
    fill_ratio = max(ldm_ratio, weight_ratio)
    trailer_fill_pct = fill_ratio * 100.0
    trailers_needed = max(1, ceil(fill_ratio))

    # EU road chargeable weight: max(actual weight, 1 LDM = 1,750 kg, 1 CBM = 333 kg)
    ldm_weight = ldm * ROAD_KG_PER_LDM
    vol_weight = total_cbm * ROAD_KG_PER_CBM
    road_chargeable_kg = max(total_weight_kg, ldm_weight, vol_weight)

    if total_weight_kg >= ldm_weight and total_weight_kg >= vol_weight:
        billed_by = "actual"
    elif ldm_weight >= vol_weight:
        billed_by = "ldm"
    else:
        billed_by = "volume"

    air_chargeable_kg = max(total_weight_kg, total_cbm * AIR_KG_PER_CBM)

    if total_weight_kg <= 1200 and ldm <= 3.2 and h_m <= 2.10:
        recommended = "express"
    elif ldm < 8.5 and total_weight_kg < 15000:
        recommended = "ltl"
    else:
        recommended = "ftl"

    return CargoMetrics(
        length_cm=round(length_cm, 1),
        width_cm=round(width_cm, 1),
        height_cm=round(height_cm, 1),
        quantity=quantity,
        unit_weight_kg=round(unit_weight_kg, 1),
        stackable=stackable,
        total_weight_kg=round(total_weight_kg, 1),
        total_cbm=round(total_cbm, 2),
        ldm=round(ldm, 2),
        eur_pallets_equiv=round(eur_pallets_equiv, 1),
        trailer_fill_pct=round(trailer_fill_pct, 1),
        trailers_needed=trailers_needed,
        road_chargeable_kg=round(road_chargeable_kg, 1),
        air_chargeable_kg=round(air_chargeable_kg, 1),
        billed_by=billed_by,
        recommended_equipment=recommended,
    )


def calculate_eur_pallets(
    pallet_count: int,
    total_weight_kg: float,
    height_cm: float = 160.0,
    stackable: bool = False,
) -> CargoMetrics:
    unit_weight = total_weight_kg / max(pallet_count, 1)
    return calculate_cargo(
        length_cm=EUR_PALLET_L_CM,
        width_cm=EUR_PALLET_W_CM,
        height_cm=height_cm,
        quantity=pallet_count,
        unit_weight_kg=unit_weight,
        stackable=stackable,
    )


def parse_custom_cargo(raw: str) -> tuple[float, float, float, int, float] | None:
    """
    Parse custom cargo dimensions & weight in flexible formats:
      '120x80x160 4 1200'   -> L=120, W=80, H=160 cm, qty=4, total_or_unit_kg=1200
      '120 80 160 4 300'    -> L=120, W=80, H=160 cm, qty=4, weight_per_unit=300
    Returns (length_cm, width_cm, height_cm, qty, unit_weight_kg).
    """
    cleaned = (raw or "").strip().lower().replace("×", "x").replace("*", "x").replace(",", ".")
    tokens = cleaned.replace("x", " ").split()
    if len(tokens) != 5:
        return None
    try:
        l_cm = float(tokens[0])
        w_cm = float(tokens[1])
        h_cm = float(tokens[2])
        qty = int(float(tokens[3]))
        unit_kg = float(tokens[4])
        if min(l_cm, w_cm, h_cm, unit_kg) <= 0 or qty <= 0 or qty > 10000:
            return None
        return l_cm, w_cm, h_cm, qty, unit_kg
    except ValueError:
        return None
