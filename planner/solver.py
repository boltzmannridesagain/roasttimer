"""The scheduler: works back from the serve time and decides when every step happens, and on what.

It's a constraint model solved with Google OR-Tools (CP-SAT). Each step is an interval of time. Rules
(constraints) keep steps in order within a dish, make every dish ready by serving, stop appliances
being overbooked (oven space, hob rings, the microwave), only let dishes share an oven when their
temperatures agree, and give every hands-on moment to a chef who can do it, is free then, and isn't
doing something else at the same time, or only one other thing when both are at an appliance (a cook can
watch two pans; they can't peel two things at once).

Those are the real limits. Everything a cook would bend is a cost instead (docs/FLUID_PLANNING.md): food
waiting, food waiting past how long it should, keeping food warm, a cook doing two things at once, and time in
the kitchen. Each costs more the more a plan leans on it, so several small compromises beat one big one, and
the plan is the cheapest mix of them.
"""
import time
from collections import defaultdict

from ortools.sat.python import cp_model

from . import kinds
from .kinds import HOLDS, KINDS, TEMPS
from .types import SAFE_HOT_HOLD, PlanInput, Step

WARM_TEMP = 80  # Fan °C for keeping cooked food warm in an oven: hot enough to stay hot, too low to keep cooking.
WARM_MAX = 100  # Anything cooking hotter than this can't share an oven that's keeping food warm.


def spoil_weight(hold):
    """How much a minute of waiting matters for food that can wait `hold` minutes: food that spoils in a few minutes
    (fried eggs, chips) counts several times as much as a stew, so when something has to wait, it's the stew."""
    return 1 + round(30 / (max(hold, 0) + 5))
SAME_UNIT_GAP = 10  # Minutes: a follow-on step this soon after stays in the same oven.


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
    return [u for u in units if (u.kind not in HOLDS or step.trays <= u.capacity)
            and (u.kind not in TEMPS or step.temp_min is None or step.temp_min <= u.max_temp)]


def check_inputs(data: PlanInput):
    """Problems that make a plan impossible before solving anything."""
    problems = []
    ids = {s.id for s in data.steps}
    unticked = {}  # skill -> names of the jobs nobody cooking is ticked for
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
            if step.pinned_chef:
                problems.append(_no_chef_problem(step, data))
            elif step.not_chefs and any(c.can(step.skill) for c in data.chefs):
                problems.append(Problem('chef', f'{label}: everyone cooking who can do it has passed it on.', [step.id],
                                        'Someone can take it back from their phone, or tick the skill for another cook.'))
            else:
                jobs = unticked.setdefault(step.skill_name or step.skill, {})
                jobs.setdefault(step.name.split(' (batch')[0], []).append(step.id)
    for skill, jobs in unticked.items():
        names = [f'"{name}"' for name in jobs]
        problems.append(Problem(
            'skill', f'Nobody cooking is ticked for {skill}: {_listed(names)} {"needs" if len(names) == 1 else "need"} it.',
            [i for ids in jobs.values() for i in ids], f'Tick {skill} for someone in Chefs, or add a helper who can.'))
    return problems


def candidate_chefs(step: Step, data: PlanInput):
    """Who may do a step's hands-on moments: only someone cooking who's ticked for its skill (and, when it's been
    given to someone, only them). Skills are a real limit, not a cost: nobody is given a job they can't do."""
    chefs = [c for c in data.chefs if c.can(step.skill) and c.id not in step.not_chefs]
    if step.pinned_chef:
        return [c for c in chefs if c.id == step.pinned_chef]
    return chefs


def _no_chef_problem(step: Step, data: PlanInput):
    """Nobody can do a step given to someone: they aren't cooking, or aren't ticked for it."""
    label = f'{step.dish_name}: "{step.name}"'
    skill = step.skill_name or step.skill
    given = next((c for c in data.chefs if c.id == step.pinned_chef), None)
    if step.pinned_chef and given is None:
        return Problem('chef', f'{label} is given to someone who isn\'t cooking this meal.',
                       [step.id], 'Choose someone else for this step, or add them to the meal.')
    who = _person([given.name])
    isnt = "aren't" if given.name == 'You' else "isn't"
    return Problem('skill', f'{label} is given to {who}, who {isnt} ticked for {skill}.', [step.id],
                   f'Tick {skill} for {who} in Chefs, or choose someone else for this step.')


def _listed(items):
    return ', '.join(items[:-1]) + f' and {items[-1]}' if len(items) > 1 else items[0]


def _person(names):
    """("You",) -> "you"; one name -> that name; several -> "Alex and Bo". The default cook is called "You"."""
    shown = ['you' if n == 'You' else n for n in names]
    return _listed(shown)


