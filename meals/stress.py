"""The planner stress test: many random meals, from a tiny flat kitchen to a catering-sized one, one cook or four,
2 to 40 people, one serving or several courses, things made ahead. Each is planned and the plan is checked by
planner.check (which doesn't trust the scheduler). Nothing is kept: every meal is built in a transaction that's
rolled back. Run it with `manage.py plan_stress`.

What it measures: how long planning takes (and for which meals it's slow), plans that break a rule (bugs), and
how often meals come out tight, late or impossible, with the problems given, so the odd ones can be looked at."""
import random
import time
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from core.households import create_household
from core.models import Appliance, Chef, Skill
from planner.check import check_plan
from planner.solver import solve
from recipes.models import Dish, MealTemplate

from . import actions
from .planning import describe, plan_input, suggest_made_ahead


class Rollback(Exception):
    pass


# Kitchens people really have. Each is a list of (kind, name, count, capacity, extra).
KITCHENS = {
    'tiny flat': [('oven', 'Small oven', 1, 2, {'max_temp': 220}), ('hob', 'Hob', 2, 1, {}), ('microwave', 'Microwave', 1, 1, {})],
    'standard': [('oven', 'Oven', 1, 3, {}), ('hob', 'Hob', 4, 1, {}), ('grill', 'Grill', 1, 1, {}),
                 ('microwave', 'Microwave', 1, 1, {})],
    'no oven': [('hob', 'Hob', 2, 1, {}), ('air_fryer', 'Air fryer', 1, 2, {'max_temp': 200}), ('microwave', 'Microwave', 1, 1, {}),
                ('slow_cooker', 'Slow cooker', 1, 1, {})],
    'gadgets': [('oven', 'Oven', 1, 3, {}), ('hob', 'Hob', 4, 1, {}), ('air_fryer', 'Air fryer', 1, 2, {'max_temp': 200}),
                ('slow_cooker', 'Slow cooker', 1, 1, {}), ('rice_cooker', 'Rice cooker', 1, 1, {}), ('grill', 'Grill', 1, 1, {})],
    'double oven': [('oven', 'Main oven', 1, 3, {}), ('oven', 'Top oven', 1, 2, {'is_fan': False}), ('hob', 'Hob', 5, 1, {}),
                    ('grill', 'Grill', 1, 1, {}), ('microwave', 'Microwave', 1, 1, {})],
    'garden party': [('oven', 'Oven', 1, 3, {}), ('hob', 'Hob', 4, 1, {}), ('bbq', 'Barbecue', 1, 6, {}),
                     ('grill', 'Grill', 1, 1, {}), ('microwave', 'Microwave', 1, 1, {})],
    'catering': [('oven', 'Oven', 2, 4, {}), ('hob', 'Range', 6, 1, {}), ('warmer', 'Hot cupboard', 1, 6, {}),
                 ('deep_fryer', 'Fryer', 1, 2, {}), ('grill', 'Salamander', 1, 2, {}), ('microwave', 'Microwave', 1, 1, {})],
}
NAMES = ['You', 'Sam', 'Alex', 'Jo']


def kitchen_for(rng, name, household):
    household.appliances.all().delete()
    for order, (kind, label, count, capacity, extra) in enumerate(KITCHENS[name]):
        Appliance.objects.create(household=household, kind=kind, name=label, count=count, capacity=capacity,
                                 order=order, **extra)
    if rng.random() < 0.15 and name not in ('catering',):  # Some homes have a warming drawer.
        Appliance.objects.create(household=household, kind='warmer', name='Warming drawer', capacity=2, order=20)


