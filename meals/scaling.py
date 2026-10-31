"""Turning a library step into a meal step at a given quantity: how long it takes and how many trays."""
import math
from decimal import Decimal

from planner.kinds import HOLDS
from recipes.models import Dish, DishStep


def scaled_duration(step: DishStep, quantity: Decimal, unit: str, pieces: int = 1) -> int:
    extra = Decimal(0)
    if step.duration_per:
        if step.duration_scale == DishStep.ITEM:
            amount = quantity
        elif step.duration_scale == DishStep.PIECE_KG:
            amount = quantity / Decimal(max(pieces, 1)) / 1000
        else:
            amount = quantity / 1000 if unit in (Dish.GRAMS, Dish.ML) else quantity
        extra = step.duration_per * amount
    return max(1, int(round(Decimal(step.duration) + extra)))


def trays_needed(step: DishStep, quantity: Decimal) -> int:
    if step.appliance_kind not in HOLDS or not step.per_tray:
        return 1
    return max(1, math.ceil(quantity / step.per_tray))


def step_fields(step: DishStep, quantity: Decimal, unit: str, pieces: int = 1) -> dict:
    """Everything a MealStep copies from a library step, scaled to the quantity."""
    return dict(
        source=step, order=step.order, name=step.name, instructions=step.instructions, skill=step.skill,
        appliance_kind=step.appliance_kind, duration=scaled_duration(step, quantity, unit, pieces),
        hands_on=step.hands_on, attend_start=step.attend_start, attend_end=step.attend_end,
        attend_mid=step.attend_mid, trays=trays_needed(step, quantity), temp_min=step.temp_min,
        temp_max=step.temp_max, hold_after=step.hold_after, waits_for_category=step.waits_for_category,
        after=step.after,
    )