def _no_appliance_problem(step: Step, data: PlanInput):
    label = f'{step.dish_name}: "{step.name}"'
    pool = [u for u in data.units if (u.appliance == step.appliance if step.appliance else u.kind == step.appliance_kind)]
    if not pool:
        what = 'the appliance it was given' if step.appliance else kinds.a(step.appliance_kind)
        return Problem('appliance', f'{label} needs {what}, and the kitchen doesn\'t have one.', [step.id],
                       'Add one in Kitchen, or change the step to use something else.')
    what = KINDS.get(pool[0].kind, KINDS['other'])
    if pool[0].kind in TEMPS and step.temp_min is not None and all(step.temp_min > u.max_temp for u in pool):
        return Problem('temperature', f'{label} needs {step.temp_min}°C, hotter than any {what["name"].lower()} goes.',
                       [step.id], f'Lower the temperature for this step, or raise the {what["name"].lower()}\'s maximum in Kitchen.')
    holds = what.get('holds', 'spaces')
    return Problem('space', f'{label} needs {step.trays} {holds}, more than any {what["name"].lower()} has.', [step.id],
                   f'Split the dish, reduce the quantity, or give it more {holds} in Kitchen.')


# What a plan costs. Serving late is the worst thing, and only happens when nothing else fits (up to 4 hours).
MAX_DELAY = 240
DELAY_WEIGHT = 1000  # Per minute late.
WAIT_WEIGHT = 10  # Per minute food waits, times spoil_weight.
OVER_WEIGHT = 100  # Per minute food waits past how long it should, times spoil_weight...
OVER_STEEPER = [(5, 100), (15, 200)]  # ...and, for food waiting to be served, more per minute past 5 over, then 15.
WARM_DISCOUNT = 50  # Off each of those minutes while the food's kept warm: softer than sitting out, never free.
WARM_BOTHER = 150  # For putting something in to keep warm at all (and, in an oven, turning it down).
WARM_GAP = 5  # Minutes after it's done that food can still go in to keep warm: after that, it's gone cold.
JUGGLE_WEIGHT = 30  # Per minute a cook spends on two things at once...
JUGGLE_STEEPER = [(5, 60), (15, 120)]  # ...and more per minute past 5 minutes of it, then past 15.
KITCHEN_WEIGHT = 15  # Per minute between the first step and serving.
CHANGE_COOK_WEIGHT = 60  # On cooking day, for each hands-on moment given to someone other than who had it before.
# Compromises small enough to happen quietly. Past these, the plan says so (and isn't "planned").
MINOR_OVER = 5  # Minutes over for any one step.
MINOR_JUGGLE = 10  # Minutes of two things at once for any one cook.
PLATE_MINUTES = 10  # Food done this close to serving waits on the plate while the rest is finished: "plate up".
DIAGNOSE_TIME = 2.0  # Seconds for each try...
DIAGNOSE_BUDGET = 6.0  # ...and for all of them: past this, the reasons found so far are given.

# What to relax, one at a time, to find out what's stopping a plan, and how to say so.
CAUSES = [
    ('pins', 'A fixed start time doesn\'t fit with everything else.',
     'Clear or move the fixed start times in Edit meal, and let the plan choose.'),
    ('windows', 'The people cooking aren\'t free when the work needs doing.',
     'Let someone start earlier, or add another chef.'),
    ('chefs', 'There\'s more hands-on work than the people cooking can do in time.',
     'Add a chef, tick more skills for the chefs you have, or let some dishes wait longer.'),
    ('temps', 'Dishes need the oven (or air fryer) at different temperatures at the same time.',
     'Use a second oven if you have one, or let some dishes cook earlier and wait longer.'),
    ('space:oven', 'There isn\'t enough room in the oven for everything that needs it at once.',
     'Add oven shelves or a second oven in Kitchen, or let some dishes cook earlier and wait longer.'),
    ('space:hob', 'There aren\'t enough hob rings for everything that needs one at once.',
     'Add rings in Kitchen, or let some vegetables cook earlier and wait longer.'),
    ('space:microwave', 'The microwave is needed for two things at once.',
     'Move one of them to the hob, or add a microwave in Kitchen.'),
    ('space:other', 'An appliance is needed for two things at once.', 'Add another in Kitchen.'),
    ('safety', 'Too much hot food has to be cooked in the last two hours before serving: for food safety, cooked '
               'food isn\'t kept out longer than that.',
     'Make something the day before, add a helper, or swap a hot dish for one that keeps (a cold dessert, a salad).'),
]
_named = {c[0] for c in CAUSES}
for _kind, _info in KINDS.items():  # Every other kind of appliance, in the same words.
    if f'space:{_kind}' not in _named:
        CAUSES.append((f'space:{_kind}', f'There isn\'t room on the {_info["name"].lower()} for everything that needs it at once.',
                       f'Add another {_info["name"].lower()} in Kitchen, or let some dishes cook earlier and wait longer.'))


