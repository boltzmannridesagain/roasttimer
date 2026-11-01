"""The chat's tools. Each one calls the same edit actions the screens use (ground rule 2), so the chat can't
do anything a person couldn't, and the same checks and messages apply. A tool returns a small JSON result
for the model and a short note for people ("Added Carrots, 500 g")."""
from decimal import ROUND_DOWN, Decimal

from core import actions as kitchen
from core.api import ActionError
from meals import actions as meals
from planner.kinds import COOKING, KIND_KEYS
from meals.planning import build_plan, clock, minutes_from_serve
from meals.shopping import shopping_list
from recipes import actions as recipes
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
    dict(name='apply_template', description='Add a meal template\'s dishes at quantities '
         'for the number of people. Dishes already in the meal are skipped.',
         inputSchema=_schema({'template_id': INT}, ['template_id'])),
    dict(name='add_dish', description='Add a dish from the library. Leave out quantity for the usual amount for '
         'the number of people. course_id puts it in a course (leave out: served at the meal\'s time).',
         inputSchema=_schema({'dish_id': INT, 'quantity': NUM, 'course_id': INT}, ['dish_id'])),
    dict(name='update_dish', description='Move a dish in this meal to a course (course_id; null: the meal\'s own '
         'time), or make it ahead (made_ahead true: the day before or earlier the same day; only for dishes the meal shows '
         '"can be made ahead"; false to make it as part of the plan).',
         inputSchema=_schema({'meal_dish_id': INT, 'course_id': {'type': ['integer', 'null']},
                              'made_ahead': {'type': 'boolean'}}, ['meal_dish_id'])),
    dict(name='add_ingredient', description='Add an ingredient to one dish in this meal, on top of its recipe, for '
         'the shopping list: what the person likes to put in (keep any brand names they give), a main ingredient the '
         'recipe is missing, or (with instead_of) the kind they want in place of a general recipe ingredient, e.g. '
         '"Penne" instead_of "Dried pasta". amount is for the whole meal as bought (g, ml, or a number of items with '
         'unit ""); with instead_of it can be left out to keep the recipe\'s amount. Use it again to change the amount; '
         'amount 0 takes it off.',
         inputSchema=_schema({'meal_dish_id': INT, 'name': STR, 'amount': NUM,
                              'unit': {'type': 'string', 'enum': ['g', 'ml', '']},
                              'instead_of': {'type': 'string', 'description': 'A recipe ingredient this replaces, by its name.'}},
                             ['meal_dish_id', 'name'])),
    dict(name='set_course', description='Add a course (a serving time: starter, main, dessert; or a wave of food at a '
         'party or buffet), or change one (give course_id). Dishes in no course are served at the meal\'s own time.',
         inputSchema=_schema({'course_id': INT, 'name': STR, 'serve_at': TIME})),
    dict(name='remove_course', description='Remove a course; its dishes are served at the meal\'s own time.',
         inputSchema=_schema({'course_id': INT}, ['course_id'])),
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
             'skill': STR, 'appliance_kind': {'type': 'string', 'enum': [''] + COOKING},
             'temp_min': INT, 'temp_max': INT, 'pinned_start': {'type': ['string', 'null']},
             'pinned_chef': {'type': ['integer', 'null']}, 'pinned_appliance': {'type': ['integer', 'null']},
             'day_before': {'type': 'boolean', 'description': 'Done ahead (the day before or earlier the same day), so not in the plan.'},
         }, ['step_id'])),
    dict(name='add_step', description='Add a step to a dish in this meal (for example "Reheat the soup", or a step '
         'they do differently). It goes at the end of the dish, after its other steps.',
         inputSchema=_schema({
             'meal_dish_id': INT, 'name': STR, 'duration': INT, 'appliance_kind': {'type': 'string', 'enum': [''] + COOKING},
             'temp_min': INT, 'temp_max': INT, 'hands_on': {'type': 'string', 'enum': ['all', 'ends']},
             'attend_start': INT, 'attend_end': INT, 'hold_after': INT, 'skill': STR, 'day_before': {'type': 'boolean'},
         }, ['meal_dish_id', 'name', 'duration'])),
    dict(name='add_chef', description='Add someone to the household and to this meal, with their skills and when '
         'they\'re free.', inputSchema=_schema({'name': STR, 'skills': SKILLS, 'windows': WINDOWS}, ['name'])),
    dict(name='update_chef', description='Rename a chef or change their skills (for every meal).',
         inputSchema=_schema({'chef_id': INT, 'name': STR, 'skills': SKILLS}, ['chef_id'])),
    dict(name='set_chef_availability', description='Put a household chef on this meal (if not already) and set '
         'when they\'re free for it.', inputSchema=_schema({'chef_id': INT, 'windows': WINDOWS}, ['chef_id'])),
    dict(name='remove_chef_from_meal', description='Someone isn\'t cooking this meal after all.',
         inputSchema=_schema({'chef_id': INT}, ['chef_id'])),
    dict(name='add_appliance', description='Add an appliance to the kitchen. count = number of identical ones '
         '(hob rings); capacity = how many it holds at once (oven shelves, air fryer baskets, barbecue grill spaces, '
         'dishes in a warming drawer or hot cupboard). A warmer lets cooked food be kept hot for longer.',
         inputSchema=_schema({'kind': {'type': 'string', 'enum': KIND_KEYS}, 'name': STR,
                              'count': INT, 'capacity': INT, 'is_fan': {'type': 'boolean'}, 'max_temp': INT}, ['kind'])),
    dict(name='update_appliance', description='Change a kitchen appliance.',
         inputSchema=_schema({'appliance_id': INT, 'name': STR, 'count': INT, 'capacity': INT,
                              'is_fan': {'type': 'boolean'}, 'max_temp': INT}, ['appliance_id'])),
    dict(name='remove_appliance', description='Take an appliance out of the kitchen.',
         inputSchema=_schema({'appliance_id': INT}, ['appliance_id'])),
    dict(name='create_dish', description='Add a dish to the household\'s own recipes when nothing in the library fits, '
         'and add it to this meal. Give realistic steps with typical cooking times; '
         'temperatures are FAN oven (packets\' conventional temperature minus 20). Say in your reply that the times are '
         'your estimate and should be checked against the packet.',
         inputSchema=_schema({
             'name': STR,
             'category': {'type': 'string', 'description': 'One of the category keys listed, or a new category name '
                          '(it becomes one of the household\'s own).'},
             'unit': {'type': 'string', 'enum': ['g', 'ml', 'each']},
             'per_person': {'type': 'number', 'description': 'Usual amount per person, in the unit.'},
             'description': STR,
             'quantity': {'type': 'number', 'description': 'Amount for this meal, in the unit. Leave out for per_person x people.'},
             'ingredients': {'type': 'array', 'description': 'What to buy, per person: every main ingredient (not water). '
                             'Leave out what nobody buys specially only if it is salt or pepper.',
                             'items': {'type': 'object', 'required': ['name', 'per_person', 'unit'], 'properties': {
                                 'name': STR, 'per_person': NUM, 'unit': {'type': 'string', 'enum': ['g', 'ml', '']}}}},
             'steps': {'type': 'array', 'items': {'type': 'object', 'required': ['name', 'minutes'], 'properties': {
                 'name': STR, 'minutes': INT,
                 'appliance': {'type': 'string', 'enum': [''] + COOKING},
                 'temp_min': INT, 'temp_max': INT,
                 'hands_on': {'type': 'string', 'enum': ['all', 'ends'],
                              'description': '"ends" when someone is only needed to start and finish it (most oven food).'},
                 'attend_start': INT, 'attend_end': INT, 'attend_mid': {'type': 'integer', 'description': 'Minutes halfway, e.g. turning.'},
                 'skill': STR, 'can_wait': {'type': 'integer', 'description': 'Minutes it stays good once done.'},
                 'per_tray': {'type': 'number', 'description': 'How much (in the unit) fits on one oven shelf, air fryer basket or barbecue grill space.'},
             }}},
         }, ['name', 'category', 'unit', 'per_person', 'ingredients', 'steps'])),
    dict(name='update_dish_step', description='Correct a step of one of the household\'s own dishes (e.g. the person '
         'gives the time on the packet). Changes it for future meals; use update_step for this meal\'s copy too.',
         inputSchema=_schema({'dish_step_id': INT, 'name': STR, 'duration': INT, 'temp_min': INT, 'temp_max': INT,
                              'hold_after': INT, 'per_tray': NUM}, ['dish_step_id'])),
    dict(name='ask_question', description='Ask the person up to 3 questions at once, shown together on one card: each '
         'with tick boxes (multiple) or a single choice, plus "Something else" with a text box. Use it when the request is '
         'too vague to plan (you don\'t know what food they want) or a missing fact changes the plan a lot. Your turn ends here: the answers '
         'come back as this tool\'s result.',
         inputSchema=_schema({'questions': {'type': 'array', 'minItems': 1, 'maxItems': 3, 'items': {
             'type': 'object', 'required': ['question', 'options'], 'properties': {
                 'question': STR,
                 'options': {'type': 'array', 'items': STR, 'maxItems': 12, 'description': '2 to 12 short suggestions.'},
                 'multiple': {'type': 'boolean', 'description': 'True to let them pick several.'},
                 'allow_other': {'type': 'boolean', 'description': 'Offer "Something else" with a text box (default true).'},
             }}}}, ['questions'])),
    dict(name='undo_last_change', description='Put the meal back exactly as it was before one of your earlier replies '
         'changed it (the latest one not yet undone): its dishes, amounts, steps, serve time, people and who\'s cooking. '
         'Call it again to go one more reply back. Changes to the kitchen, the household\'s chefs and recipes stay.',
         inputSchema=_schema()),
    dict(name='build_plan', description='Work out the timings for the meal as it now stands. Always call this after '
         'changing anything, before telling the person about times.', inputSchema=_schema()),
    dict(name='shopping_list', description='What to buy for the meal.', inputSchema=_schema()),
]


