"""Builds the scheduler's input from a meal, runs it, and stores the plan on the meal."""
import time
from collections import defaultdict
from dataclasses import replace
from datetime import timedelta

from django.utils import timezone

from planner.solver import solve
from django.utils.dateparse import parse_datetime

from planner.kinds import HOLDS
from planner.solver import Problem, _impossible, quick_status
from planner.types import ApplianceUnit, Chef, Link, PlanInput, Step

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
    """The scheduler's input for a meal. On cooking day (`now` given): steps already done keep their real times
    and no longer hold anything up; steps under way stay where they started; nothing else starts before now."""
    dishes = list(meal.dishes.select_related('course').prefetch_related('steps__skill'))
    steps, cooking_steps = [], defaultdict(list)
    meal_steps = {}
    now_m = minutes_from_serve(meal, now) if now else None
    for md in dishes:
        serve = minutes_from_serve(meal, md.course.serve_at) if md.course else 0
        # Steps done the day before aren't in the day's plan, and nothing on the day waits for them.
        ordered = [s for s in md.steps.all() if not s.day_before]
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
            if s.appliance_kind and s.appliance_kind != 'warmer':
                cooking_steps[md.category].append(s.id)
            duration, pinned, hold = s.duration, (minutes_from_serve(meal, s.pinned_start) if s.pinned_start else None), s.hold_after
            if s.done_at:
                ended = minutes_from_serve(meal, s.done_at)
                started = minutes_from_serve(meal, s.started_at) if s.started_at else ended - s.duration
                pinned, duration, hold = started, max(1, ended - started), 24 * 60
            elif s.started_at:
                pinned = minutes_from_serve(meal, s.started_at)
                if now_m is not None and pinned + duration <= now_m:
                    duration = now_m - pinned + 1  # Running over: assume it finishes from now.
            elif now_m is not None and pinned is not None and pinned < now_m:
                pinned = None  # A fixed time that's already passed can't be kept.
            steps.append(Step(
                id=str(s.id), dish=str(md.id), dish_name=md.name, name=s.name, duration=duration,
                skill=s.skill.key if s.skill else None, skill_name=s.skill.name.lower() if s.skill else None,
                appliance_kind=s.appliance_kind or None,
                appliance=str(s.pinned_appliance_id) if s.pinned_appliance_id else None,
                trays=s.trays, temp_min=s.temp_min, temp_max=s.temp_max, attention=attention_for(s),
                hold_after=hold,
                after=[Link(str(p.id), 0, None if p.done_at else p.hold_after) for p in preds[s.id]],
                final=s.id not in needed, serve=serve,
                pinned_start=pinned,
                pinned_chef=str(s.pinned_chef_id) if s.pinned_chef_id else None,
                not_chefs=frozenset(str(c) for c in (s.not_chefs or [])),
                done=s.done_at is not None,
            ))
    for step in steps:
        category = meal_steps[int(step.id)].waits_for_category
        if category:
            step.after += [Link(str(i)) for i in cooking_steps.get(category, []) if str(i) != step.id]
    units = appliance_units(meal.household)
    steps = split_into_batches(steps, units)
    if now is not None:
        before = previous_cooks(meal)
        for step in steps:
            step.prefer_chef = before.get(step.id)
    return PlanInput(steps=steps, units=units, chefs=meal_chefs(meal, now),
                     now=minutes_from_serve(meal, now) if now else None)


def previous_cooks(meal):
    """Who had each step (or batch) in the meal's last plan, so a replan on the day can keep people's jobs."""
    out = {}
    for chef in (meal.plan or {}).get('chefs', []):
        for item in chef.get('items', []):
            out.setdefault(str(item['step']), str(chef['id']))
    return out


