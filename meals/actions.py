"""Every change to a meal goes through these functions: the screens' API and the chat's tools both call
them, so anything the chat does could have been done by hand, and is checked the same way."""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Max

from core.api import ActionError, NotFound, as_datetime, as_decimal, as_int, as_text
from core.models import Appliance, Chef, Skill
from recipes.models import Dish

from .models import DEFAULT_MEAL_NAME, Course, Meal, MealChef, MealDish, MealIngredient, MealStep
from .scaling import step_fields

MEAL_FIELDS = ('name', 'serve_at', 'guests', 'notes')


def get_meal(household, meal_id):
    meal = Meal.objects.filter(household=household, id=meal_id).first()
    if meal is None:
        raise NotFound('Meal')
    return meal


def get_meal_dish(household, meal_dish_id):
    md = MealDish.objects.filter(meal__household=household, id=meal_dish_id).select_related('meal').first()
    if md is None:
        raise NotFound('Dish in this meal')
    return md


def get_meal_step(household, step_id):
    step = MealStep.objects.filter(meal_dish__meal__household=household, id=step_id).select_related(
        'meal_dish__meal').first()
    if step is None:
        raise NotFound('Step')
    return step


def usable_dishes(household):
    return Dish.objects.filter(household=None) | Dish.objects.filter(household=household)


def touch(meal):
    meal.plan_stale = True
    meal.save(update_fields=['plan_stale', 'updated_at'])


@transaction.atomic
def create_meal(household, data):
    meal = Meal(household=household)
    _apply_meal_fields(meal, data, creating=True)
    meal.save()
    for chef in household.chefs.all():
        MealChef.objects.create(meal=meal, chef=chef)
    return meal


@transaction.atomic
def update_meal(meal, data):
    old_guests, old_serve = meal.guests, meal.serve_at
    _apply_meal_fields(meal, data)
    meal.plan_stale = True
    meal.save()
    if meal.serve_at != old_serve:  # Courses keep their places relative to the meal.
        for course in meal.courses.all():
            course.serve_at += meal.serve_at - old_serve
            course.save(update_fields=['serve_at'])
    if data.get('rescale', True) and meal.guests != old_guests:
        for md in meal.dishes.all():
            if md.dish_id:
                set_dish_quantity(md, md.dish.quantity_for(meal.guests))
    return meal


def _apply_meal_fields(meal, data, creating=False):
    if 'name' in data or creating:
        meal.name = as_text(data.get('name') or DEFAULT_MEAL_NAME, 'name', 100)
    if 'serve_at' in data or creating:
        value = data.get('serve_at')
        if not creating and value and len(str(value).strip()) <= 5:
            meal.serve_at = parse_window_time(meal, value, 'serve_at')  # "20:00": same day, new time.
        else:
            meal.serve_at = as_datetime(value, 'serve_at', 'serve time')
    if 'guests' in data or creating:
        meal.guests = as_int(data.get('guests', 4), 'guests', 1, 50, 'number of people')
    if 'notes' in data:
        meal.notes = as_text(data.get('notes'), 'notes', 2000, required=False)


def delete_meal(meal):
    meal.delete()


@transaction.atomic
def add_dish(meal, dish_id, quantity=None, course=None):
    dish = usable_dishes(meal.household).filter(id=dish_id).first()
    if dish is None:
        raise NotFound('Dish')
    qty = dish.quantity_for(meal.guests) if quantity in (None, '') else as_decimal(quantity, 'quantity', Decimal('0.01'))
    order = (meal.dishes.aggregate(m=Max('order'))['m'] or 0) + 1
    md = MealDish.objects.create(
        meal=meal, dish=dish, name=dish.name, category=dish.category, quantity=qty, unit=dish.unit,
        max_piece=dish.max_piece, order=order, course=get_course(meal, course) if course else None,
    )
    for step in dish.steps.all():
        MealStep.objects.create(meal_dish=md, **step_fields(step, qty, dish.unit, md.pieces))
    touch(meal)
    return md


@transaction.atomic
def set_dish_quantity(md, quantity):
    """Changes the quantity and rescales every step that hasn't been edited by hand."""
    md.quantity = as_decimal(quantity, 'quantity', Decimal('0.01'))
    md.save(update_fields=['quantity'])
    for step in md.steps.select_related('source'):
        if step.source_id and not step.edited:
            fields = step_fields(step.source, md.quantity, md.unit, md.pieces)
            step.duration, step.trays = fields['duration'] + step.ahead_extra, fields['trays']
            step.save(update_fields=['duration', 'trays'])
    touch(md.meal)
    return md


