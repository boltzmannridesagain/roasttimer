"""The chat's tools. Each one calls the same edit actions the screens use (ground rule 2), so the chat can't
do anything a person couldn't, and the same checks and messages apply. A tool returns a small JSON result
for the model and a short note for people ("Added Roast potatoes, 1.5 kg")."""
from core import actions as kitchen
from core.api import ActionError
from meals import actions as meals
from meals.planning import build_plan, clock
from meals.shopping import shopping_list
from recipes.models import Dish


def _schema(properties=None, required=()):
    return {'json': {'type': 'object', 'properties': properties or {}, 'required': list(required)}}


INT = {'type': 'integer'}
NUM = {'type': 'number'}
STR = {'type': 'string'}
TIME = {'type': 'string', 'description': 'A clock time like "17:30" on the day of the meal, or an ISO date-time.'}
WINDOWS = {'type': 'array', 'description': 'Times the chef is free. Empty list = free the whole time.',
           'items': {'type': 'object', 'properties': {'from': TIME, 'to': TIME}}}
SKILLS = {'type': 'array', 'items': STR, 'description': 'Skill keys. Leave out for "can do everything".'}

SPECS = [
    dict(name='update_meal', description='Change the meal\'s name, serve time, number of people or notes. '
         'Changing the number of people rescales every dish.',
         inputSchema=_schema({'name': STR, 'serve_at': TIME, 'guests': INT, 'notes': STR})),
    dict(name='apply_template', description='Add a standard meal\'s dishes (e.g. roast chicken dinner) at quantities '
         'for the number of people. Dishes already in the meal are skipped.',
         inputSchema=_schema({'template_id': INT}, ['template_id'])),
    dict(name='add_dish', description='Add a dish from the library. Leave out quantity for the usual amount for '
         'the number of people.', inputSchema=_schema({'dish_id': INT, 'quantity': NUM}, ['dish_id'])),
    dict(name='set_dish_quantity', description='Change how much of a dish (in its unit: g, ml or items). '
         'Its steps\' times rescale.', inputSchema=_schema({'meal_dish_id': INT, 'quantity': NUM},
                                                           ['meal_dish_id', 'quantity'])),
    dict(name='remove_dish', description='Take a dish out of the meal.',
         inputSchema=_schema({'meal_dish_id': INT}, ['meal_dish_id'])),
    dict(name='update_step', description='Change one step of a dish in this meal. pinned_start fixes its start '
         'time (null lets the plan choose); pinned_chef gives it to one chef (null: whoever is free).',
         inputSchema=_schema({
             'step_id': INT, 'name': STR, 'duration': INT, 'hold_after': INT,
             'hands_on': {'type': 'string', 'enum': ['all', 'ends']}, 'attend_start': INT, 'attend_end': INT,
             'skill': STR, 'appliance_kind': {'type': 'string', 'enum': ['', 'oven', 'hob', 'microwave', 'other']},
             'temp_min': INT, 'temp_max': INT, 'pinned_start': {'type': ['string', 'null']},
             'pinned_chef': {'type': ['integer', 'null']}, 'pinned_appliance': {'type': ['integer', 'null']},
         }, ['step_id'])),
    dict(name='add_chef', description='Add someone to the household and to this meal, with their skills and when '
         'they\'re free.', inputSchema=_schema({'name': STR, 'skills': SKILLS, 'windows': WINDOWS}, ['name'])),
    dict(name='update_chef', description='Rename a chef or change their skills (for every meal).',
         inputSchema=_schema({'chef_id': INT, 'name': STR, 'skills': SKILLS}, ['chef_id'])),
    dict(name='set_chef_availability', description='Put a household chef on this meal (if not already) and set '
         'when they\'re free for it.', inputSchema=_schema({'chef_id': INT, 'windows': WINDOWS}, ['chef_id'])),
    dict(name='remove_chef_from_meal', description='Someone isn\'t cooking this meal after all.',
         inputSchema=_schema({'chef_id': INT}, ['chef_id'])),
    dict(name='add_appliance', description='Add an appliance to the kitchen. count = number of identical ones '
         '(hob rings); capacity = oven shelves.',
         inputSchema=_schema({'kind': {'type': 'string', 'enum': ['oven', 'hob', 'microwave', 'other']}, 'name': STR,
                              'count': INT, 'capacity': INT, 'is_fan': {'type': 'boolean'}, 'max_temp': INT}, ['kind'])),
    dict(name='update_appliance', description='Change a kitchen appliance.',
         inputSchema=_schema({'appliance_id': INT, 'name': STR, 'count': INT, 'capacity': INT,
                              'is_fan': {'type': 'boolean'}, 'max_temp': INT}, ['appliance_id'])),
    dict(name='remove_appliance', description='Take an appliance out of the kitchen.',
         inputSchema=_schema({'appliance_id': INT}, ['appliance_id'])),
    dict(name='build_plan', description='Work out the timings for the meal as it now stands. Always call this after '
         'changing anything, before telling the person about times.', inputSchema=_schema()),
    dict(name='shopping_list', description='What to buy for the meal.', inputSchema=_schema()),
]