def split_into_batches(steps, units):
    """A step needing more trays (or baskets, or grill spaces) than any one appliance holds (100 chicken wings) is
    cooked in batches: each batch goes in and comes out on its own, and anything waiting for it waits for every batch."""
    out, batches_of = [], {}
    for step in steps:
        kind = step.appliance_kind if step.appliance is None else next((u.kind for u in units if u.appliance == step.appliance), None)
        pool = [u for u in units if u.kind == kind and (step.appliance is None or u.appliance == step.appliance)]
        room = max((u.capacity for u in pool), default=0)
        if kind not in HOLDS or not room or step.trays <= room or step.done:
            out.append(step)
            continue
        count = -(-step.trays // room)
        batches = []
        for k in range(count):
            batch = replace(step, id=step.id if k == 0 else f'{step.id}~{k + 1}', meal_step=step.id,
                            name=f'{step.name} (batch {k + 1} of {count})',
                            trays=room if k < count - 1 else step.trays - room * (count - 1),
                            pinned_start=step.pinned_start if k == 0 else None,
                            starts_after=[batches[-1].id] if batches else [], after=list(step.after))
            batches.append(batch)
        batches_of[step.id] = [b.id for b in batches]
        out.extend(batches)
    if batches_of:
        for step in out:
            links = []
            for link in step.after:
                for batch_id in batches_of.get(link.step, [link.step]):
                    links.append(Link(batch_id, link.min_gap, link.max_gap))
            step.after = links
    return out


def meal_chefs(meal, now=None):
    chefs = []
    for mc in meal.meal_chefs.select_related('chef').prefetch_related('chef__skills'):
        windows = None
        if mc.windows:
            windows = []
            for w in mc.windows:
                start = minutes_from_serve(meal, parse_datetime(w['from'])) if w.get('from') else -24 * 60
                end = minutes_from_serve(meal, parse_datetime(w['to'])) if w.get('to') else 24 * 60
                windows.append((start, end))
        if mc.away and now is not None:
            # Popped out from their phone (docs/COOKS_PLAN.md, part 4): not free from then until they're back.
            away = (minutes_from_serve(meal, parse_datetime(mc.away['from'])),
                    minutes_from_serve(meal, parse_datetime(mc.away['to'])))
            windows = without(windows or [(-24 * 60, 24 * 60)], away)
        chefs.append(Chef(id=str(mc.chef_id), name=mc.chef.name, skills={s.key for s in mc.chef.skills.all()},
                          windows=windows))
    return chefs


def without(windows, gap):
    """Free times (start, end) with a gap taken out of them."""
    a, b = gap
    out = []
    for start, end in windows:
        if end <= a or start >= b:
            out.append((start, end))
            continue
        if start < a:
            out.append((start, a))
        if b < end:
            out.append((b, end))
    return out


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
                capacity=a.capacity if a.kind in HOLDS else 1, is_fan=a.is_fan, max_temp=a.max_temp,
            ))
    return units


def clock(meal: Meal, minutes):
    return timezone.localtime(meal.serve_at + timedelta(minutes=minutes)).strftime('%H:%M')


def span(minutes):
    hours, mins = divmod(int(minutes), 60)
    if not hours:
        return f'{mins} min'
    return f'{hours} h {mins} min' if mins else f'{hours} h'


def describe(meal: Meal, result):
    """Puts clock times into the scheduler's explanation facts and its "late" message."""
    for fact in result.get('explanation', []):
        if fact['kind'] == 'start':
            fact['text'] = (f'Start at {clock(meal, fact["start"])} with "{fact["step_name"]}": '
                            f'{fact["dish_name"].lower()} takes longest, {span(fact["minutes"])} from first step to the table.')
        elif fact['kind'] == 'busiest':
            people = 'one person' if fact['people'] == 1 else f'{fact["people"]} people'
            fact['text'] = (f'Busiest half hour: {clock(meal, fact["start"])}–{clock(meal, fact["end"])}, '
                            f'with {fact["minutes"]} minutes of hands-on work for {people}.')
        elif fact['kind'] == 'early':
            if fact.get('kept_hot'):
                fact['text'] = (f'{fact["dish_name"]} will be ready {fact["minutes"]} minutes before serving: '
                                f'it\'s kept warm until then.')
            elif fact.get('hot', True):
                fact['text'] = (f'{fact["dish_name"]} will be ready {fact["minutes"]} minutes before serving: '
                                f'keep it warm (it can wait {fact["hold"]}).')
            else:
                fact['text'] = (f'{fact["dish_name"]} will be ready {fact["minutes"]} minutes before serving: '
                                f'keep it covered until then.')
    if result.get('delay'):
        result['ready_at'] = clock(meal, result['delay'])
        for problem in result['problems']:
            if problem['kind'] == 'late':
                problem['message'] = (f'Everything can\'t be ready by {clock(meal, 0)}. '
                                      f'The earliest it can all be ready is {result["ready_at"]} ({result["delay"]} minutes late).')
    return result


SUGGEST_BUDGET = 8.0  # Seconds to spend trying dishes made ahead for a meal that doesn't fit.
BETTER = {'impossible': 0, 'late': 1, 'stretched': 2, 'planned': 3}


def ahead_variant(meal: Meal, data, dishes):
    """The scheduler's input as it would be with these dishes made ahead (see actions.set_made_ahead): their early
    steps gone from the day, plus any reheating step, or extra minutes from the fridge."""
    steps = [replace(s, after=list(s.after)) for s in data.steps]
    for md in dishes:
        spec = md.dish.make_ahead
        left = [s for s in md.steps.all() if not s.day_before]
        gone = {str(s.id) for s in left[:spec['steps']]}
        kept = left[spec['steps']:]
        steps = [s for s in steps if (s.meal_step or s.id) not in gone]
        for s in steps:
            s.after = [link for link in s.after if link.step.split('~')[0] not in gone]
        if kept and spec.get('extra'):
            for s in steps:
                if (s.meal_step or s.id) == str(kept[0].id):
                    s.duration += spec['extra']
        r = spec.get('reheat')
        if r:
            ends = r['hands_on'] == 'ends'
            last = [s for s in steps if s.dish == str(md.id) and s.final]
            for s in last:
                s.final = False
            steps.append(Step(
                id=f'ahead-{md.id}', dish=str(md.id), dish_name=md.name, name=r['name'], duration=r['duration'],
                skill=r.get('skill'), appliance_kind=r.get('appliance_kind') or None, temp_min=r.get('temp_min'),
                temp_max=r.get('temp_max'), hold_after=r.get('hold_after', 15), final=True,
                serve=minutes_from_serve(meal, md.course.serve_at) if md.course else 0,
                attention=[(0, r['attend_start']), (r['duration'] - r['attend_end'], r['attend_end'])] if ends else None,
                after=[Link(s.id) for s in last]))
    return replace(data, steps=steps)