def solve(data: PlanInput):
    problems = check_inputs(data)
    if problems:
        return _impossible(problems)
    if not data.steps:
        return {'status': 'planned', 'start': 0, 'delay': 0, 'tasks': [], 'problems': [], 'explanation': [],
                'oven_settings': [], 'reminders': [], 'chefs': []}

    # First, a plan whose compromises are all small enough to happen quietly; failing that, the cheapest one
    # whatever its compromises, saying what they are and what's causing them.
    timing = {}
    began = time.perf_counter()
    built, solver = _run(data)
    timing['quiet'] = round(time.perf_counter() - began, 3)
    if built:
        result = built.result(solver)
        result['explanation'] = explain(result, data)
        timing['objective'] = solver.ObjectiveValue()
        timing['proved'] = abs(solver.ObjectiveValue() - solver.BestObjectiveBound()) < 0.5
        result['timing'] = timing
        return result

    began = time.perf_counter()
    causes = diagnose(data)
    timing['diagnose'] = round(time.perf_counter() - began, 3)
    began = time.perf_counter()
    built, solver = _run_stretched(data)
    timing['stretched'] = round(time.perf_counter() - began, 3)
    if built is None:
        # Not even late: say what stops the nearest workable plan, which may differ from what stops the ideal one.
        began = time.perf_counter()
        result = _impossible(diagnose(data, stretched=True) or causes or [_no_fit(data)])
        timing['diagnose_again'] = round(time.perf_counter() - began, 3)
        result['timing'] = timing
        return result
    result = built.result(solver)
    problems = noticeable(result, data)
    if result['delay']:
        result['status'] = 'late'
        problems.insert(0, Problem(
            'late', f'Everything can\'t be ready on time: the earliest it can all be ready is {result["delay"]} minutes late.',
            suggestion=f'Serve {result["delay"]} minutes later, or change what\'s causing it.'))
    elif problems:
        result['status'] = 'stretched'
    result['problems'] = problems + causes if problems else []
    result['explanation'] = explain(result, data)
    timing['objective'] = solver.ObjectiveValue()
    timing['proved'] = abs(solver.ObjectiveValue() - solver.BestObjectiveBound()) < 0.5
    result['timing'] = timing
    return result


def noticeable(result, data: PlanInput):
    """The compromises in a plan big enough that a cook would notice: food waiting well past how long it should,
    and a cook doing two things at once for a good while. Smaller ones happen quietly."""
    problems = []
    for t in result['tasks']:
        if t['over'] > MINOR_OVER:
            what = 'before serving' if t['final'] else 'before the next step'
            kept = ', kept warm' if t.get('kept_hot') else ''
            problems.append(Problem(
                'wait', f'{t["dish_name"]}: "{t["name"]}" would be ready {t["wait"]} minutes {what}{kept}, '
                        f'{t["over"]} longer than it should wait.', [t['step']],
                'It may dry out or go cold. Change what\'s causing the squeeze, or serve a little later.'))
    for chef in result['chefs']:
        minutes = juggling(chef['items'])
        if minutes > MINOR_JUGGLE:
            who = _person([chef['name']])
            problems.append(Problem(
                'busy', f'{who[0].upper() + who[1:]} would be doing two things at once for about {minutes} minutes.',
                sorted({i['step'] for i in chef['items']}),
                'Add a helper, or let some dishes cook earlier and wait longer.'))
    return problems


def juggling(items):
    """Minutes one cook spends on two things at once."""
    return sum(max(0, min(a['end'], b['end']) - max(a['start'], b['start']))
               for i, a in enumerate(items) for b in items[i + 1:])


def _solver(time_limit):
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_workers = 1  # Repeatable, and faster than several threads on plans this size.
    solver.parameters.random_seed = 7
    return solver


def _solved(status):
    return status in (cp_model.OPTIMAL, cp_model.FEASIBLE)


def _run(data: PlanInput, relax=frozenset(), allow_delay=False, soft=False, time_limit=None):
    built = _Model(data, relax, allow_delay, soft)
    solver = _solver(time_limit or data.time_limit)
    if _solved(solver.Solve(built.model)):
        return built, solver
    return None, None


def quick_status(data: PlanInput, limit=1.5):
    """Roughly how a meal would plan, quickly: 'planned', 'stretched', 'late' or 'impossible'. For trying out
    changes (such as making a dish ahead) before suggesting them, not for the plan itself."""
    if check_inputs(data):
        return 'impossible'
    built, _ = _run(data, time_limit=limit)
    if built:
        return 'planned'
    built = _Model(data, allow_delay=True, soft=True)
    built.model.Minimize(built.delay)
    solver = _solver(limit)
    if not _solved(solver.Solve(built.model)):
        return 'impossible'
    return 'late' if solver.Value(built.delay) > 0 else 'stretched'