def _qty(quantity, unit):
    q = float(quantity)
    if unit == 'g' and q >= 1000:
        return f'{q / 1000:g} kg'
    if unit == 'ml' and q >= 1000:
        return f'{q / 1000:g} litres'
    return f'{q:g}' if unit == 'each' else f'{q:g} {unit}'


def plan_summary(meal, plan):
    """The plan as the model sees it: status, start, problems, explanations and every step with clock times."""
    if plan['status'] == 'impossible':
        return {'status': 'impossible', 'problems': [p['message'] + (' ' + p['suggestion'] if p['suggestion'] else '')
                                                     for p in plan['problems']]}
    steps = []
    for t in plan['tasks']:
        who = sorted({s['chef_name'] for s in t['segments'] if s.get('chef_name')})
        line = f'{clock(meal, t["start"])}-{clock(meal, t["end"])} {t["dish_name"]}: {t["name"]}'
        if t.get('unit_name'):
            line += f' [{t["unit_name"]}{" " + str(t["temp"]) + "°C" if t.get("temp") else ""}]'
        if who:
            line += f' ({", ".join(who)})'
        if t.get('pinned'):
            line += ' (fixed time)'
        steps.append(line)
    return {
        'status': plan['status'],
        'start': clock(meal, plan['start']),
        'serve': plan.get('ready_at') or clock(meal, 0),
        'problems': [p['message'] + (' ' + p['suggestion'] if p['suggestion'] else '') for p in plan['problems']],
        'explanation': [e.get('text', '') for e in plan['explanation']],
        'oven': [f'{clock(meal, r["at"])} {r["text"]}' for r in plan['reminders']],
        'steps': steps,
        'hands_on_minutes': {c['name']: c['minutes'] for c in plan['chefs']},
        'jobs_by_chef': {c['name']: [f'{clock(meal, i["start"])} {i["name"]}' + (f' ({i["part"]})' if i['part'] != 'all' else '')
                                     for i in c['items']] for c in plan['chefs']},
    }


