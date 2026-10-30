"""The scheduler: works back from the serve time and decides when every step happens.

It's a constraint model solved with Google OR-Tools (CP-SAT). Each step is an interval of time. Rules
(constraints) keep steps in order within a dish and make every dish ready by serving. Among the plans
that follow every rule, it picks the one with the least food sitting around waiting, then the one that
starts latest (so nobody starts cooking earlier than they need to).
"""
from ortools.sat.python import cp_model

from .types import PlanInput, Step

WAIT_WEIGHT = 10


class Problem(dict):
    """A reason the plan can't be made, in words a cook would use."""

    def __init__(self, kind, message, steps=(), suggestion=''):
        super().__init__(kind=kind, message=message, steps=list(steps), suggestion=suggestion)


def check_inputs(data: PlanInput):
    """Problems that make a plan impossible before solving anything."""
    problems = []
    ids = {s.id for s in data.steps}
    for step in data.steps:
        if step.duration < 1:
            problems.append(Problem('duration', f'{step.dish_name}: "{step.name}" has no duration.', [step.id]))
        for link in step.after:
            if link.step not in ids:
                problems.append(Problem('link', f'{step.dish_name}: "{step.name}" waits for a step that is not in the meal.', [step.id]))
    return problems


def solve(data: PlanInput):
    problems = check_inputs(data)
    if problems:
        return _impossible(problems)
    if not data.steps:
        return {'status': 'planned', 'start': 0, 'tasks': [], 'problems': [], 'explanation': []}

    model = cp_model.CpModel()
    steps = {s.id: s for s in data.steps}
    v = _Vars(model, data)

    waits = []
    for step in data.steps:
        start, end = v.start[step.id], v.end[step.id]
        if step.pinned_start is not None:
            model.Add(start == step.pinned_start)
        for link in step.after:
            prev_end = v.end[link.step]
            model.Add(start >= prev_end + link.min_gap)
            if link.max_gap is not None:
                model.Add(start <= prev_end + link.max_gap)
            gap = model.NewIntVar(0, -data.earliest, f'gap_{link.step}_{step.id}')
            model.Add(gap == start - prev_end - link.min_gap)
            waits.append(gap)
        if step.final:
            model.Add(end <= 0)
            model.Add(end >= -step.hold_after)
            wait = model.NewIntVar(0, -data.earliest, f'serve_wait_{step.id}')
            model.Add(wait == -end)
            waits.append(wait)

    first = model.NewIntVar(data.earliest, 0, 'first_start')
    model.AddMinEquality(first, list(v.start.values()))
    model.Minimize(WAIT_WEIGHT * sum(waits) - first)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = data.time_limit
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 7
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return _impossible([Problem(
            'timing', 'The steps can\'t all fit before serving with the waiting times allowed.',
            suggestion='Allow some dishes to wait longer, or serve later.',
        )])

    tasks = []
    for step in data.steps:
        s = solver.Value(v.start[step.id])
        tasks.append(_task(step, s))
    tasks.sort(key=lambda t: (t['start'], t['dish_name'], t['name']))
    return {
        'status': 'planned',
        'start': min(t['start'] for t in tasks),
        'tasks': tasks,
        'problems': [],
        'explanation': [],
    }


class _Vars:
    def __init__(self, model, data: PlanInput):
        self.start, self.end, self.interval = {}, {}, {}
        for step in data.steps:
            lo = data.earliest
            start = model.NewIntVar(lo, 0, f'start_{step.id}')
            end = model.NewIntVar(lo, 24 * 60, f'end_{step.id}')
            self.interval[step.id] = model.NewIntervalVar(start, step.duration, end, f'step_{step.id}')
            self.start[step.id], self.end[step.id] = start, end


def _task(step: Step, start):
    return {
        'step': step.id,
        'dish': step.dish,
        'dish_name': step.dish_name,
        'name': step.name,
        'start': start,
        'end': start + step.duration,
        'duration': step.duration,
        'segments': [
            {'start': start + off, 'end': start + off + mins, 'chef': None}
            for off, mins in step.attention_segments()
        ],
        'unit': None,
        'trays': step.trays,
        'temp': None,
    }


def _impossible(problems):
    return {'status': 'impossible', 'start': None, 'tasks': [], 'problems': problems, 'explanation': []}
