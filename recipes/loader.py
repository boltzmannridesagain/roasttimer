"""Copies recipes/library.py into the database. Standard dishes are matched by key and rewritten."""
from decimal import Decimal

from django.db import transaction

from core.models import Skill
from core.skills import ensure_standard_skills

from .library import CATEGORIES, DISHES, TEMPLATES
from .models import Category, Dish, DishStep, Ingredient, MealTemplate


@transaction.atomic
def load_library():
    ensure_standard_skills()
    for order, (key, name) in enumerate(CATEGORIES):
        Category.objects.update_or_create(household=None, key=key, defaults={'name': name, 'order': order})
    known = {key for key, _ in CATEGORIES}
    for spec in DISHES:
        assert spec['category'] in known, f'{spec["key"]}: unknown category {spec["category"]}'
    skills = {s.key: s for s in Skill.objects.filter(household=None)}
    keep = []
    for order, spec in enumerate(DISHES):
        dish, _ = Dish.objects.update_or_create(
            household=None, key=spec['key'],
            defaults=dict(
                name=spec['name'], category=spec['category'], unit=spec['unit'],
                description=spec.get('description', ''), tips=spec.get('tips', ''),
                per_person=Decimal(str(spec['per_person'])), round_to=Decimal(str(spec.get('round_to', 1))),
                min_quantity=Decimal(str(spec.get('min_quantity', 0))),
                max_piece=spec.get('max_piece'), order=order,
            ),
        )
        keep.append(dish.id)
        # Steps are updated in place (by position) so meals that copied them keep their link.
        dish.steps.filter(order__gte=len(spec['steps'])).delete()
        for i, step in enumerate(spec['steps']):
            ends = step.get('ends')
            temp = step.get('temp') or (None, None)
            DishStep.objects.update_or_create(dish=dish, order=i, defaults=dict(
                name=step['name'], instructions=step.get('instructions', ''),
                skill=skills.get(step.get('skill')), appliance_kind=step.get('appliance') or '',
                duration=step['duration'], duration_per=Decimal(str(step.get('per', 0))),
                duration_scale=step.get('scale', DishStep.KG),
                hands_on=DishStep.ENDS if ends is not None else DishStep.ALL,
                attend_start=ends[0] if ends else 0, attend_end=ends[1] if ends else 0,
                attend_mid=step.get('mid', 0),
                per_tray=Decimal(str(step['per_tray'])) if step.get('per_tray') else None,
                temp_min=temp[0], temp_max=temp[1], hold_after=step.get('hold', 0),
                waits_for_category=step.get('waits_for', ''), after=step.get('after'),
            ))
        dish.ingredients.all().delete()
        for i, (name, amount, unit, round_to) in enumerate(spec.get('ingredients', [])):
            Ingredient.objects.create(
                dish=dish, name=name, amount=Decimal(str(amount)), unit=unit,
                round_to=Decimal(str(round_to)), order=i,
            )
    Dish.objects.filter(household=None).exclude(id__in=keep).delete()

    dishes = {d.key: d for d in Dish.objects.filter(household=None)}
    keep = []
    for order, spec in enumerate(TEMPLATES):
        template, _ = MealTemplate.objects.update_or_create(
            household=None, key=spec['key'],
            defaults=dict(name=spec['name'], description=spec.get('description', ''), order=order),
        )
        template.dishes.set([dishes[k] for k in spec['dishes']])
        keep.append(template.id)
    MealTemplate.objects.filter(household=None).exclude(id__in=keep).delete()
    return len(DISHES), len(TEMPLATES)