def _run_stretched(data: PlanInput):
    """The cheapest plan whatever its compromises, in two stages: first the least lateness; then, keeping to that,
    the cheapest plan. Much faster than doing both at once."""
    built = _Model(data, allow_delay=True, soft=True)
    model = built.model
    model.Minimize(built.delay)
    first = _solver(data.stretch_limit)
    if not _solved(first.Solve(model)):
        return None, None
    model.Add(built.delay <= first.Value(built.delay))
    for var in list(built.start.values()) + [built.delay]:
        model.AddHint(var, first.Value(var))
    model.Minimize(built.objective)
    second = _solver(data.polish_limit)
    if _solved(second.Solve(model)):
        return built, second
    return built, first


def _no_fit(data: PlanInput):
    """When no single rule (or pair) explains it: say what's there to check."""
    if any(s.pinned_start is not None for s in data.steps) or any(c.windows is not None for c in data.chefs):
        return Problem('timing', 'The steps can\'t all fit around the fixed times and free times given, even serving later.',
                       suggestion='Check fixed start times and when people are free.')
    return Problem('timing', 'There\'s too much to cook with this kitchen and these cooks, even serving up to 4 hours later.',
                   suggestion='Add a helper, make something the day before, or take a dish off the menu.')


def diagnose(data: PlanInput, stretched=False):
    """Finds what's stopping a plan by relaxing one kind of rule at a time and seeing if it then fits: without
    noticeable compromises, or (stretched) at all."""
    present = {
        'pins': any(s.pinned_start is not None and not s.done for s in data.steps),
        'windows': any(c.windows is not None for c in data.chefs),
        'chefs': bool(data.chefs),
        'temps': any(s.temp_min is not None for s in data.steps if s.appliance_kind in TEMPS),
        'safety': any(s.final and not s.done and s.hold_after < SAFE_HOT_HOLD for s in data.steps),
    }
    for kind in KINDS:
        present[f'space:{kind}'] = any(u.kind == kind for u in data.units) and any(
            s.appliance_kind == kind or (s.appliance and any(u.appliance == s.appliance and u.kind == kind for u in data.units))
            for s in data.steps)
    candidates = [c for c in CAUSES if present.get(c[0])]
    deadline = time.perf_counter() + DIAGNOSE_BUDGET

    def left():
        return min(DIAGNOSE_TIME, deadline - time.perf_counter())

    found = []
    for key, message, suggestion in candidates:
        if left() <= 0.05:
            return found
        built, _ = _run(data, relax=frozenset({key}), allow_delay=stretched, soft=stretched, time_limit=left())
        if built:
            found.append(Problem(key.split(':')[0], message, _steps_for(key, data), suggestion))
            if len(found) == 2:
                return found
    if found:
        return found
    # Nothing on its own: look for two things squeezing together (say, one cook and too few oven shelves).
    for i, (key_a, message_a, suggestion_a) in enumerate(candidates):
        for key_b, message_b, suggestion_b in candidates[i + 1:]:
            if left() <= 0.05:
                return []
            built, _ = _run(data, relax=frozenset({key_a, key_b}), allow_delay=stretched, soft=stretched,
                            time_limit=left())
            if built:
                return [Problem(key_a.split(':')[0], message_a, _steps_for(key_a, data), suggestion_a),
                        Problem(key_b.split(':')[0], message_b, _steps_for(key_b, data), suggestion_b)]
    return []


def _steps_for(key, data):
    if key == 'temps':
        return [s.id for s in data.steps if s.appliance_kind in TEMPS]
    if key.startswith('space:'):
        return [s.id for s in data.steps if s.appliance_kind == key.split(':')[1]]
    if key == 'pins':
        return [s.id for s in data.steps if s.pinned_start is not None]
    return []


