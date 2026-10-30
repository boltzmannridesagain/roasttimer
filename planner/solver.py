"""The scheduler: works back from the serve time and decides when every step happens, and on what.

It's a constraint model solved with Google OR-Tools (CP-SAT). Each step is an interval of time. Rules
(constraints) keep steps in order within a dish, make every dish ready by serving, stop appliances
being overbooked (oven space, hob rings, the microwave), only let dishes share an oven when their
temperatures agree, and give every hands-on moment to a chef who can do it, is free then, and isn't
doing something else. Among the plans that follow every rule, it picks the one with the least food
sitting around waiting, then the one that starts latest (so nobody starts cooking earlier than they
need to), then the one that spreads the work most evenly between chefs.
"""
from collections import defaultdict

from ortools.sat.python import cp_model

from .types import PlanInput, Step

WAIT_WEIGHT = 10
KIND_NAMES = {'oven': 'an oven', 'hob': 'a hob', 'microwave': 'a microwave', 'other': 'that appliance'}


class Problem(dict):
    """A reason the plan can't be made, in words a cook would use."""

    def __init__(self, kind, message, steps=(), suggestion=''):
        super().__init__(kind=kind, message=message, steps=list(steps), suggestion=suggestion)


def temps_clash(a: Step, b: Step, tolerance=0):
    """True when two oven steps can't share an oven at the same time: their temperature ranges don't overlap."""
    if a.temp_min is None or b.temp_min is None:
        return False
    a_max = a.temp_max if a.temp_max is not None else a.temp_min
    b_max = b.temp_max if b.temp_max is not None else b.temp_min
    return a_max + tolerance < b.temp_min or b_max + tolerance < a.temp_min


def candidate_units(step: Step, data: PlanInput):
    if step.appliance:
        units = [u for u in data.units if u.appliance == step.appliance]
    elif step.appliance_kind:
        units = [u for u in data.units if u.kind == step.appliance_kind]
    else:
        return []
    if step.appliance_kind == 'oven' or any(u.kind == 'oven' for u in units):
        units = [u for u in units if step.trays <= u.capacity and (step.temp_min is None or step.temp_min <= u.max_temp)]
    return units


def check_inputs(data: PlanInput):
    """Problems that make a plan impossible before solving anything."""
    problems = []
    ids = {s.id for s in data.steps}
    for step in data.steps:
        label = f'{step.dish_name}: "{step.name}"'
        if step.duration < 1:
            problems.append(Problem('duration', f'{label} has no duration.', [step.id]))
        for link in step.after:
            if link.step not in ids:
                problems.append(Problem('link', f'{label} waits for a step that is not in the meal.', [step.id]))
        if step.appliance or step.appliance_kind:
            if not candidate_units(step, data):
                problems.append(_no_appliance_problem(step, data))
        if data.chefs and step.attention_segments() and not candidate_chefs(step, data):
            problems.append(_no_chef_problem(step, data))
    return problems


def candidate_chefs(step: Step, data: PlanInput):
    return [c for c in data.chefs if c.can(step.skill) and (step.pinned_chef is None or c.id == step.pinned_chef)]


def _no_chef_problem(step: Step, data: PlanInput):
    label = f'{step.dish_name}: "{step.name}"'
    if step.pinned_chef and not any(c.id == step.pinned_chef for c in data.chefs):
        return Problem('chef', f'{label} is given to someone who isn\'t cooking this meal.', [step.id],
                       'Choose someone else for this step, or add them to the meal.')
    if step.pinned_chef:
        name = next(c.name for c in data.chefs if c.id == step.pinned_chef)
        return Problem('skill', f'{label} is given to {name}, who can\'t do {step.skill_name or step.skill}.',
                       [step.id], f'Give it to someone else, or tick {step.skill_name or step.skill} for {name} in Chefs.')
    return Problem('skill', f'{label} needs someone who can do {step.skill_name or step.skill}, and nobody cooking can.',
                   [step.id], 'Tick that skill for one of the chefs, or add a chef who can.')


