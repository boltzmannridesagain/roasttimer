"""Undo for the chat: the meal is captured before each chat reply, kept if the reply changed it, and put back on
request. Only the meal is captured (its details, dishes, steps and who's cooking it); the kitchen, the household's
chefs and recipes are shared with other meals, so changes to them stay.

Dishes and steps are put back with their old ids, so the chat's earlier messages and the plan still point at them.
Cooking progress (steps started or done) is never undone."""
from django.db import transaction
from django.utils.dateparse import parse_datetime

from core.models import Appliance, Chef, Skill
from recipes.models import Dish, DishStep

from .models import Course, MealChef, MealDish, MealIngredient, MealSnapshot, MealStep

KEEP = 20  # Snapshots kept per meal; older ones can't be undone.
STEP_FIELDS = ['order', 'name', 'instructions', 'appliance_kind', 'duration', 'hands_on', 'attend_start', 'attend_end',
               'attend_mid', 'trays', 'temp_min', 'temp_max', 'hold_after', 'waits_for_category', 'after', 'edited',
               'day_before', 'for_ahead', 'ahead_extra']
STEP_LINKS = ['source_id', 'skill_id', 'pinned_appliance_id', 'pinned_chef_id']
PROGRESS = ['started_at', 'done_at']


def _iso(value):
    return value.isoformat() if value else None


def capture(meal):
    """The meal as plain data. Two captures are equal when nothing undoable has changed."""
    meal.refresh_from_db()
    dishes = []
    for md in meal.dishes.prefetch_related('steps', 'extras'):
        steps = []
        for s in md.steps.all():
            step = {f: getattr(s, f) for f in STEP_FIELDS + STEP_LINKS}
            step.update(id=s.id, pinned_start=_iso(s.pinned_start))
            steps.append(step)
        dishes.append({'id': md.id, 'dish_id': md.dish_id, 'name': md.name, 'category': md.category,
                       'quantity': str(md.quantity), 'unit': md.unit,
                       'max_piece': str(md.max_piece) if md.max_piece is not None else None,
                       'order': md.order, 'course_id': md.course_id, 'made_ahead': md.made_ahead, 'steps': steps,
                       'extras': [{'name': e.name, 'amount': str(e.amount), 'unit': e.unit, 'order': e.order,
                                   'replaces': e.replaces}
                                  for e in md.extras.all()]})
    return {
        'name': meal.name, 'serve_at': _iso(meal.serve_at), 'guests': meal.guests, 'notes': meal.notes,
        'dishes': dishes,
        'courses': [{'id': c.id, 'name': c.name, 'serve_at': _iso(c.serve_at)} for c in meal.courses.all()],
        'chefs': [{'chef_id': mc.chef_id, 'windows': mc.windows} for mc in meal.meal_chefs.all()],
    }


def with_plan(meal, data):
    """A capture plus the plan that went with it, so undoing doesn't need the scheduler to run again."""
    return {**data, 'plan': meal.plan, 'plan_stale': meal.plan_stale, 'plan_built_at': _iso(meal.plan_built_at)}


def save_if_changed(meal, before, label='', changes=()):
    """Keeps `before` (a with_plan capture) if the meal is different now. Returns the snapshot or None."""
    now = capture(meal)
    if {k: before[k] for k in now} == now:
        return None
    snapshot = MealSnapshot.objects.create(meal=meal, data=before, label=label[:200], changes=list(changes))
    old = meal.snapshots.values_list('id', flat=True)[KEEP:]
    MealSnapshot.objects.filter(id__in=list(old)).delete()
    return snapshot


def latest(meal):
    return meal.snapshots.first()


def _existing(model, ids, **filters):
    return set(model.objects.filter(id__in=[i for i in ids if i], **filters).values_list('id', flat=True))


@transaction.atomic
def restore(meal, data):
    """Puts the meal back as `data` has it. Things deleted since (a chef, an appliance) are left out."""
    household = meal.household
    progress = {s['id']: s for s in MealStep.objects.filter(meal_dish__meal=meal).values('id', *PROGRESS)}
    steps = [s for d in data['dishes'] for s in d['steps']]
    dishes_ok = _existing(Dish, [d['dish_id'] for d in data['dishes']])
    sources_ok = _existing(DishStep, [s['source_id'] for s in steps])
    skills_ok = _existing(Skill, [s['skill_id'] for s in steps])
    appliances_ok = _existing(Appliance, [s['pinned_appliance_id'] for s in steps], household=household)
    chefs_ok = _existing(Chef, [s['pinned_chef_id'] for s in steps] + [c['chef_id'] for c in data['chefs']],
                         household=household)

    meal.name, meal.guests, meal.notes = data['name'], data['guests'], data['notes']
    meal.serve_at = parse_datetime(data['serve_at'])
    meal.plan, meal.plan_stale = data.get('plan'), data.get('plan_stale', True)
    meal.plan_built_at = parse_datetime(data['plan_built_at']) if data.get('plan_built_at') else None
    if meal.started_at:  # Cooking has started: the plan has to be worked out again from where things are.
        meal.plan_stale = True
    meal.save()

    meal.dishes.all().delete()
    meal.courses.all().delete()
    for c in data.get('courses', []):
        Course.objects.create(id=c['id'], meal=meal, name=c['name'], serve_at=parse_datetime(c['serve_at']))
    for d in data['dishes']:
        md = MealDish.objects.create(
            course_id=d.get('course_id'), made_ahead=d.get('made_ahead', False),
            id=d['id'], meal=meal, dish_id=d['dish_id'] if d['dish_id'] in dishes_ok else None, name=d['name'],
            category=d['category'], quantity=d['quantity'], unit=d['unit'], max_piece=d['max_piece'], order=d['order'])
        for e in d.get('extras', []):
            MealIngredient.objects.create(meal_dish=md, **e)
        for s in d['steps']:
            kept = progress.get(s['id'], {})
            MealStep.objects.create(
                id=s['id'], meal_dish=md, **{f: s[f] for f in STEP_FIELDS if f in s},
                source_id=s['source_id'] if s['source_id'] in sources_ok else None,
                skill_id=s['skill_id'] if s['skill_id'] in skills_ok else None,
                pinned_appliance_id=s['pinned_appliance_id'] if s['pinned_appliance_id'] in appliances_ok else None,
                pinned_chef_id=s['pinned_chef_id'] if s['pinned_chef_id'] in chefs_ok else None,
                pinned_start=parse_datetime(s['pinned_start']) if s['pinned_start'] else None,
                started_at=kept.get('started_at'), done_at=kept.get('done_at'))

    meal.meal_chefs.all().delete()
    for c in data['chefs']:
        if c['chef_id'] in chefs_ok:
            MealChef.objects.create(meal=meal, chef_id=c['chef_id'], windows=c['windows'])
    return meal


@transaction.atomic
def undo(meal):
    """Puts back the latest snapshot and forgets it, so undoing again goes one reply further back.
    Returns the snapshot that was undone, or None when there's nothing to undo."""
    snapshot = latest(meal)
    if snapshot is None:
        return None
    restore(meal, snapshot.data)
    snapshot.delete()
    return snapshot


def undo_dict(meal):
    """What the Undo button offers, or None."""
    snapshot = latest(meal)
    if snapshot is None:
        return None
    return {'label': snapshot.label, 'changes': snapshot.changes, 'created_at': snapshot.created_at.isoformat()}