def cooks_for(rng, household, serve_at, n):
    """n cooks: the first can do anything; helpers can do some things and may only be free for part of the time."""
    household.chefs.all().delete()
    skills = list(Skill.objects.filter(household=None))
    chefs = []
    for i in range(n):
        chef = Chef.objects.create(household=household, name=NAMES[i], order=i)
        if i == 0 or rng.random() < 0.3:
            chef.skills.set(skills)
        else:
            chef.skills.set(rng.sample(skills, rng.randint(2, len(skills) - 1)))
        windows = []
        if i and rng.random() < 0.5:  # A helper who arrives later, or has to leave.
            if rng.random() < 0.6:
                windows = [{'from': (serve_at - timedelta(minutes=rng.choice([30, 60, 90, 120]))).isoformat(), 'to': None}]
            else:
                windows = [{'from': None, 'to': (serve_at - timedelta(minutes=rng.choice([20, 45, 60]))).isoformat()}]
        chefs.append((chef, windows))
    return chefs


def usable(dish, kinds):
    return all(not s.appliance_kind or s.appliance_kind in kinds for s in dish.steps.all())


def menu_for(rng, meal, kinds, dishes, templates):
    """A template (as people often start from one) or a random spread of dishes, then sometimes courses and
    dishes made ahead. Dishes needing kit the kitchen hasn't got are left out (that's a clear message, not a test)."""
    ok = [d for d in dishes if usable(d, kinds)]
    if rng.random() < 0.4:
        fits = [t for t in templates if all(usable(d, kinds) for d in t.dishes.all())]
        if fits:
            template = rng.choice(fits)
            actions.apply_template(meal, template.id)
            return f'template: {template.name}'
    by_cat = {}
    for d in ok:
        by_cat.setdefault(d.category, []).append(d)
    count = rng.choice([2, 3, 4, 5, 6, 8, 10, 12])
    picks = []
    for _ in range(count):
        cat = rng.choice(list(by_cat))
        dish = rng.choice(by_cat[cat])
        if dish not in picks:
            picks.append(dish)
    courses = []
    if len(picks) >= 3 and rng.random() < 0.3:
        gaps = [0, rng.choice([30, 40, 45]), rng.choice([80, 90, 100])][:rng.choice([2, 3])]
        for name, gap in zip(['Starter', 'Main', 'Dessert'], gaps):
            courses.append(actions.save_course(meal, {'name': name, 'serve_at': (meal.serve_at + timedelta(minutes=gap)).isoformat()}))
    for dish in picks:
        md = actions.add_dish(meal, dish.id, course=rng.choice(courses).id if courses else None)
        if dish.make_ahead and rng.random() < 0.3:
            actions.set_made_ahead(md, True)
    return f'{len(picks)} dishes' + (f' in {len(courses)} courses' if courses else '')


def one_meal(rng, index, dishes, templates, limits=None):
    kitchen = rng.choice(list(KITCHENS))
    people = rng.choice([2, 2, 4, 4, 4, 6, 6, 8, 10, 12, 20, 30, 40])
    cooks = rng.choices([1, 2, 3, 4], weights=[45, 35, 15, 5])[0]
    serve_at = timezone.make_aware(datetime(2026, 11, 8, rng.choice([8, 12, 13, 17, 18, 19, 20]), rng.choice([0, 30])))
    household = create_household(name=f'Stress {index}')
    kitchen_for(rng, kitchen, household)
    chefs = cooks_for(rng, household, serve_at, cooks)
    meal = actions.create_meal(household, {'name': f'Stress {index}', 'serve_at': serve_at.isoformat(), 'guests': people})
    for chef, windows in chefs:
        actions.set_meal_chef(meal, chef.id, windows)
    kinds = {a.kind for a in household.appliances.all()}
    menu = menu_for(rng, meal, kinds, dishes, templates)
    meal.refresh_from_db()
    began = time.perf_counter()
    data = plan_input(meal)
    for key, value in (limits or {}).items():
        setattr(data, key, value)
    result = solve(data)
    seconds = time.perf_counter() - began
    describe(meal, result)
    suggestion = suggest_made_ahead(meal, data, result['status']) if result['status'] in ('late', 'impossible') else None
    broken = check_plan(data, result)
    return {
        'n': index, 'kitchen': kitchen, 'people': people, 'cooks': cooks, 'menu': menu,
        'dishes': [d.name for d in meal.dishes.all()],
        'courses': meal.courses.count(), 'made_ahead': meal.dishes.filter(made_ahead=True).count(),
        'steps': len(data.steps), 'seconds': round(seconds, 3), 'status': result['status'],
        'delay': result.get('delay', 0), 'start': result.get('start'),
        'problems': [p['message'] for p in result['problems']], 'broken': broken,
        'kept_hot': sum(1 for t in result['tasks'] if t.get('kept_hot')),
        'kept_in_oven': sum(1 for t in result['tasks'] if t.get('kept_hot') and t.get('kept_in') != 'warmer'),
        'suggestion': suggestion and {'names': suggestion['names'], 'status': suggestion['status']},
        'over': sum(t.get('over', 0) for t in result['tasks']),
        **shape(result),
        **longest_dish(data),
        'meal_minutes': (result.get('delay', 0) + max(s.serve for s in data.steps) - result['start']) if result['tasks'] else None,
        'timing': result.get('timing', {}),
    }