class _Model:
    def __init__(self, data: PlanInput, relax=frozenset(), allow_delay=False, soft=False):
        """`soft`: compromises cost what they cost; otherwise only ones small enough to happen quietly are allowed."""
        self.data = data
        self.relax = relax
        self.soft = soft
        self.costs = []  # The compromises, each priced (see the weights above).
        self.over_of = {}  # step id -> minutes over its waiting limit
        self.model = model = cp_model.CpModel()
        self.steps = {s.id: s for s in data.steps}
        self.units = {u.id: u for u in data.units}
        self.start, self.end, self.interval = {}, {}, {}
        self.on_unit = defaultdict(dict)  # step id -> unit id -> (presence literal, optional interval)
        self.waits = []
        self.wait_of = {}  # step id -> wait variables after it (gaps to the steps that follow, or to serving)
        latest = MAX_DELAY if allow_delay else 0
        self.delay = model.NewIntVar(0, latest, 'delay')
        horizon_end = 24 * 60
        last_course = max([0] + [s.serve for s in data.steps])
        for step in data.steps:
            start = model.NewIntVar(data.earliest, latest + last_course, f'start_{step.id}')
            end = model.NewIntVar(data.earliest, horizon_end, f'end_{step.id}')
            self.interval[step.id] = model.NewIntervalVar(start, step.duration, end, f'step_{step.id}')
            self.start[step.id], self.end[step.id] = start, end
        self.seg_chef = {}  # (step id, segment index) -> chef id -> presence literal
        self.load = []
        self.preferences = []
        self.kept_hot = {}  # step id -> literal: kept hot (in a warmer or a low oven) until served
        self.warm_in, self.kept_where, self.warm_from = defaultdict(list), {}, {}
        self._keeping_hot()
        self._timing()
        self._appliances()
        if 'chefs' not in relax:
            self._chefs()
        first = model.NewIntVar(data.earliest, latest + last_course, 'first_start')
        model.AddMinEquality(first, list(self.start.values()))
        objective = (DELAY_WEIGHT * self.delay + sum(self.costs) + WAIT_WEIGHT * sum(self.waits) - KITCHEN_WEIGHT * first
                     + sum(self.preferences))
        if self.load:
            busiest = model.NewIntVar(0, 24 * 60, 'busiest_chef')
            model.AddMaxEquality(busiest, self.load)
            objective += busiest
        self.objective = objective
        model.Minimize(objective)

    def _timing(self):
        m, data = self.model, self.data
        for step in data.steps:
            start, end = self.start[step.id], self.end[step.id]
            for other in step.starts_after:
                m.Add(start >= self.start[other])
            if step.pinned_start is not None and (step.done or 'pins' not in self.relax):
                m.Add(start == step.pinned_start)
            elif data.now is not None:
                m.Add(start >= data.now)  # Cooking day: anything not yet started starts from now.
            for link in step.after:
                prev_end = self.end[link.step]
                m.Add(start >= prev_end + link.min_gap)
                if link.max_gap is not None:
                    m.Add(start <= prev_end + link.max_gap + self._over(link.step))
                gap = m.NewIntVar(0, 24 * 60, f'gap_{link.step}_{step.id}')
                m.Add(gap == start - prev_end - link.min_gap)
                self.waits.append(spoil_weight(self.steps[link.step].hold_after) * gap)
                self.wait_of.setdefault(link.step, []).append(gap)
            if step.final:
                served = self.delay + step.serve
                m.Add(end <= served)
                m.Add(end >= served - step.hold_after - self._over(step.id))
                if not step.done and step.hold_after < SAFE_HOT_HOLD and 'safety' not in self.relax:
                    # Food safety for food that doesn't keep: never longer, even in a stretched plan.
                    m.Add(end >= served - SAFE_HOT_HOLD)
                wait = m.NewIntVar(0, 24 * 60, f'serve_wait_{step.id}')
                m.Add(wait == served - end)
                self.waits.append(spoil_weight(step.hold_after) * wait)
                self.wait_of.setdefault(step.id, []).append(wait)

    def _keeping_hot(self):
        """A finished dish can be kept hot while it waits for serving: in a warming drawer or hot cupboard, or in an
        oven turned down to WARM_TEMP. Waiting there past how long it should still costs, just less than sitting out
        (food dries out kept warm too). It takes a space from when it goes in (when it's done, or later) until it's
        served, and has to go in while it's still hot (within WARM_GAP); an oven keeping food warm can't cook anything
        hotter at the same time (see _appliances).
        Food that only lasts a few minutes (chips, Yorkshire puddings) isn't kept warm: it doesn't keep any better."""
        m, data = self.model, self.data
        warmers = [u for u in data.units if u.kind == 'warmer']
        ovens = [u for u in data.units if u.kind == 'oven' and u.max_temp >= WARM_TEMP]
        if not warmers and not ovens:
            return
        warmer_intervals = []
        self.warm_in = defaultdict(list)  # oven unit id -> [(step, interval)]
        self.kept_where = {}  # step id -> [(literal, unit id or 'warmer')]
        for step in data.steps:
            if not step.final or step.done or step.keeps_hot <= step.hold_after:
                continue
            served = m.NewIntVar(-24 * 60, 24 * 60, f'served_{step.id}')
            m.Add(served == self.delay + step.serve)
            warm_from = m.NewIntVar(data.earliest, 24 * 60, f'warm_from_{step.id}')
            m.Add(warm_from >= self.end[step.id])
            m.Add(warm_from <= self.end[step.id] + WARM_GAP)
            places, sizes = [], []

            def place(lit, name):
                size = m.NewIntVar(0, SAFE_HOT_HOLD, f'warm_for_{name}')
                m.Add(size == 0).OnlyEnforceIf(lit.Not())
                sizes.append(size)
                return m.NewOptionalIntervalVar(warm_from, size, served, lit, f'warm_iv_{name}')

            if warmers:
                lit = m.NewBoolVar(f'warmer_{step.id}')
                warmer_intervals.append(place(lit, f'{step.id}_warmer'))
                self.preferences.append(WARM_BOTHER * lit)  # Only when it helps...
                places.append((lit, 'warmer'))
            for oven in ovens:
                lit = m.NewBoolVar(f'warm_{step.id}_{oven.id}')
                self.warm_in[oven.id].append((step, place(lit, f'{step.id}_{oven.id}')))
                self.preferences.append((WARM_BOTHER + 1) * lit)  # ...and a warmer before an oven someone may need.
                places.append((lit, oven.id))
            hot = m.NewBoolVar(f'hot_{step.id}')
            m.Add(sum(lit for lit, _ in places) == hot)
            m.Add(warm_from == self.end[step.id]).OnlyEnforceIf(hot.Not())
            # The minutes over its limit spent kept warm: the last ones, as it's kept warm until it's served.
            warm_over = m.NewIntVar(0, SAFE_HOT_HOLD, f'warm_over_{step.id}')
            m.Add(warm_over <= sum(sizes))
            m.Add(warm_over <= self._over(step.id))
            self.costs.append(-WARM_DISCOUNT * spoil_weight(step.hold_after) * warm_over)
            self.kept_hot[step.id] = hot
            self.kept_where[step.id] = places
            self.warm_from[step.id] = warm_from
        if warmer_intervals:
            m.AddCumulative(warmer_intervals, [1] * len(warmer_intervals), sum(u.capacity for u in warmers))

    def _over(self, step_id):
        """How far past its waiting limit a step's result sits: a cost that climbs, and no more than a few minutes
        unless the plan is soft."""
        if step_id not in self.over_of:
            over = self.model.NewIntVar(0, 24 * 60 if self.soft else MINOR_OVER, f'over_{step_id}')
            self.over_of[step_id] = over
            step = self.steps[step_id]
            # Cooked food gets worse the longer it sits; something prepared waiting for its next step (peeled
            # potatoes in water) doesn't in the same way, so a long wait stays there rather than moving to the
            # cooked food to split it up.
            steeper = OVER_STEEPER if step.final else []
            self.costs.append(spoil_weight(step.hold_after) * self._steeper(over, OVER_WEIGHT, steeper, f'over_{step_id}'))
        return self.over_of[step_id]

    def _steeper(self, var, weight, steeper, name):
        """A cost for `var` minutes that climbs: `weight` a minute, plus more a minute past each threshold."""
        cost = weight * var
        for threshold, more in steeper:
            past = self.model.NewIntVar(0, 24 * 60, f'{name}_past_{threshold}')
            self.model.Add(past >= var - threshold)
            cost += more * past
        return cost

    def _appliances(self):
        m, data = self.model, self.data
        by_unit = defaultdict(list)
        for step in data.steps:
            units = [] if step.done else candidate_units(step, data)  # Done steps no longer use anything.
            if not units:
                continue
            literals = []
            for rank, unit in enumerate(units):
                present = m.NewBoolVar(f'use_{step.id}_{unit.id}')
                if rank:
                    self.preferences.append(rank * present)  # Later-listed appliances only when they help.
                iv = m.NewOptionalIntervalVar(self.start[step.id], step.duration, self.end[step.id], present,
                                              f'on_{step.id}_{unit.id}')
                self.on_unit[step.id][unit.id] = (present, iv)
                by_unit[unit.id].append(step)
                literals.append(present)
            m.AddExactlyOne(literals)
        for unit_id in set(by_unit) | set(self.warm_in):
            unit = self.units[unit_id]
            steps = by_unit.get(unit_id, [])
            warm = self.warm_in.get(unit_id, [])
            intervals = [self.on_unit[s.id][unit_id][1] for s in steps] + [iv for _, iv in warm]
            if f'space:{unit.kind}' in self.relax:
                pass
            elif unit.capacity <= 1:
                m.AddNoOverlap(intervals)
            else:
                m.AddCumulative(intervals, [s.trays for s in steps] + [1] * len(warm), unit.capacity)
            if unit.kind in TEMPS and 'temps' not in self.relax:
                for i, a in enumerate(steps):
                    for b in steps[i + 1:]:
                        if temps_clash(a, b, data.temp_tolerance):
                            m.AddNoOverlap([self.on_unit[a.id][unit_id][1], self.on_unit[b.id][unit_id][1]])
                    if a.temp_min is not None and a.temp_min > WARM_MAX:
                        for _, iv in warm:  # Keeping food warm means the oven's turned down low.
                            m.AddNoOverlap([self.on_unit[a.id][unit_id][1], iv])
        # A step that follows on within a few minutes from another on the same kind of appliance stays on the
        # same unit (Yorkshire pudding tins heated, then the batter goes in; beef seared, then roasted).
        for step in data.steps:
            for link in step.after:
                prev = self.steps[link.step]
                if (link.max_gap is not None and link.max_gap <= SAME_UNIT_GAP and step.appliance_kind
                        and step.appliance_kind == prev.appliance_kind):
                    for unit_id, (present, _) in self.on_unit[step.id].items():
                        prev_on = self.on_unit[prev.id].get(unit_id)
                        if prev_on is None:
                            m.Add(present == 0)
                        else:
                            m.Add(present == prev_on[0])

    def _chefs(self):
        """Every hands-on moment goes to exactly one chef who has the skill and is free. A cook does one thing at a
        time, or two when both are at an appliance (watching two pans, taking a tray out while the eggs fry; not
        peeling two things), and doing two at once costs more the longer it goes on."""
        m, data = self.model, self.data
        if not data.chefs:
            return
        main = defaultdict(list)  # chef id -> intervals: one thing at a time
        alongside = defaultdict(list)  # chef id -> intervals done alongside those: one more thing at a time
        minutes = defaultdict(list)
        extra = defaultdict(list)  # chef id -> minutes done alongside something else
        for step in data.steps:
            if step.done:
                continue
            allowed = candidate_chefs(step, data)
            at_appliance = bool(step.appliance or step.appliance_kind)
            for k, (off, mins) in enumerate(step.attention_segments()):
                if data.now is not None and step.pinned_start is not None and step.pinned_start + off + mins <= data.now:
                    continue  # A moment that's already happened (the start of something under way).
                literals = {}
                start = self.start[step.id] + off
                for chef in allowed:
                    present = m.NewBoolVar(f'chef_{step.id}_{k}_{chef.id}')
                    first = present
                    if at_appliance:
                        first, second = m.NewBoolVar(f'main_{step.id}_{k}_{chef.id}'), m.NewBoolVar(f'side_{step.id}_{k}_{chef.id}')
                        m.Add(first + second == present)
                        alongside[chef.id].append(m.NewOptionalIntervalVar(start, mins, start + mins, second,
                                                                           f'side_{step.id}_{k}_{chef.id}'))
                        extra[chef.id].append(mins * second)
                    main[chef.id].append(m.NewOptionalIntervalVar(start, mins, start + mins, first,
                                                                  f'hands_{step.id}_{k}_{chef.id}'))
                    minutes[chef.id].append(mins * present)
                    literals[chef.id] = present
                m.AddExactlyOne(literals.values())
                self.seg_chef[(step.id, k)] = literals
                if data.now is not None and step.prefer_chef in literals and len(literals) > 1:
                    self.preferences.append(CHANGE_COOK_WEIGHT * (1 - literals[step.prefer_chef]))
        for chef in data.chefs:
            away = [] if 'windows' in self.relax else unavailable(chef, data)
            blocks = [m.NewIntervalVar(a, b - a, b, f'away_{chef.id}_{a}') for a, b in away]
            for lane in (main[chef.id], alongside[chef.id]):
                if lane and len(lane) + len(blocks) > 1:
                    m.AddNoOverlap(lane + blocks)
            total = m.NewIntVar(0, 24 * 60, f'load_{chef.id}')
            m.Add(total == sum(minutes[chef.id]))
            self.load.append(total)
            if extra[chef.id]:
                juggle = m.NewIntVar(0, 24 * 60 if self.soft else MINOR_JUGGLE, f'juggle_{chef.id}')
                m.Add(juggle == sum(extra[chef.id]))
                self.costs.append(self._steeper(juggle, JUGGLE_WEIGHT, JUGGLE_STEEPER, f'juggle_{chef.id}'))

    def result(self, solver):
        tasks = []
        for step in self.data.steps:
            s = solver.Value(self.start[step.id])
            unit = next((self.units[u] for u, (lit, _) in self.on_unit[step.id].items() if solver.Value(lit)), None)
            task = _task(step, s, unit)
            task['wait'] = min((solver.Value(w) for w in self.wait_of.get(step.id, [])), default=0)
            task['hold'] = step.hold_after
            task['over'] = solver.Value(self.over_of[step.id]) if step.id in self.over_of else 0
            task['final'] = step.final
            task['serve'] = step.serve
            task['kept_hot'] = bool(step.id in self.kept_hot and solver.Value(self.kept_hot[step.id]))
            task['kept_in'] = next((place for lit, place in self.kept_where.get(step.id, []) if solver.Value(lit)), None)
            task['kept_until'] = solver.Value(self.delay) + step.serve if task['kept_hot'] else None
            task['warm_from'] = solver.Value(self.warm_from[step.id]) if task['kept_hot'] else None
            task['pinned'] = step.pinned_start is not None
            task['done'] = step.done
            task['under_way'] = (not step.done and step.pinned_start is not None and self.data.now is not None
                                 and step.pinned_start <= self.data.now)
            chefs = {c.id: c for c in self.data.chefs}
            for k, seg in enumerate(task['segments']):
                literals = self.seg_chef.get((step.id, k), {})
                chef_id = next((c for c, lit in literals.items() if solver.Value(lit)), None)
                seg['chef'] = chef_id
                seg['chef_name'] = chefs[chef_id].name if chef_id else None
            tasks.append(task)
        tasks.sort(key=lambda t: (t['start'], t['dish_name'], t['name']))
        settings = oven_settings(tasks, self.steps, self.units, warm=[t for t in tasks if t['kept_in'] in self.units])
        for t in tasks:
            t['temp'] = setting_at(settings, t['unit'], t['start']) if t['unit'] and self.units[t['unit']].kind in TEMPS else None
        return {
            'status': 'planned',
            'start': min(t['start'] for t in tasks),
            'delay': solver.Value(self.delay),
            'tasks': tasks,
            'problems': [],
            'explanation': [],
            'oven_settings': settings,
            'reminders': oven_reminders(settings, self.units),
            'plating': plating(tasks, solver.Value(self.delay)),
            'chefs': chef_lists(tasks, self.data.chefs),
        }