def update_meal_dish(md, data):
    if 'name' in data:
        md.name = as_text(data['name'], 'name', 80)
        md.save(update_fields=['name'])
        touch(md.meal)
    if 'quantity' in data:
        set_dish_quantity(md, data['quantity'])
    if 'course' in data:
        md.course = get_course(md.meal, data['course']) if data['course'] else None
        md.save(update_fields=['course'])
        touch(md.meal)
    if 'made_ahead' in data:
        set_made_ahead(md, bool(data['made_ahead']))
    return md


def get_course(meal, course_id):
    course = meal.courses.filter(id=as_int(course_id, 'course', 1, None)).first()
    if course is None:
        raise NotFound('Course')
    return course


@transaction.atomic
def save_course(meal, data, course=None):
    """Adds a course (a serving time: starters, mains, dessert, or a wave of food), or changes one."""
    if course is None:
        course = Course(meal=meal)
    if 'name' in data or course.pk is None:
        course.name = as_text(data.get('name'), 'name', 60)
    if 'serve_at' in data or course.pk is None:
        value = data.get('serve_at')
        if value and len(str(value).strip()) <= 5:
            course.serve_at = parse_window_time(meal, value, 'serve_at')  # "20:40": the meal's day.
        else:
            course.serve_at = as_datetime(value, 'serve_at', 'serve time')
    course.save()
    touch(meal)
    return course


def remove_course(course):
    """Its dishes are served at the meal's own time again."""
    meal = course.meal
    course.delete()
    touch(meal)


@transaction.atomic
def set_made_ahead(md, on):
    """Makes a dish the day before (as its library dish says it can be), or not. Making it ahead marks its early
    steps as done the day before, and adds a reheating step or extra minutes from the fridge on the day."""
    spec = md.dish.make_ahead if md.dish else None
    if on and not spec:
        raise ActionError(f'{md.name} can\'t be made ahead. You can still mark single steps "the day before".', 'made_ahead')
    for step in md.steps.filter(for_ahead=True):
        step.delete()
    for step in md.steps.filter(ahead_extra__gt=0):
        step.duration -= step.ahead_extra
        step.ahead_extra = 0
        step.save(update_fields=['duration', 'ahead_extra'])
    steps = list(md.steps.all())
    for i, step in enumerate(steps):
        step.day_before = bool(on and i < spec['steps'])
        step.save(update_fields=['day_before'])
    if on:
        left = steps[spec['steps']:]
        if left and spec.get('extra'):
            left[0].duration += spec['extra']
            left[0].ahead_extra = spec['extra']
            left[0].save(update_fields=['duration', 'ahead_extra'])
        if spec.get('reheat'):
            r = dict(spec['reheat'])
            order = (md.steps.aggregate(m=Max('order'))['m'] or 0) + 1
            MealStep.objects.create(
                meal_dish=md, order=order, for_ahead=True, skill=_skill(md.meal.household, r.pop('skill', None)),
                **{k: v for k, v in r.items() if k in MEAL_STEP_FIELDS})
    md.made_ahead = on
    md.save(update_fields=['made_ahead'])
    touch(md.meal)
    return md


MEAL_STEP_FIELDS = {'name', 'appliance_kind', 'duration', 'hands_on', 'attend_start', 'attend_end', 'attend_mid',
                    'temp_min', 'temp_max', 'hold_after', 'instructions'}


def remove_dish(md):
    meal = md.meal
    md.delete()
    touch(meal)


STEP_INT_FIELDS = {
    'duration': (1, 24 * 60), 'attend_start': (0, 600), 'attend_end': (0, 600), 'attend_mid': (0, 600),
    'trays': (1, 20), 'hold_after': (0, 24 * 60),
}