def run(meal, name, args):
    """Runs one tool. Returns (result for the model, note for people or None)."""
    household = meal.household
    args = dict(args or {})
    if name == 'update_meal':
        before = (meal.serve_at, meal.guests)
        meals.update_meal(meal, args)
        meal.refresh_from_db()
        changes = []
        if 'serve_at' in args and meal.serve_at != before[0]:
            changes.append(f'serve at {clock(meal, 0)}')
        if 'guests' in args and meal.guests != before[1]:
            changes.append(f'{meal.guests} people')
        if 'name' in args:
            changes.append(f'called "{meal.name}"')
        return {'ok': True}, ('Meal: ' + ', '.join(changes)) if changes else None
    if name == 'apply_template':
        added = meals.apply_template(meal, args.get('template_id'))
        names = [f'{md.name} ({_qty(md.quantity, md.unit)})' for md in added]
        return {'added': [{'meal_dish_id': md.id, 'name': md.name, 'quantity': float(md.quantity), 'unit': md.unit}
                          for md in added]}, ('Added ' + ', '.join(names)) if names else None
    if name == 'add_dish':
        md = meals.add_dish(meal, args.get('dish_id'), args.get('quantity'))
        return ({'meal_dish_id': md.id, 'name': md.name, 'quantity': float(md.quantity), 'unit': md.unit},
                f'Added {md.name} ({_qty(md.quantity, md.unit)})')
    if name == 'set_dish_quantity':
        md = meals.set_dish_quantity(meals.get_meal_dish(household, args.get('meal_dish_id')), args.get('quantity'))
        return {'ok': True}, f'{md.name}: {_qty(md.quantity, md.unit)}'
    if name == 'remove_dish':
        md = meals.get_meal_dish(household, args.get('meal_dish_id'))
        dish_name = md.name
        meals.remove_dish(md)
        return {'ok': True}, f'Removed {dish_name}'
    if name == 'update_step':
        step = meals.get_meal_step(household, args.pop('step_id', None))
        if step.meal_dish.meal_id != meal.id:
            raise ActionError('That step is in a different meal')
        meals.update_step(step, args)
        return {'ok': True}, f'Changed "{step.name}"'
    if name == 'add_chef':
        chef = kitchen.add_chef(household, {'name': args.get('name'), 'skills': args.get('skills')})
        meals.set_meal_chef(meal, chef.id, args.get('windows'))
        return {'chef_id': chef.id}, f'Added {chef.name} as a chef'
    if name == 'update_chef':
        chef = kitchen.update_chef(kitchen.get_chef(household, args.pop('chef_id', None)), args)
        return {'ok': True}, f'Updated {chef.name}'
    if name == 'set_chef_availability':
        mc = meals.set_meal_chef(meal, args.get('chef_id'), args.get('windows'))
        when = 'free throughout' if not mc.windows else 'free ' + '; '.join(
            f'from {w["from"][11:16]}' * bool(w['from']) + (' ' if w['from'] and w['to'] else '') +
            f'until {w["to"][11:16]}' * bool(w['to']) for w in mc.windows)
        return {'ok': True}, f'{mc.chef.name}: {when}'
    if name == 'remove_chef_from_meal':
        chef = kitchen.get_chef(household, args.get('chef_id'))
        meals.remove_meal_chef(meal, chef.id)
        return {'ok': True}, f'{chef.name} isn\'t cooking this meal'
    if name == 'add_appliance':
        appliance = kitchen.add_appliance(household, args)
        return {'appliance_id': appliance.id}, f'Added {appliance.name} to the kitchen'
    if name == 'update_appliance':
        appliance = kitchen.update_appliance(kitchen.get_appliance(household, args.pop('appliance_id', None)), args)
        return {'ok': True}, f'Changed {appliance.name}'
    if name == 'remove_appliance':
        appliance = kitchen.get_appliance(household, args.get('appliance_id'))
        appliance_name = appliance.name
        kitchen.remove_appliance(appliance)
        return {'ok': True}, f'Removed {appliance_name} from the kitchen'
    if name == 'build_plan':
        meal.refresh_from_db()
        return plan_summary(meal, build_plan(meal)), None
    if name == 'shopping_list':
        return {'items': [f'{i["shown"]} {i["name"]}' for i in shopping_list(meal)]}, None
    raise ActionError(f'There is no tool called {name}')


EDIT_TOOLS = {s['name'] for s in SPECS} - {'build_plan', 'shopping_list'}


def dish_library(household):
    from django.db.models import Q

    return Dish.objects.filter(Q(household=None) | Q(household=household)).order_by('household', 'order')