def plating(tasks, delay):
    """When to start plating up for each serving: when the first dish done in its last few minutes comes off. It
    waits on the plate while the rest is finished, which is how cooking goes. A label for the plan, not a step."""
    starts = {}
    for t in tasks:
        served = delay + t['serve']
        if t['final'] and not t['kept_hot'] and 0 < served - t['end'] <= PLATE_MINUTES:
            starts[served] = min(starts.get(served, t['end']), t['end'])
    return [{'serve': served, 'from': start} for served, start in sorted(starts.items())]


def explain(result, data: PlanInput):
    """Why the plan is the way it is, as facts the app turns into sentences with clock times."""
    tasks = result['tasks']
    if not tasks:
        return []
    out = []
    first = min(tasks, key=lambda t: t['start'])
    dish_tasks = [t for t in tasks if t['dish'] == first['dish']]
    out.append({'kind': 'start', 'dish_name': first['dish_name'], 'step_name': first['name'], 'start': first['start'],
                'minutes': max(t['end'] for t in dish_tasks) - first['start']})
    # The busiest half hour for the people cooking.
    segments = [s for t in tasks for s in t['segments'] if s.get('chef')]
    if segments:
        lo, hi = min(s['start'] for s in segments), max(s['end'] for s in segments)
        best = None
        for a in range(lo, max(lo + 1, hi - 29), 5):
            b = a + 30
            busy = sum(max(0, min(b, s['end']) - max(a, s['start'])) for s in segments)
            people = len({s['chef'] for s in segments if s['start'] < b and s['end'] > a})
            if best is None or busy >= best['minutes']:  # Ties go to the later window: the end is what matters.
                best = {'kind': 'busiest', 'start': a, 'end': b, 'minutes': busy, 'people': people}
        if best and best['minutes'] >= 15:
            out.append(best)
    # Food that's ready well before serving and needs keeping warm.
    delay = result.get('delay', 0)
    for t in tasks:
        step = next(s for s in data.steps if s.id == t['step'])
        if step.final and delay + step.serve - t['end'] > PLATE_MINUTES and not t.get('over'):
            out.append({'kind': 'early', 'dish_name': t['dish_name'], 'step_name': t['name'],
                        'minutes': delay + step.serve - t['end'], 'hold': step.hold_after,
                        'kept_hot': t.get('kept_hot', False),
                        # Cooked food is kept warm; food nothing heats (a salad, a cold dessert) just waits covered.
                        'hot': any(s.appliance_kind for s in data.steps if s.dish == step.dish)})
    return out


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