@transaction.atomic
def update_step(step, data):
    household = step.meal_dish.meal.household
    for field, (lo, hi) in STEP_INT_FIELDS.items():
        if field in data:
            setattr(step, field, as_int(data[field], field, lo, hi))
    if 'name' in data:
        step.name = as_text(data['name'], 'name', 80)
    if 'instructions' in data:
        step.instructions = as_text(data['instructions'], 'instructions', 300, required=False)
    if 'hands_on' in data:
        if data['hands_on'] not in ('all', 'ends'):
            raise ActionError('Hands-on must be "all" or "ends"', 'hands_on')
        step.hands_on = data['hands_on']
    for field in ('temp_min', 'temp_max'):
        if field in data:
            setattr(step, field, None if data[field] in (None, '') else as_int(data[field], field, 30, 300, 'temperature'))
    if step.temp_min and step.temp_max and step.temp_min > step.temp_max:
        raise ActionError('The lowest temperature must not be above the highest', 'temp_min')
    if 'appliance_kind' in data:
        kind = data['appliance_kind'] or ''
        if kind and kind not in dict(Appliance.KINDS):
            raise ActionError('Appliance must be one of: ' + ', '.join(k for k, _ in Appliance.KINDS) + ', or none',
                              'appliance_kind')
        step.appliance_kind = kind
    if 'skill' in data:
        step.skill = _skill(household, data['skill'])
    if 'pinned_start' in data:
        value = data['pinned_start']
        if not value:
            step.pinned_start = None
        elif len(str(value).strip()) <= 5:  # "08:50": on the meal's day, like the serve time.
            step.pinned_start = parse_window_time(step.meal_dish.meal, value, 'pinned_start')
        else:
            step.pinned_start = as_datetime(value, 'pinned_start', 'start time')
    if 'pinned_appliance' in data:
        step.pinned_appliance = _appliance(household, data['pinned_appliance'])
        if step.pinned_appliance:
            step.appliance_kind = step.pinned_appliance.kind
    if 'pinned_chef' in data:
        step.pinned_chef = _chef(household, data['pinned_chef'])
    if 'day_before' in data:
        step.day_before = bool(data['day_before'])
    step.edited = True
    step.save()
    touch(step.meal_dish.meal)
    return step


@transaction.atomic
def add_step(md, data):
    order = (md.steps.aggregate(m=Max('order'))['m'] or 0) + 1
    step = MealStep.objects.create(
        meal_dish=md, order=order, name=as_text(data.get('name'), 'name', 80),
        duration=as_int(data.get('duration', 10), 'duration', 1, 24 * 60), edited=True,
    )
    rest = {k: v for k, v in data.items() if k not in ('name', 'duration')}
    return update_step(step, rest) if rest else step


def remove_step(step):
    meal = step.meal_dish.meal
    order = step.order
    md = step.meal_dish
    step.delete()
    # Steps that waited for this one now wait for whatever it waited for.
    for other in md.steps.exclude(after=None):
        if order in other.after:
            other.after = [o for o in other.after if o != order]
            other.save(update_fields=['after'])
    touch(meal)


def _skill(household, key):
    if key in (None, ''):
        return None
    skill = Skill.objects.filter(key=key, household__in=[household]).first() or Skill.objects.filter(
        key=key, household=None).first()
    if skill is None:
        raise ActionError(f'There is no skill called "{key}"', 'skill')
    return skill


def _appliance(household, appliance_id):
    if appliance_id in (None, ''):
        return None
    appliance = household.appliances.filter(id=appliance_id).first()
    if appliance is None:
        raise NotFound('Appliance')
    return appliance


def _chef(household, chef_id):
    if chef_id in (None, ''):
        return None
    chef = Chef.objects.filter(household=household, id=chef_id).first()
    if chef is None:
        raise NotFound('Chef')
    return chef


def parse_window_time(meal, value, field):
    """A window edge: an ISO date-time, or a clock time like "17:30" on the day of the meal. None = open."""
    from datetime import datetime, time

    from django.utils import timezone

    if value in (None, ''):
        return None
    text = str(value).strip()
    if len(text) <= 5 and ':' in text:
        try:
            hours, minutes = (int(x) for x in text.split(':'))
            clock = time(hours, minutes)
        except ValueError:
            raise ActionError(f'"{text}" isn\'t a time like 17:30', field)
        serve_day = timezone.localtime(meal.serve_at).date()
        return timezone.make_aware(datetime.combine(serve_day, clock))
    return as_datetime(text, field, 'time')


def clean_windows(meal, windows):
    if windows in (None, ''):
        return []
    if not isinstance(windows, list):
        raise ActionError('Free times must be a list of {"from", "to"} times', 'windows')
    out = []
    for w in windows:
        if not isinstance(w, dict):
            raise ActionError('Each free time needs a "from" and/or a "to"', 'windows')
        start = parse_window_time(meal, w.get('from'), 'windows')
        end = parse_window_time(meal, w.get('to'), 'windows')
        if start is None and end is None:
            continue
        if start and end and end <= start:
            raise ActionError('A free time must end after it starts', 'windows')
        out.append({'from': start.isoformat() if start else None, 'to': end.isoformat() if end else None})
    return out


@transaction.atomic
def set_meal_chef(meal, chef_id, windows=None):
    """Adds a chef to the meal (or updates them) with the times they're free. No windows = free throughout."""
    chef = _chef(meal.household, chef_id)
    if chef is None:
        raise ActionError('Choose a chef', 'chef')
    mc, _ = MealChef.objects.get_or_create(meal=meal, chef=chef)
    mc.windows = clean_windows(meal, windows)
    mc.save()
    touch(meal)
    return mc


def remove_meal_chef(meal, chef_id):
    deleted, _ = MealChef.objects.filter(meal=meal, chef_id=chef_id).delete()
    if not deleted:
        raise NotFound('Chef in this meal')
    touch(meal)


