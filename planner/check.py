"""An independent check of a finished plan: does it keep every rule? It doesn't trust the scheduler, it only reads
its input and its result, so a bug in the scheduler (or in how a rule was modelled) shows up here as a broken rule.
Used by the stress test (meals/stress.py) and its tests."""
from collections import defaultdict

from .kinds import HOLDS, TEMPS
from .solver import MINOR_JUGGLE, MINOR_OVER, WARM_GAP, WARM_MAX, juggling, temps_clash, unavailable
from .types import SAFE_HOT_HOLD, PlanInput


def _overlap(a_start, a_end, b_start, b_end):
    return a_start < b_end and b_start < a_end


def check_plan(data: PlanInput, result) -> list[str]:
    """Every broken rule, in words. An empty list means the plan keeps them all."""
    if result['status'] == 'impossible':
        return [] if not result['tasks'] else ['An impossible plan still has tasks']
    broken = []
    steps = {s.id: s for s in data.steps}
    units = {u.id: u for u in data.units}
    tasks = {t['step']: t for t in result['tasks']}
    delay = result.get('delay', 0)
    stretched = result['status'] in ('stretched', 'late')

    def over(step_id):
        return tasks[step_id].get('over', 0) if step_id in tasks else 0

    missing = set(steps) - set(tasks)
    if missing:
        broken.append(f'Steps missing from the plan: {sorted(missing)}')
    for step_id, t in tasks.items():
        step = steps.get(step_id)
        if step is None:
            broken.append(f'A task for a step that is not in the meal: {step_id}')
            continue
        label = f'{step.dish_name}: {step.name}'
        if t['end'] - t['start'] != step.duration:
            broken.append(f'{label} lasts {t["end"] - t["start"]} minutes, not {step.duration}')
        if t['start'] < data.earliest:
            broken.append(f'{label} starts more than 12 hours before serving')
        if step.pinned_start is not None and t['start'] != step.pinned_start:
            broken.append(f'{label} was fixed at {step.pinned_start} but starts at {t["start"]}')
        for other in step.starts_after:
            if other in tasks and t['start'] < tasks[other]['start']:
                broken.append(f'{label} (a later batch) starts before the batch before it')
        for link in step.after:
            prev = tasks.get(link.step)
            if prev is None:
                continue
            gap = t['start'] - prev['end']
            if gap < link.min_gap:
                broken.append(f'{label} starts {-gap} minutes before "{prev["name"]}" has finished')
            if link.max_gap is not None and gap > link.max_gap + over(link.step):
                broken.append(f'"{prev["name"]}" waits {gap} minutes for {label}; it can wait {link.max_gap}')
        if not stretched and t.get('over', 0) > MINOR_OVER:
            broken.append(f'{label} waits {t["over"]} minutes too long in a plan that says it works')
        if step.final:
            served = delay + step.serve
            wait = served - t['end']
            if wait < 0:
                broken.append(f'{label} finishes {-wait} minutes after it is served')
            limit = step.hold_after + over(step_id)
            if wait > limit:
                broken.append(f'{label} is ready {wait} minutes before serving; it can wait {limit}')
            if step.hold_after < SAFE_HOT_HOLD and wait > SAFE_HOT_HOLD:
                broken.append(f'{label} sits out for {wait} minutes, more than the 2-hour food safety limit')
        # Appliances.
        unit = units.get(t.get('unit')) if t.get('unit') else None
        if step.appliance or step.appliance_kind:
            if unit is None:
                broken.append(f'{label} needs {step.appliance_kind or "an appliance"} but has none')
            elif step.appliance and unit.appliance != step.appliance:
                broken.append(f'{label} was given {step.appliance} but uses {unit.appliance}')
            elif not step.appliance and unit.kind != step.appliance_kind:
                broken.append(f'{label} needs {step.appliance_kind} but uses {unit.kind}')
            elif unit.kind in TEMPS and step.temp_min is not None and step.temp_min > unit.max_temp:
                broken.append(f'{label} needs {step.temp_min}°C; {unit.name} only goes to {unit.max_temp}')
        elif unit is not None:
            broken.append(f'{label} needs no appliance but was put on {unit.name}')
        # People.
        for seg in t['segments']:
            if data.chefs and not seg.get('chef'):
                broken.append(f'{label} has a hands-on moment with nobody doing it')
            if step.pinned_chef and seg.get('chef') and seg['chef'] != step.pinned_chef:
                broken.append(f'{label} was given to {step.pinned_chef} but {seg["chef_name"]} does it')
            chef = next((c for c in data.chefs if c.id == seg.get('chef')), None)
            if chef and not chef.can(step.skill):
                broken.append(f'{label} is done by {chef.name}, who isn\'t ticked for {step.skill}')
        if t.get('kept_hot') and not t['end'] <= t['warm_from'] <= t['end'] + WARM_GAP:
            broken.append(f'{label} goes in to keep warm at {t["warm_from"]}, not as it\'s finished at {t["end"]}')

    # Nothing in an appliance beyond its space; one temperature at a time in an oven or air fryer.
    by_unit = defaultdict(list)
    for t in tasks.values():
        if t.get('unit') and t['step'] in steps:
            by_unit[t['unit']].append(t)
    warm = defaultdict(list)  # oven unit id -> (start, end, name) of food kept warm in it
    for t in tasks.values():
        if t.get('kept_in') in units:
            warm[t['kept_in']].append((t['warm_from'], t['kept_until'], t['name']))
    for unit_id in set(by_unit) | set(warm):
        items = by_unit.get(unit_id, [])
        unit = units[unit_id]
        room = unit.capacity if unit.kind in HOLDS else 1
        moments = [t['start'] for t in items] + [a for a, _, _ in warm[unit_id]]
        for moment in moments:
            used = sum(steps[o['step']].trays if unit.kind in HOLDS else 1
                       for o in items if o['start'] <= moment < o['end'])
            used += sum(1 for a, b, _ in warm[unit_id] if a <= moment < b)
            if used > room:
                broken.append(f'{unit.name} holds {used} at {moment}, more than its {room}')
                break
        for a, b, name in warm[unit_id]:
            for t in items:
                temp = steps[t['step']].temp_min
                if temp is not None and temp > WARM_MAX and _overlap(a, b, t['start'], t['end']):
                    broken.append(f'{unit.name} keeps "{name}" warm while "{t["name"]}" cooks at {temp}°C')
        if unit.kind in TEMPS:
            for i, a in enumerate(items):
                for b in items[i + 1:]:
                    if _overlap(a['start'], a['end'], b['start'], b['end']) and temps_clash(
                            steps[a['step']], steps[b['step']], data.temp_tolerance):
                        broken.append(f'{unit.name} is needed at two temperatures at once: "{a["name"]}" and "{b["name"]}"')

    # Each cook does one thing at a time, or two when both are at an appliance; only when they're free; and only a
    # little of two at once in a plan that says it works.
    by_chef = defaultdict(list)
    for t in tasks.values():
        at_appliance = bool(steps[t['step']].appliance or steps[t['step']].appliance_kind) if t['step'] in steps else True
        for seg in t['segments']:
            if seg.get('chef'):
                by_chef[seg['chef']].append((seg['start'], seg['end'], t['name'], at_appliance))
    chefs = {c.id: c for c in data.chefs}
    for chef_id, items in by_chef.items():
        name = chefs[chef_id].name
        for i, (a0, a1, an, aa) in enumerate(items):
            for b0, b1, bn, ba in items[i + 1:]:
                if _overlap(a0, a1, b0, b1) and not (aa or ba):
                    broken.append(f'{name} has two hands-on jobs away from an appliance at once: "{an}" and "{bn}"')
        for moment in sorted({a0 for a0, _, _, _ in items}):
            inside = [n for a0, a1, n, _ in items if a0 <= moment < a1]
            if len(inside) > 2:
                broken.append(f'{name} has {len(inside)} things at once at {moment}: {inside}')
                break
        if not stretched and juggling([{'start': a0, 'end': a1} for a0, a1, _, _ in items]) > MINOR_JUGGLE:
            broken.append(f'{name} does two things at once for too long in a plan that says it works')
        for a, b in unavailable(chefs[chef_id], data):
            for s0, s1, job, _ in items:
                if _overlap(s0, s1, a, b):
                    broken.append(f'{name} does "{job}" when they are not free')

    # Warmers: no more dishes kept hot at once than they hold.
    room = sum(u.capacity for u in data.units if u.kind == 'warmer')
    hot = [(t['warm_from'], delay + steps[t['step']].serve) for t in tasks.values() if t.get('kept_in') == 'warmer']
    for start, _ in hot:
        inside = sum(1 for a, b in hot if a <= start < b)
        if inside > room:
            broken.append(f'{inside} dishes kept hot at once; the warmers hold {room}')
            break
    return broken