def longest_dish(data):
    """The dish that takes longest on the day: its steps end to end with no gaps (prep, cooking, resting), in
    minutes. Something to compare a meal's own time with."""
    steps = {s.id: s for s in data.steps}
    done = {}

    def through(step):
        if step.id not in done:
            done[step.id] = step.duration + max((through(steps[l.step]) for l in step.after if l.step in steps), default=0)
        return done[step.id]

    best = max(data.steps, key=through, default=None)
    return {'longest_dish': best.dish_name if best else None, 'longest_dish_minutes': through(best) if best else 0}


def shape(result):
    """How a plan feels to cook, for comparing planners: minutes in the kitchen before serving, food waiting
    before serving (in all, and the longest), minutes kept warm, and minutes a cook spends on two things at once."""
    tasks = result['tasks']
    if not tasks:
        return {'in_kitchen': None, 'waiting': 0, 'longest_wait': 0, 'warm': 0, 'overlap': 0}
    finals = [t for t in tasks if t.get('final')]
    overlap = 0
    for chef in result.get('chefs', []):
        items = chef['items']
        for i, a in enumerate(items):
            for b in items[i + 1:]:
                overlap += max(0, min(a['end'], b['end']) - max(a['start'], b['start']))
    return {
        'in_kitchen': result.get('delay', 0) - result['start'],
        'waiting': sum(t['wait'] for t in finals),
        'longest_wait': max((t['wait'] for t in finals), default=0),
        'warm': sum(t['kept_until'] - (t.get('warm_from') or t['end']) for t in tasks if t.get('kept_hot')),
        'overlap': overlap,
    }


def run(count=200, seed=1, progress=None, limits=None):
    rng = random.Random(seed)
    dishes = list(Dish.objects.filter(household=None).prefetch_related('steps'))
    templates = list(MealTemplate.objects.filter(household=None).prefetch_related('dishes__steps'))
    out = []
    try:
        with transaction.atomic():
            for i in range(1, count + 1):
                out.append(one_meal(rng, i, dishes, templates, limits))
                if progress:
                    progress(out[-1])
            raise Rollback
    except Rollback:
        pass
    return out


def summary(results):
    times = sorted(r['seconds'] for r in results)

    def pct(p):
        return times[min(len(times) - 1, int(p * len(times)))] if times else 0

    by_status = {}
    for r in results:
        by_status[r['status']] = by_status.get(r['status'], 0) + 1
    return {
        'meals': len(results), 'by_status': by_status,
        'broken': sum(1 for r in results if r['broken']),
        'seconds': {'median': pct(0.5), 'p90': pct(0.9), 'p95': pct(0.95), 'max': times[-1] if times else 0},
        'slowest': sorted(results, key=lambda r: -r['seconds'])[:10],
    }