@transaction.atomic
def apply_template(meal, template_id):
    """Adds a meal template's dishes (any not already in the meal), at quantities for the number of people."""
    from django.db.models import Q

    from recipes.models import MealTemplate

    template = MealTemplate.objects.filter(Q(household=None) | Q(household=meal.household), id=template_id).first()
    if template is None:
        raise NotFound('Meal template')
    present = set(meal.dishes.values_list('dish_id', flat=True))
    added = []
    by_key = {d.key: d for d in template.dishes.all()}
    in_courses = {k for c in template.courses for k in c['dishes']}
    for dish in template.dishes.all().order_by('order'):
        if dish.id not in present and dish.key not in in_courses:
            added.append(add_dish(meal, dish.id))
    for spec in template.courses:
        course = meal.courses.filter(name=spec['name']).first() or Course.objects.create(
            meal=meal, name=spec['name'], serve_at=meal.serve_at + timedelta(minutes=spec.get('offset', 0)))
        for key in spec['dishes']:
            dish = by_key.get(key)
            if dish and dish.id not in present:
                added.append(add_dish(meal, dish.id, course=course.id))
    if template.name and meal.name == DEFAULT_MEAL_NAME:  # Only a name nobody has chosen is replaced.
        meal.name = template.name
        meal.save(update_fields=['name'])
    return added



def start_cooking(meal):
    """Cooking day: from now on every replan starts from the current time."""
    from django.utils import timezone

    meal.started_at = timezone.now()
    meal.save(update_fields=['started_at', 'updated_at'])
    return meal


def stop_cooking(meal, reset=False):
    meal.started_at = None
    meal.save(update_fields=['started_at', 'updated_at'])
    if reset:
        MealStep.objects.filter(meal_dish__meal=meal).update(started_at=None, done_at=None)
    touch(meal)
    return meal


def set_step_progress(step, state, by=None):
    """Mark a step as under way, done, or not started (to undo a mistaken tick). `by` is the cook who ticked it
    from their own link; None is the host on the Cook tab."""
    from django.utils import timezone

    now = timezone.now()
    if state == 'started':
        step.started_at, step.done_at, step.start_assumed = now, None, False
    elif state == 'done':
        step.done_at = now
        if step.started_at is None:
            step.started_at = now - timedelta(minutes=step.duration)  # Ticked straight off: assume it took as planned.
            step.start_assumed = True
    elif state == 'not_started':
        step.started_at = step.done_at = None
        step.start_assumed = False
    else:
        raise ActionError('Progress must be started, done or not_started', 'state')
    step.ticked_by = by
    step.save(update_fields=['started_at', 'done_at', 'start_assumed', 'ticked_by'])
    touch(step.meal_dish.meal)
    return step


@transaction.atomic
def set_extra(md, data):
    """Adds an ingredient to a dish in this meal, or changes the amount of one already added (by name). An amount of
    0 takes it off. With `instead_of`, it replaces a recipe ingredient for this meal ("Penne" instead of "Dried
    pasta"), with the recipe's amount unless one is given. Returns the extra, or None when taken off."""
    name = as_text(data.get('name'), 'name', 80)
    replaces = as_text(data.get('instead_of') or '', 'instead_of', 80, required=False)
    if replaces:
        recipe = md.dish.ingredients.filter(name__iexact=replaces).first() if md.dish else None
        if recipe is None:
            names = ', '.join(md.dish.ingredients.values_list('name', flat=True)) if md.dish else ''
            raise ActionError(f'{md.name} has no ingredient called "{replaces}". It has: {names or "none"}', 'instead_of')
        replaces = recipe.name
        if data.get('amount') in (None, ''):
            data = {**data, 'amount': 0, 'unit': recipe.unit}  # 0: the same as the recipe's, worked out on the list.
    unit = data.get('unit') or ''
    if unit not in ('g', 'ml', ''):
        raise ActionError('Unit must be g, ml or blank (a number of items)', 'unit')
    amount = as_decimal(data.get('amount', 1), 'amount', Decimal('0'))
    extra = md.extras.filter(name__iexact=name).first()
    if amount == 0 and not replaces:
        if extra:
            extra.delete()
        touch(md.meal)
        return None
    if extra is None:
        order = (md.extras.aggregate(m=Max('order'))['m'] or 0) + 1
        extra = MealIngredient(meal_dish=md, order=order, name=name)
    extra.amount, extra.unit, extra.replaces = amount, unit, replaces
    extra.save()
    touch(md.meal)
    return extra


def remove_extra(extra):
    meal = extra.meal_dish.meal
    extra.delete()
    touch(meal)
