"""Builds the scheduler's input from a meal, runs it, and stores the plan on the meal."""
from collections import defaultdict

from django.utils import timezone

from planner.solver import solve
from planner.types import ApplianceUnit, Link, PlanInput, Step

from .models import Meal, MealStep


def minutes_from_serve(meal: Meal, when):
    return round((when - meal.serve_at).total_seconds() / 60)


def attention_for(step: MealStep):
    """When a chef is needed during the step. None means the whole time."""
    if step.hands_on == 'all':
        return None
    segments = []
    if step.attend_start:
        segments.append((0, min(step.attend_start, step.duration)))
    if step.attend_mid and step.duration > step.attend_start + step.attend_end + step.attend_mid:
        segments.append((step.duration // 2 - step.attend_mid // 2, step.attend_mid))
    if step.attend_end:
        end = min(step.attend_end, step.duration)
        segments.append((step.duration - end, end))
    return segments


def plan_input(meal: Meal, now=None) -> PlanInput:
    dishes = list(meal.dishes.prefetch_related('steps__skill'))
    steps, oven_steps = [], defaultdict(list)
    meal_steps = {}
    for md in dishes:
        ordered = list(md.steps.all())
        by_order = {s.order: s for s in ordered}
        preds = {}
        for i, s in enumerate(ordered):
            if s.after is None:
                preds[s.id] = [ordered[i - 1]] if i else []
            else:
                preds[s.id] = [by_order[o] for o in s.after if o in by_order and by_order[o].id != s.id]
        needed = {p.id for ps in preds.values() for p in ps}
        for s in ordered:
            meal_steps[s.id] = s
            if s.appliance_kind == 'oven':
                oven_steps[md.category].append(s.id)
            steps.append(Step(
                id=str(s.id), dish=str(md.id), dish_name=md.name, name=s.name, duration=s.duration,
                skill=s.skill.key if s.skill else None, appliance_kind=s.appliance_kind or None,
                appliance=str(s.pinned_appliance_id) if s.pinned_appliance_id else None,
                trays=s.trays, temp_min=s.temp_min, temp_max=s.temp_max, attention=attention_for(s),
                hold_after=s.hold_after,
                after=[Link(str(p.id), 0, p.hold_after) for p in preds[s.id]],
                final=s.id not in needed,
                pinned_start=minutes_from_serve(meal, s.pinned_start) if s.pinned_start else None,
                pinned_chef=str(s.pinned_chef_id) if s.pinned_chef_id else None,
            ))
    for step in steps:
        category = meal_steps[int(step.id)].waits_for_category
        if category:
            step.after += [Link(str(i)) for i in oven_steps.get(category, []) if str(i) != step.id]
    return PlanInput(steps=steps, units=appliance_units(meal.household),
                     now=minutes_from_serve(meal, now) if now else None)


def appliance_units(household):
    """Each appliance as separate units: a 4-ring hob is 4 rings, two identical ovens are 2 ovens."""
    units = []
    for a in household.appliances.all():
        for i in range(a.count):
            if a.count == 1:
                name = a.name
            elif a.kind == 'hob':
                name = f'{a.name} ring {i + 1}'
            else:
                name = f'{a.name} {i + 1}'
            units.append(ApplianceUnit(
                id=f'{a.id}:{i}', appliance=str(a.id), name=name, kind=a.kind,
                capacity=a.capacity if a.kind == 'oven' else 1, is_fan=a.is_fan, max_temp=a.max_temp,
            ))
    return units


def build_plan(meal: Meal, now=None):
    result = solve(plan_input(meal, now=now))
    result['serve_at'] = timezone.localtime(meal.serve_at).isoformat()
    meal.plan = result
    meal.plan_stale = False
    meal.plan_built_at = timezone.now()
    meal.save(update_fields=['plan', 'plan_stale', 'plan_built_at', 'updated_at'])
    return result
