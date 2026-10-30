"""Edits to a household's own dishes. Standard dishes can't be changed: "make my own version" copies one,
and the copy can then be changed freely. The screens' API and the chat's tools both use these."""
from decimal import Decimal

from django.db import transaction
from django.db.models import Max, Q

from core.api import ActionError, NotFound, as_decimal, as_int, as_text
from core.models import Appliance, Skill

from .models import Dish, DishStep, Ingredient


def get_dish(household, dish_id):
    dish = Dish.objects.filter(Q(household=None) | Q(household=household), id=dish_id).first()
    if dish is None:
        raise NotFound('Dish')
    return dish


def own_dish(household, dish_id):
    dish = get_dish(household, dish_id)
    if dish.household_id != household.id:
        raise ActionError('Standard dishes can\'t be changed. Make your own version first.', status_code=403)
    return dish


@transaction.atomic
def copy_dish(household, dish, name=None):
    """The household's own copy of a dish, with all its steps and ingredients, ready to change."""
    steps, ingredients = list(dish.steps.all()), list(dish.ingredients.all())
    copy = Dish.objects.get(id=dish.id)
    copy.pk = None
    copy.household = household
    copy.key = ''
    copy.based_on = dish if dish.is_standard else dish.based_on
    copy.name = as_text(name, 'name', 80) if name else (f'{dish.name} (mine)' if dish.is_standard else f'{dish.name} (copy)')
    copy.save()
    for step in steps:
        step.pk = None
        step.dish = copy
        step.save()
    for ingredient in ingredients:
        ingredient.pk = None
        ingredient.dish = copy
        ingredient.save()
    return copy


@transaction.atomic
def create_dish(household, data):
    dish = Dish(household=household, category=Dish.SIDE, unit=Dish.GRAMS, per_person=Decimal('100'),
                round_to=Decimal('50'))
    _apply_dish(dish, {'name': data.get('name'), **data}, creating=True)
    dish.order = (Dish.objects.filter(household=household).aggregate(m=Max('order'))['m'] or 0) + 1
    dish.save()
    return dish


def update_dish(dish, data):
    _apply_dish(dish, data)
    dish.save()
    return dish


def delete_dish(dish):
    dish.delete()


def _apply_dish(dish, data, creating=False):
    if 'name' in data or creating:
        dish.name = as_text(data.get('name'), 'name', 80)
    if 'category' in data:
        if data['category'] not in dict(Dish.CATEGORIES):
            raise ActionError('Category must be meat, potatoes, veg, yorkshire, sauce or side', 'category')
        dish.category = data['category']
    if 'unit' in data:
        if data['unit'] not in dict(Dish.UNITS):
            raise ActionError('Unit must be g, ml or each', 'unit')
        dish.unit = data['unit']
    for field in ('description', 'tips'):
        if field in data:
            setattr(dish, field, as_text(data[field], field, 300 if field == 'description' else 2000, required=False))
    for field, label in (('per_person', 'amount per person'), ('round_to', 'round to'), ('min_quantity', 'smallest amount')):
        if field in data:
            setattr(dish, field, as_decimal(data[field], field, Decimal('0'), label))
    if 'max_piece' in data:
        dish.max_piece = None if data['max_piece'] in (None, '', 0) else as_decimal(data['max_piece'], 'max_piece', Decimal('100'), 'biggest piece')


STEP_INTS = {'duration': (0, 24 * 60), 'attend_start': (0, 600), 'attend_end': (0, 600), 'attend_mid': (0, 600),
             'hold_after': (0, 24 * 60)}


def get_dish_step(household, step_id):
    step = DishStep.objects.filter(dish__household=household, id=step_id).select_related('dish').first()
    if step is None:
        raise NotFound('Step in one of your dishes')
    return step


@transaction.atomic
def add_dish_step(dish, data):
    order = (dish.steps.aggregate(m=Max('order'))['m'] or 0) + 1 if dish.steps.exists() else 0
    step = DishStep(dish=dish, order=order, name=as_text(data.get('name'), 'name', 80))
    _apply_step(step, data)
    step.save()
    return step


def update_dish_step(step, data):
    _apply_step(step, data)
    step.save()
    return step


def remove_dish_step(step):
    dish, order = step.dish, step.order
    step.delete()
    for other in dish.steps.exclude(after=None):
        if order in other.after:
            other.after = [o for o in other.after if o != order]
            other.save(update_fields=['after'])


def _apply_step(step, data):
    for field, (lo, hi) in STEP_INTS.items():
        if field in data:
            setattr(step, field, as_int(data[field], field, lo, hi))
    if 'name' in data:
        step.name = as_text(data['name'], 'name', 80)
    if 'instructions' in data:
        step.instructions = as_text(data['instructions'], 'instructions', 300, required=False)
    if 'duration_per' in data:
        step.duration_per = as_decimal(data['duration_per'], 'duration_per', Decimal('0'), 'extra minutes')
    if 'duration_scale' in data:
        if data['duration_scale'] not in dict(DishStep.SCALES):
            raise ActionError('Scale must be kg, item or piece_kg', 'duration_scale')
        step.duration_scale = data['duration_scale']
    if 'hands_on' in data:
        if data['hands_on'] not in ('all', 'ends'):
            raise ActionError('Hands-on must be "all" or "ends"', 'hands_on')
        step.hands_on = data['hands_on']
    if 'appliance_kind' in data:
        kind = data['appliance_kind'] or ''
        if kind and kind not in dict(Appliance.KINDS):
            raise ActionError('Appliance must be oven, hob, microwave, other or none', 'appliance_kind')
        step.appliance_kind = kind
    if 'skill' in data:
        key = data['skill']
        step.skill = None if not key else Skill.objects.filter(key=key).filter(
            Q(household=None) | Q(household=step.dish.household)).first()
        if key and step.skill is None:
            raise ActionError(f'There is no skill called "{key}"', 'skill')
    for field in ('temp_min', 'temp_max'):
        if field in data:
            setattr(step, field, None if data[field] in (None, '') else as_int(data[field], field, 30, 300, 'temperature'))
    if step.temp_min and step.temp_max and step.temp_min > step.temp_max:
        raise ActionError('The lowest temperature must not be above the highest', 'temp_min')
    if 'per_tray' in data:
        step.per_tray = None if data['per_tray'] in (None, '', 0) else as_decimal(data['per_tray'], 'per_tray', Decimal('1'), 'amount per tray')
    if 'waits_for_category' in data:
        category = data['waits_for_category'] or ''
        if category and category not in dict(Dish.CATEGORIES):
            raise ActionError('Waits for must be a dish category', 'waits_for_category')
        step.waits_for_category = category


@transaction.atomic
def set_ingredients(dish, items):
    """Replaces the dish's shopping-list ingredients: [{name, amount, unit, round_to}, ...]."""
    if not isinstance(items, list):
        raise ActionError('Ingredients must be a list', 'ingredients')
    dish.ingredients.all().delete()
    for i, item in enumerate(items):
        Ingredient.objects.create(
            dish=dish, order=i, name=as_text(item.get('name'), 'name', 80),
            amount=as_decimal(item.get('amount'), 'amount', Decimal('0')),
            unit=as_text(item.get('unit'), 'unit', 12, required=False),
            round_to=as_decimal(item.get('round_to') or 1, 'round_to', Decimal('0.01')),
        )
    return dish