def _no_appliance_problem(step: Step, data: PlanInput):
    label = f'{step.dish_name}: "{step.name}"'
    pool = [u for u in data.units if (u.appliance == step.appliance if step.appliance else u.kind == step.appliance_kind)]
    if not pool:
        what = 'the appliance it was given' if step.appliance else KIND_NAMES.get(step.appliance_kind, step.appliance_kind)
        return Problem('appliance', f'{label} needs {what}, and the kitchen doesn\'t have one.', [step.id],
                       'Add one in Kitchen, or change the step to use something else.')
    if step.temp_min is not None and all(step.temp_min > u.max_temp for u in pool):
        return Problem('temperature', f'{label} needs {step.temp_min}°C, hotter than any oven goes.', [step.id],
                       'Lower the temperature for this step, or raise the oven\'s maximum in Kitchen.')
    return Problem('space', f'{label} needs {step.trays} trays, more than any oven holds.', [step.id],
                   'Split the dish, reduce the quantity, or give the oven more shelves in Kitchen.')


def solve(data: PlanInput):
    problems = check_inputs(data)
    if problems:
        return _impossible(problems)
    if not data.steps:
        return {'status': 'planned', 'start': 0, 'tasks': [], 'problems': [], 'explanation': [], 'oven_settings': [],
                'reminders': [], 'chefs': []}

    built = _Model(data)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = data.time_limit
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 7
    status = solver.Solve(built.model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return _impossible([Problem(
            'timing', 'The steps can\'t all fit before serving with the waiting times and appliances allowed.',
            suggestion='Allow some dishes to wait longer, add appliances, or serve later.',
        )])
    return built.result(solver)


class _Model:
    def __init__(self, data: PlanInput):
        self.data = data
        self.model = model = cp_model.CpModel()
        self.steps = {s.id: s for s in data.steps}
        self.units = {u.id: u for u in data.units}
        self.start, self.end, self.interval = {}, {}, {}
        self.on_unit = defaultdict(dict)  # step id -> unit id -> (presence literal, optional interval)
        self.waits = []
        horizon_end = 24 * 60
        for step in data.steps:
            start = model.NewIntVar(data.earliest, 0, f'start_{step.id}')
            end = model.NewIntVar(data.earliest, horizon_end, f'end_{step.id}')
            self.interval[step.id] = model.NewIntervalVar(start, step.duration, end, f'step_{step.id}')
            self.start[step.id], self.end[step.id] = start, end
        self.seg_chef = {}  # (step id, segment index) -> chef id -> presence literal
        self.load = []
        self._timing()
        self._appliances()
        self._chefs()
        first = model.NewIntVar(data.earliest, 0, 'first_start')
        model.AddMinEquality(first, list(self.start.values()))
        objective = WAIT_WEIGHT * sum(self.waits) - first
        if self.load:
            busiest = model.NewIntVar(0, 24 * 60, 'busiest_chef')
            model.AddMaxEquality(busiest, self.load)
            objective += busiest
        model.Minimize(objective)

    def _timing(self):
        m, data = self.model, self.data
        for step in data.steps:
            start, end = self.start[step.id], self.end[step.id]
            if step.pinned_start is not None:
                m.Add(start == step.pinned_start)
            for link in step.after:
                prev_end = self.end[link.step]
                m.Add(start >= prev_end + link.min_gap)
                if link.max_gap is not None:
                    m.Add(start <= prev_end + link.max_gap)
                gap = m.NewIntVar(0, 24 * 60, f'gap_{link.step}_{step.id}')
                m.Add(gap == start - prev_end - link.min_gap)
                self.waits.append(gap)
            if step.final:
                m.Add(end <= 0)
                m.Add(end >= -step.hold_after)
                wait = m.NewIntVar(0, 24 * 60, f'serve_wait_{step.id}')
                m.Add(wait == -end)
                self.waits.append(wait)

    def _appliances(self):
        m, data = self.model, self.data
        by_unit = defaultdict(list)
        for step in data.steps:
            units = candidate_units(step, data)
            if not units:
                continue
            literals = []
            for unit in units:
                present = m.NewBoolVar(f'use_{step.id}_{unit.id}')
                iv = m.NewOptionalIntervalVar(self.start[step.id], step.duration, self.end[step.id], present,
                                              f'on_{step.id}_{unit.id}')
                self.on_unit[step.id][unit.id] = (present, iv)
                by_unit[unit.id].append(step)
                literals.append(present)
            m.AddExactlyOne(literals)
        for unit_id, steps in by_unit.items():
            unit = self.units[unit_id]
            intervals = [self.on_unit[s.id][unit_id][1] for s in steps]
            if unit.capacity <= 1:
                m.AddNoOverlap(intervals)
            else:
                m.AddCumulative(intervals, [s.trays for s in steps], unit.capacity)
            if unit.kind == 'oven':
                for i, a in enumerate(steps):
                    for b in steps[i + 1:]:
                        if temps_clash(a, b, data.temp_tolerance):
                            m.AddNoOverlap([self.on_unit[a.id][unit_id][1], self.on_unit[b.id][unit_id][1]])
        # A step that follows straight on from another on the same kind of appliance stays on the same unit
        # (Yorkshire pudding tins heated, then the batter goes in).
        for step in data.steps:
            for link in step.after:
                prev = self.steps[link.step]
                if link.max_gap == 0 and step.appliance_kind and step.appliance_kind == prev.appliance_kind:
                    for unit_id, (present, _) in self.on_unit[step.id].items():
                        prev_on = self.on_unit[prev.id].get(unit_id)
                        if prev_on is None:
                            m.Add(present == 0)
                        else:
                            m.Add(present == prev_on[0])

    def _chefs(self):
        """Every hands-on moment goes to exactly one chef who has the skill and is free; nobody does two at once."""
        m, data = self.model, self.data
        if not data.chefs:
            return
        busy = defaultdict(list)
        minutes = defaultdict(list)
        for step in data.steps:
            allowed = candidate_chefs(step, data)
            for k, (off, mins) in enumerate(step.attention_segments()):
                literals = {}
                for chef in allowed:
                    present = m.NewBoolVar(f'chef_{step.id}_{k}_{chef.id}')
                    start = self.start[step.id] + off
                    busy[chef.id].append(m.NewOptionalIntervalVar(start, mins, start + mins, present,
                                                                  f'hands_{step.id}_{k}_{chef.id}'))
                    minutes[chef.id].append(mins * present)
                    literals[chef.id] = present
                m.AddExactlyOne(literals.values())
                self.seg_chef[(step.id, k)] = literals
        for chef in data.chefs:
            intervals = busy[chef.id] + [
                m.NewIntervalVar(a, b - a, b, f'away_{chef.id}_{a}') for a, b in unavailable(chef, data)
            ]
            if len(intervals) > 1:
                m.AddNoOverlap(intervals)
            total = m.NewIntVar(0, 24 * 60, f'load_{chef.id}')
            m.Add(total == sum(minutes[chef.id]))
            self.load.append(total)

    def result(self, solver):
        tasks = []
        for step in self.data.steps:
            s = solver.Value(self.start[step.id])
            unit = next((self.units[u] for u, (lit, _) in self.on_unit[step.id].items() if solver.Value(lit)), None)
            task = _task(step, s, unit)
            chefs = {c.id: c for c in self.data.chefs}
            for k, seg in enumerate(task['segments']):
                literals = self.seg_chef.get((step.id, k), {})
                chef_id = next((c for c, lit in literals.items() if solver.Value(lit)), None)
                seg['chef'] = chef_id
                seg['chef_name'] = chefs[chef_id].name if chef_id else None
            tasks.append(task)
        tasks.sort(key=lambda t: (t['start'], t['dish_name'], t['name']))
        settings = oven_settings(tasks, self.steps, self.units)
        for t in tasks:
            t['temp'] = setting_at(settings, t['unit'], t['start']) if t['unit'] and self.units[t['unit']].kind == 'oven' else None
        return {
            'status': 'planned',
            'start': min(t['start'] for t in tasks),
            'tasks': tasks,
            'problems': [],
            'explanation': [],
            'oven_settings': settings,
            'reminders': oven_reminders(settings, self.units),
            'chefs': chef_lists(tasks, self.data.chefs),
        }


def unavailable(chef, data: PlanInput):
    """The times a chef can't work, as (start, end) blocks covering everything outside their windows."""
    if chef.windows is None:
        return []
    lo, hi = data.earliest - 1, 24 * 60
    blocks, cursor = [], lo
    for a, b in sorted(chef.windows):
        a, b = max(a, lo), min(b, hi)
        if a > cursor:
            blocks.append((cursor, a))
        cursor = max(cursor, b)
    if cursor < hi:
        blocks.append((cursor, hi))
    return blocks


def chef_lists(tasks, chefs):
    """Each chef's own list: what they do and when, and how many minutes of hands-on work that is."""
    out = []
    for chef in chefs:
        items = []
        for t in tasks:
            for seg in t['segments']:
                if seg.get('chef') == chef.id:
                    items.append({'step': t['step'], 'name': t['name'], 'dish_name': t['dish_name'],
                                  'start': seg['start'], 'end': seg['end'], 'part': seg['part']})
        items.sort(key=lambda i: i['start'])
        out.append({'id': chef.id, 'name': chef.name, 'items': items,
                    'minutes': sum(i['end'] - i['start'] for i in items)})
    return out


def oven_settings(tasks, steps, units):
    """For each oven, the temperature to set from one moment to the next while something is in it.

    When several dishes share an oven, the setting is the lowest temperature that suits all of them
    (the highest of their minimums)."""
    out = []
    by_unit = defaultdict(list)
    for t in tasks:
        if t['unit'] and units[t['unit']].kind == 'oven':
            by_unit[t['unit']].append(t)
    for unit_id, items in by_unit.items():
        unit = units[unit_id]
        points = sorted({p for t in items for p in (t['start'], t['end'])})
        prev = None
        for a, b in zip(points, points[1:]):
            inside = [steps[t['step']] for t in items if t['start'] < b and t['end'] > a]
            temps = [s.temp_min for s in inside if s.temp_min is not None]
            if not inside:
                prev = None
                continue
            fan = max(temps) if temps else None
            shown = None if fan is None else fan + (0 if unit.is_fan else 20)
            if prev and prev['temp'] == shown and prev['end'] == a:
                prev['end'] = b
                continue
            prev = {'unit': unit_id, 'unit_name': unit.name, 'start': a, 'end': b, 'temp': shown, 'fan': unit.is_fan}
            out.append(prev)
    return out


def setting_at(settings, unit_id, minute):
    for s in settings:
        if s['unit'] == unit_id and s['start'] <= minute < s['end']:
            return s['temp']
    return None


PREHEAT = 15
KEEP_ON = 30  # An oven that's empty for less than this stays on.


def oven_reminders(settings, units):
    """Turn the oven on (about 15 minutes ahead), change its temperature, and turn it off."""
    out = []
    by_unit = defaultdict(list)
    for s in settings:
        by_unit[s['unit']].append(s)
    for unit_id, items in by_unit.items():
        name = units[unit_id].name
        prev = None
        for s in items:
            if prev is None or prev['end'] + KEEP_ON < s['start']:
                if prev is not None:
                    out.append({'at': prev['end'], 'text': f'Turn off the {name.lower()}', 'unit': unit_id})
                if s['temp']:
                    out.append({'at': s['start'] - PREHEAT, 'text': f'Turn on the {name.lower()} to {s["temp"]}°C', 'unit': unit_id})
            elif s['temp'] and prev['temp'] and s['temp'] != prev['temp']:
                # Change it as soon as the earlier dish comes out, so it's at temperature in time.
                direction = 'up' if s['temp'] > prev['temp'] else 'down'
                out.append({'at': prev['end'] if prev['end'] < s['start'] else s['start'],
                            'text': f'Turn the {name.lower()} {direction} to {s["temp"]}°C', 'unit': unit_id})
            prev = s
        if prev is not None:
            out.append({'at': prev['end'], 'text': f'Turn off the {name.lower()}', 'unit': unit_id})
    return sorted(out, key=lambda r: r['at'])


def _task(step: Step, start, unit=None):
    return {
        'step': step.id,
        'dish': step.dish,
        'dish_name': step.dish_name,
        'name': step.name,
        'start': start,
        'end': start + step.duration,
        'duration': step.duration,
        'segments': [
            {'start': start + off, 'end': start + off + mins, 'chef': None, 'chef_name': None,
             'part': _part(step, off, mins)}
            for off, mins in step.attention_segments()
        ],
        'unit': unit.id if unit else None,
        'unit_name': unit.name if unit else None,
        'appliance': unit.appliance if unit else None,
        'trays': step.trays,
        'temp': None,
    }


def _part(step: Step, off, mins):
    """Which bit of a mostly hands-off step this is: getting it going, checking it, or finishing it."""
    if step.attention is None:
        return 'all'
    if off == 0:
        return 'start'
    if off + mins >= step.duration:
        return 'finish'
    return 'check'


def _impossible(problems):
    return {'status': 'impossible', 'start': None, 'tasks': [], 'problems': problems, 'explanation': [],
            'oven_settings': [], 'reminders': [], 'chefs': []}