def _added(md):
    """A dish just added, with its recipe's ingredients by name, so the same reply can add to them or name the kind
    (instead_of) without waiting for the next message's meal summary."""
    return {'meal_dish_id': md.id, 'name': md.name, 'quantity': float(md.quantity), 'unit': md.unit,
            'ingredients': [i.name for i in md.dish.ingredients.all()] if md.dish else [],
            'check': 'If their message names a kind of any of these ingredients (a pasta shape, a cut of meat), use '
                     'add_ingredient with instead_of now.'}


def _qty(quantity, unit):
    q = float(quantity)
    if unit == 'g' and q >= 1000:
        return f'{q / 1000:g} kg'
    if unit == 'ml' and q >= 1000:
        return f'{q / 1000:g} litres'
    return f'{q:g}' if unit == 'each' else f'{q:g} {unit}'.strip()


def plan_summary(meal, plan):
    """The plan as the model sees it: status, start, problems, explanations and every step with clock times."""
    suggestions = [{'make_ahead_meal_dish_ids': s['dishes'], 'says': s['text']} for s in plan.get('suggestions', [])]
    if plan['status'] == 'impossible':
        return {'status': 'impossible', 'problems': [p['message'] + (' ' + p['suggestion'] if p['suggestion'] else '')
                                                     for p in plan['problems']],
                **({'what_would_fix_it': suggestions} if suggestions else {})}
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
        if t.get('kept_hot'):
            line += ' (then kept hot in the warmer)'
        steps.append(line)
    return {
        'status': plan['status'],
        'start': clock(meal, plan['start']),
        'serve': plan.get('ready_at') or clock(meal, 0),
        'problems': [p['message'] + (' ' + p['suggestion'] if p['suggestion'] else '') for p in plan['problems']],
        'explanation': [e.get('text', '') for e in plan['explanation']],
        'oven': [f'{clock(meal, r["at"])} {r["text"]}' for r in plan['reminders']],
        **({'oven_temperatures': 'Step temperatures above are fan; the oven lines are what to set each oven to, so a '
                                 'conventional oven is set 20°C higher (' + ', '.join(conventional) + ').'}
           if (conventional := sorted({o['unit_name'] for o in plan.get('oven_settings', []) if not o.get('fan')})) else {}),
        'steps': steps,
        'courses': [f'{c["clock"]} {c["name"]}' for c in plan.get('courses', [])],
        'day_before': [f'{d["dish_name"]}: ' + ', '.join(s['name'] for s in d['steps']) + f' ({d["minutes"]} min)'
                       for d in plan.get('day_before', [])],
        **({'what_would_fix_it': suggestions} if suggestions else {}),
        'hands_on_minutes': {c['name']: c['minutes'] for c in plan['chefs']},
        'jobs_by_chef': {c['name']: [f'{clock(meal, i["start"])} {i["name"]}' + (f' ({i["part"]})' if i['part'] != 'all' else '')
                                     + (' [not ticked for this]' if i.get('unskilled') else '')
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
        return {'added': [_added(md) for md in added]}, ('Added ' + ', '.join(names)) if names else None
    if name == 'add_dish':
        md = meals.add_dish(meal, args.get('dish_id'), args.get('quantity'), args.get('course_id'))
        where = f' for {md.course.name.lower()}' if md.course else ''
        return _added(md), f'Added {md.name} ({_qty(md.quantity, md.unit)}){where}'
    if name == 'update_dish':
        md = meals.get_meal_dish(household, args.get('meal_dish_id'))
        if md.meal_id != meal.id:
            raise ActionError('That dish is in a different meal')
        data = {}
        if 'course_id' in args:
            data['course'] = args['course_id']
        if 'made_ahead' in args:
            data['made_ahead'] = args['made_ahead']
        meals.update_meal_dish(md, data)
        md.refresh_from_db()
        notes = []
        if 'course_id' in args:
            notes.append(f'{md.name}: served with {md.course.name.lower()}' if md.course else f'{md.name}: served at the meal\'s time')
        if 'made_ahead' in args:
            notes.append(f'{md.name}: made ahead' if md.made_ahead else f'{md.name}: made as part of the plan')
        return {'ok': True}, '; '.join(notes) or None
    if name == 'add_ingredient':
        md = meals.get_meal_dish(household, args.get('meal_dish_id'))
        if md.meal_id != meal.id:
            raise ActionError('That dish is in a different meal')
        extra = meals.set_extra(md, args)
        if extra is None:
            return {'ok': True}, f'{md.name}: took off {args.get("name")}'
        if extra.replaces:
            return {'ok': True}, f'{md.name}: {extra.name} instead of {extra.replaces.lower()}'
        return {'ok': True}, f'{md.name}: added {extra.name} ({_qty(extra.amount, extra.unit)})'
    if name == 'set_course':
        course = meals.get_course(meal, args.pop('course_id')) if args.get('course_id') else None
        course = meals.save_course(meal, args, course)
        return {'course_id': course.id}, f'{course.name} at {clock(meal, minutes_from_serve(meal, course.serve_at))}'
    if name == 'remove_course':
        course = meals.get_course(meal, args.get('course_id'))
        course_name = course.name
        meals.remove_course(course)
        return {'ok': True}, f'Removed the {course_name.lower()} course'
    if name == 'add_step':
        md = meals.get_meal_dish(household, args.pop('meal_dish_id', None))
        if md.meal_id != meal.id:
            raise ActionError('That dish is in a different meal')
        step = meals.add_step(md, args)
        return {'step_id': step.id}, f'{md.name}: added "{step.name}"'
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
    if name == 'create_dish':
        return create_dish(meal, args)
    if name == 'update_dish_step':
        step = recipes.update_dish_step(recipes.get_dish_step(household, args.pop('dish_step_id', None)), args)
        return {'ok': True}, f'Updated "{step.name}" in {step.dish.name} (your recipes)'
    if name == 'undo_last_change':
        from meals import snapshots

        snapshot = snapshots.undo(meal)
        if snapshot is None:
            raise ActionError('There\'s nothing of yours to undo in this meal')
        return ({'undone': snapshot.changes, 'was_asked': snapshot.label, 'more_to_undo': snapshots.latest(meal) is not None},
                'Undone: ' + ('; '.join(snapshot.changes) or 'your earlier changes'))
    if name == 'build_plan':
        meal.refresh_from_db()
        return plan_summary(meal, build_plan(meal)), None
    if name == 'shopping_list':
        return {'items': [f'{i["shown"]} {i["name"]}' for i in shopping_list(meal)]}, None
    raise ActionError(f'There is no tool called {name}')


# Appliances that cook on their own once started: someone's needed only to start and finish.
LOOKS_AFTER_ITSELF = {'oven', 'microwave', 'air_fryer', 'slow_cooker', 'pressure_cooker', 'rice_cooker'}
EDIT_TOOLS = {s['name'] for s in SPECS} - {'build_plan', 'shopping_list', 'ask_question'}


def create_dish(meal, args):
    """A new dish in the household's recipes, from the model's estimate, added to the meal."""
    from django.db import transaction

    steps = args.get('steps') or []
    if not steps:
        raise ActionError('A dish needs at least one step')
    with transaction.atomic():
        fields = {k: args[k] for k in ('name', 'category', 'unit', 'per_person', 'description') if k in args}
        dish = recipes.create_dish(meal.household, {**fields, 'new_category': True})
        dish.added_by_chat = True
        dish.tips = 'Added by the chat: times are its estimate from typical cooking times. Check the packet or recipe.'
        dish.round_to = 1 if dish.unit == 'each' else 50
        dish.save()
        for spec in steps:
            data = {'name': spec.get('name'), 'duration': spec.get('minutes'), 'appliance_kind': spec.get('appliance') or '',
                    'hold_after': spec.get('can_wait', 10)}
            for key in ('temp_min', 'temp_max', 'attend_start', 'attend_end', 'attend_mid', 'per_tray', 'skill'):
                if spec.get(key) not in (None, ''):
                    data[key] = spec[key]
            if spec.get('hands_on'):
                data['hands_on'] = spec['hands_on']
            elif data['appliance_kind'] in LOOKS_AFTER_ITSELF:
                data.update(hands_on='ends', attend_start=data.get('attend_start', 2), attend_end=data.get('attend_end', 2))
            if 'skill' not in data:
                data['skill'] = {'oven': 'oven', 'hob': 'hob'}.get(data['appliance_kind'], 'mix')
            recipes.add_dish_step(dish, data)
        per = Decimal(str(dish.per_person)) or Decimal(1)
        # Per unit of the dish, rounded down so a meal's total doesn't tip over into an extra pack when rounded up.
        recipes.set_ingredients(dish, [
            {'name': i.get('name'), 'amount': float((Decimal(str(i.get('per_person') or 0)) / per).quantize(Decimal('0.0001'), ROUND_DOWN)),
             'unit': i.get('unit') or '',
             'round_to': 25 if (i.get('unit') or '') in ('g', 'ml') else 1}
            for i in (args.get('ingredients') or []) if i.get('name') and float(i.get('per_person') or 0) > 0])
        md = meals.add_dish(meal, dish.id, args.get('quantity'))
    return ({'dish_id': dish.id, 'meal_dish_id': md.id, 'quantity': float(md.quantity), 'unit': md.unit,
             'steps': [{'dish_step_id': st.id, 'name': st.name, 'minutes': st.duration} for st in dish.steps.all()]},
            f'Added {dish.name} to your recipes (estimated times) and to the meal ({_qty(md.quantity, md.unit)})')


def dish_library(household):
    from django.db.models import Q

    return Dish.objects.filter(Q(household=None) | Q(household=household)).order_by('household', 'order')