def suggest_made_ahead(meal: Meal, data, status):
    """For a meal that's late or can't be done: the fewest dishes to make ahead (most hands-on work first) that would
    make it fit, if any do. Returns a suggestion dict or None."""
    began = time.perf_counter()
    dishes = [md for md in meal.dishes.select_related('dish', 'course').prefetch_related('steps')
              if md.dish and md.dish.make_ahead and not md.made_ahead
              and any(not s.day_before for s in md.steps.all())]
    if not dishes:
        return None

    def saved(md):
        spec = md.dish.make_ahead
        return sum(s.duration if s.hands_on == 'all' else s.attend_start + s.attend_end
                   for s in [s for s in md.steps.all() if not s.day_before][:spec['steps']])

    dishes.sort(key=saved, reverse=True)
    best = quick_status(ahead_variant(meal, data, dishes))
    if BETTER[best] <= BETTER[status] or best == 'late':
        return None
    chosen = dishes
    for n in range(1, len(dishes)):  # The fewest, biggest savings first.
        if time.perf_counter() - began > SUGGEST_BUDGET:
            break
        trial = quick_status(ahead_variant(meal, data, dishes[:n]))
        if BETTER[trial] >= BETTER['stretched']:
            chosen, best = dishes[:n], trial
            break
    names = [md.name.lower() for md in chosen]
    listed = ', '.join(names[:-1]) + f' and {names[-1]}' if len(names) > 1 else names[0]
    fits = 'everything fits' if best == 'planned' else 'it can all be ready on time'
    return {'kind': 'made_ahead', 'dishes': [md.id for md in chosen], 'names': [md.name for md in chosen], 'status': best,
            'text': f'Make the {listed} ahead (the day before, or earlier in the day) and {fits}.'}


def day_before(meal: Meal):
    """What's done the day before, dish by dish, in order."""
    out = []
    for md in meal.dishes.prefetch_related('steps__skill'):
        steps = [s for s in md.steps.all() if s.day_before]
        if steps:
            out.append({'dish': md.id, 'dish_name': md.name, 'minutes': sum(s.duration for s in steps),
                        'steps': [{'step': s.id, 'name': s.name, 'duration': s.duration,
                                   'skill': s.skill.name if s.skill else None, 'done': s.done_at is not None}
                                  for s in steps]})
    return out


def warmer_reminders(result):
    """"Into the warmer" (or the oven, turned down low) moments for dishes kept hot until they're served."""
    names = {u: s['unit_name'] for s in result.get('oven_settings', []) for u in [s['unit']]}
    out = []
    for t in result.get('tasks', []):
        if t.get('kept_hot'):
            where = names.get(t.get('kept_in'))
            text = (f'Put the {t["dish_name"].lower()} in the {where.lower()} to keep warm' if where
                    else f'Put the {t["dish_name"].lower()} in the warmer')
            out.append({'at': t['warm_from'], 'text': text, 'unit': t.get('kept_in') if where else None})
    return out


def build_plan(meal: Meal, now=None):
    if now is None and meal.started_at:
        now = timezone.now()  # While cooking, every replan starts from now.
    data = plan_input(meal, now=now)
    if data.steps and not data.chefs:
        result = _impossible([Problem('chef', 'Nobody is cooking this meal yet.',
                                      suggestion='Add at least one chef to the meal.')])
    else:
        result = solve(data)
        if result['status'] in ('late', 'impossible') and now is None:
            suggestion = suggest_made_ahead(meal, data, result['status'])
            if suggestion:
                result['suggestions'] = [suggestion]
    describe(meal, result)
    result['serve_at'] = timezone.localtime(meal.serve_at).isoformat()
    result['courses'] = [{'id': c.id, 'name': c.name, 'at': minutes_from_serve(meal, c.serve_at),
                          'clock': clock(meal, minutes_from_serve(meal, c.serve_at))} for c in meal.courses.all()]
    result['day_before'] = day_before(meal)
    result['reminders'] = sorted(result.get('reminders', []) + warmer_reminders(result), key=lambda r: r['at'])
    meal.plan = result
    meal.plan_stale = False
    meal.plan_built_at = timezone.now()
    meal.save(update_fields=['plan', 'plan_stale', 'plan_built_at', 'updated_at'])
    return result