def oven_settings(tasks, steps, units, warm=()):
    """For each oven (and air fryer), the temperature to set from one moment to the next while something is in it.

    When several dishes share an oven, the setting is the lowest temperature that suits all of them
    (the highest of their minimums). `warm` are tasks kept warm in an oven until served, at WARM_TEMP."""
    out = []
    by_unit = defaultdict(list)  # unit id -> [(start, end, lowest temperature or None)]
    for t in tasks:
        if t['unit'] and units[t['unit']].kind in TEMPS:
            by_unit[t['unit']].append((t['start'], t['end'], steps[t['step']].temp_min))
    for t in warm:
        by_unit[t['kept_in']].append((t['warm_from'], t['kept_until'], WARM_TEMP))
    for unit_id, items in by_unit.items():
        unit = units[unit_id]
        points = sorted({p for start, end, _ in items for p in (start, end)})
        prev = None
        for a, b in zip(points, points[1:]):
            inside = [temp for start, end, temp in items if start < b and end > a]
            temps = [temp for temp in inside if temp is not None]
            if not inside:
                prev = None
                continue
            fan = max(temps) if temps else None
            shown = None if fan is None else fan + (0 if unit.is_fan or unit.kind != 'oven' else 20)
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
        'meal_step': step.meal_step or step.id,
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
    return {'status': 'impossible', 'start': None, 'delay': 0, 'tasks': [], 'problems': problems, 'explanation': [],
            'oven_settings': [], 'reminders': [], 'chefs': []}
