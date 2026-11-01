"""The scheduler: works back from the serve time and decides when every step happens, and on what.

It's a constraint model solved with Google OR-Tools (CP-SAT). Each step is an interval of time. Rules
(constraints) keep steps in order within a dish, make every dish ready by serving, stop appliances
being overbooked (oven space, hob rings, the microwave), only let dishes share an oven when their
temperatures agree, and give every hands-on moment to a chef who can do it, is free then, and isn't
doing something else. Among the plans that follow every rule, it picks the one with the least food
sitting around waiting, then the one that starts latest (so nobody starts cooking earlier than they
need to), then the one that spreads the work most evenly between chefs.
"""
import time
from collections import defaultdict

from ortools.sat.python import cp_model

from . import kinds
from .kinds import HOLDS, KINDS, TEMPS
from .types import SAFE_HOT_HOLD, PlanInput, Step

WAIT_WEIGHT = 10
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
    """Who may do a step's hands-on moments. Skills are soft, like holding times: the chef it's been given to
    (whatever they're ticked for); otherwise everyone cooking who has the skill; and when nobody cooking has it,
    everyone, so the meal still gets planned and the plan flags who's doing a job they aren't ticked for."""
    if step.pinned_chef:
        return [c for c in data.chefs if c.id == step.pinned_chef]
    return [c for c in data.chefs if c.can(step.skill)] or list(data.chefs)


def _no_chef_problem(step: Step, data: PlanInput):
    """Only one way a step can have nobody: it's been given to someone who isn't cooking this meal."""
    return Problem('chef', f'{step.dish_name}: "{step.name}" is given to someone who isn\'t cooking this meal.',
                   [step.id], 'Choose someone else for this step, or add them to the meal.')


def _listed(items):
    return ', '.join(items[:-1]) + f' and {items[-1]}' if len(items) > 1 else items[0]


def _person(names):
    """("You",) -> "you"; one name -> that name; several -> "Alex and Bo". The default cook is called "You"."""
    shown = ['you' if n == 'You' else n for n in names]
    return _listed(shown)


def skill_notes(result, data: PlanInput):
    """Flags jobs given to someone who isn't ticked for their skill, and marks those moments in the plan.
    One note per person (or group) for jobs the plan chose, one per job for jobs given to someone by hand."""
    steps = {s.id: s for s in data.steps}
    chefs = {c.id: c for c in data.chefs}
    chosen, given, seen = {}, [], set()
    for t in result['tasks']:
        step = steps[t['step']]
        if not step.skill:
            continue
        names = []
        for seg in t['segments']:
            chef = chefs.get(seg.get('chef'))
            if chef and not chef.can(step.skill):
                seg['unskilled'] = True
                if chef.name not in names:
                    names.append(chef.name)
        if not names or t['meal_step'] in seen:
            continue
        seen.add(t['meal_step'])
        skill = step.skill_name or step.skill
        name = t['name'].split(' (batch')[0]
        if step.pinned_chef:
            given.append((tuple(names), skill, name, t))
        else:
            group = chosen.setdefault(tuple(names), {'skills': [], 'jobs': [], 'steps': []})
            if skill not in group['skills']:
                group['skills'].append(skill)
            group['jobs'].append(name)
            group['steps'].append(t['step'])
    notes = []
    for names, group in chosen.items():
        who = _person(names)
        verb = 'have' if len(names) > 1 or names == ('You',) else 'has'
        jobs = 'that job' if len(group['jobs']) == 1 else 'those jobs'
        notes.append(Problem(
            'skill', f'Nobody cooking is ticked for {_listed(group["skills"])}, so {who} {verb} {jobs}: '
                     f'{_listed(group["jobs"])}.', group['steps'],
            f'Fine if {who} can manage; otherwise tick {_listed(group["skills"])} for someone in Chefs, or add a helper who can.'))
    for names, skill, name, t in given:
        who = _person(names)
        isnt = "aren't" if len(names) > 1 or names == ('You',) else "isn't"
        notes.append(Problem(
            'skill', f'{t["dish_name"]}: "{name}" is given to {who}, who {isnt} ticked for {skill}.', [t['step']],
            f'Fine if {who} can manage; otherwise give it to someone else, or tick {skill} for {who} in Chefs.'))
    result['chefs'] = chef_lists(result['tasks'], data.chefs)  # Again, now the moments are marked.
    return notes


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


# When a plan can't follow every rule, the nearest workable one lets food wait longer than it should
# (as little as possible, and named) and, only if that isn't enough, serves later (up to 4 hours).
MAX_DELAY = 240
DELAY_WEIGHT = 1000  # Per minute late. Serving late is worse than...
OVER_WEIGHT = 100  # ...a minute of food waiting longer than it should (it can be kept warm).
MINOR_OVER = 5  # Minutes over that are worth a mention but not a warning of their own.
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

    timing = {}
    began = time.perf_counter()
    built, solver = _run(data)
    timing['strict'] = round(time.perf_counter() - began, 3)
    if built:
        result = built.result(solver)
        result['problems'] = skill_notes(result, data)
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
    problems = []
    if result['delay']:
        result['status'] = 'late'
        problems.append(Problem(
            'late', f'Everything can\'t be ready on time: the earliest it can all be ready is {result["delay"]} minutes late.',
            suggestion=f'Serve {result["delay"]} minutes later, or change what\'s causing it.'))
    else:
        result['status'] = 'stretched'
    minor = []
    for t in result['tasks']:
        if t['over'] > MINOR_OVER:
            what = 'before serving' if t['final'] else 'before the next step'
            problems.append(Problem(
                'wait', f'{t["dish_name"]}: "{t["name"]}" would be ready {t["wait"]} minutes {what}, '
                        f'{t["over"]} longer than it should wait.', [t['step']],
                'Keep it warm, or change what\'s causing the squeeze.'))
        elif t['over']:
            minor.append(t)
    if minor:
        names = sorted({t['dish_name'].lower() for t in minor})
        listed = ', '.join(names[:-1]) + f' and {names[-1]}' if len(names) > 1 else names[0]
        problems.append(Problem(
            'wait', f'A few things wait a little longer than ideal (up to {max(t["over"] for t in minor)} minutes '
                    f'more): {listed}.', [t['step'] for t in minor], 'Keep them warm; it won\'t spoil anything.'))
    if result['status'] == 'stretched' and all(p['kind'] == 'wait' for p in problems) and len(problems) == 1 and minor:
        # Only a few minutes' extra keeping warm: that's a plan that works, with a note, not a warning.
        result['status'] = 'planned'
        result['problems'] = problems
    else:
        result['problems'] = problems + causes
    result['problems'] += skill_notes(result, data)
    result['explanation'] = explain(result, data)
    timing['objective'] = solver.ObjectiveValue()
    timing['proved'] = abs(solver.ObjectiveValue() - solver.BestObjectiveBound()) < 0.5
    result['timing'] = timing
    return result


def _solver(time_limit):
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_workers = 1  # Repeatable, and faster than several threads on plans this size.
    solver.parameters.random_seed = 7
    return solver


def _solved(status):
    return status in (cp_model.OPTIMAL, cp_model.FEASIBLE)


def _run(data: PlanInput, relax=frozenset(), allow_delay=False, soft_holds=False, time_limit=None):
    built = _Model(data, relax, allow_delay, soft_holds)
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
    built = _Model(data, allow_delay=True, soft_holds=True)
    built.model.Minimize(DELAY_WEIGHT * built.delay + OVER_WEIGHT * sum(built.overs))
    solver = _solver(limit)
    if not _solved(solver.Solve(built.model)):
        return 'impossible'
    return 'late' if solver.Value(built.delay) > 0 else 'stretched'


def _run_stretched(data: PlanInput):
    """The nearest workable plan, in two stages: first the least lateness and over-long waiting; then,
    keeping to that, the best plan by the usual measures. Much faster than doing both at once."""
    built = _Model(data, allow_delay=True, soft_holds=True)
    model = built.model
    compromise = DELAY_WEIGHT * built.delay + OVER_WEIGHT * sum(built.overs)
    model.Minimize(compromise)
    first = _solver(data.stretch_limit)
    if not _solved(first.Solve(model)):
        return None, None
    model.Add(compromise <= int(round(first.ObjectiveValue())))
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
    """Finds what's stopping a plan by relaxing one kind of rule at a time and seeing if it then fits."""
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
        built, _ = _run(data, relax=frozenset({key}), allow_delay=stretched, soft_holds=stretched, time_limit=left())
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
            built, _ = _run(data, relax=frozenset({key_a, key_b}), allow_delay=stretched, soft_holds=stretched,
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
    def __init__(self, data: PlanInput, relax=frozenset(), allow_delay=False, soft_holds=False):
        self.data = data
        self.relax = relax
        self.soft_holds = soft_holds
        self.overs = []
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
        self.warm_in, self.kept_where = defaultdict(list), {}
        self._keeping_hot()
        self._timing()
        self._appliances()
        if 'chefs' not in relax:
            self._chefs()
        first = model.NewIntVar(data.earliest, latest + last_course, 'first_start')
        model.AddMinEquality(first, list(self.start.values()))
        objective = (DELAY_WEIGHT * self.delay + OVER_WEIGHT * sum(self.overs) + WAIT_WEIGHT * sum(self.waits) - first
                     + sum(self.preferences))
        if self.load:
            busiest = model.NewIntVar(0, 24 * 60, 'busiest_chef')
            model.AddMaxEquality(busiest, self.load)
            objective += busiest
        self.objective = objective
        model.Minimize(objective)

    def _timing(self):
        m, data = self.model, self.data
        holds = 'holds' not in self.relax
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
                if link.max_gap is not None and holds:
                    m.Add(start <= prev_end + link.max_gap + self._over(link.step))
                gap = m.NewIntVar(0, 24 * 60, f'gap_{link.step}_{step.id}')
                m.Add(gap == start - prev_end - link.min_gap)
                self.waits.append(spoil_weight(self.steps[link.step].hold_after) * gap)
                self.wait_of.setdefault(link.step, []).append(gap)
            if step.final:
                served = self.delay + step.serve
                m.Add(end <= served)
                hot = self.kept_hot.get(step.id)
                longer = (step.keeps_hot - step.hold_after) * hot if hot is not None else 0
                if holds:
                    m.Add(end >= served - step.hold_after - longer - self._over(step.id))
                if not step.done and step.hold_after < SAFE_HOT_HOLD and 'safety' not in self.relax:
                    # Food safety for food that doesn't keep: never longer, even in a stretched plan.
                    m.Add(end >= served - SAFE_HOT_HOLD)
                wait = m.NewIntVar(0, 24 * 60, f'serve_wait_{step.id}')
                m.Add(wait == served - end)
                self.waits.append(spoil_weight(step.hold_after) * wait)
                self.wait_of.setdefault(step.id, []).append(wait)

    def _keeping_hot(self):
        """A finished dish can be kept hot to wait longer for serving (up to Step.keeps_hot): in a warming drawer or
        hot cupboard, or in an oven turned down to WARM_TEMP. It takes a space there from when it's done until it's
        served; an oven keeping food warm can't cook anything hotter at the same time (see _appliances)."""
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
            places = []
            if warmers:
                lit = m.NewBoolVar(f'warmer_{step.id}')
                size = m.NewIntVar(0, SAFE_HOT_HOLD, f'warmer_for_{step.id}')
                warmer_intervals.append(m.NewOptionalIntervalVar(self.end[step.id], size, served, lit, f'warmer_iv_{step.id}'))
                self.preferences.append(lit)  # Only when it helps...
                places.append((lit, 'warmer'))
            for oven in ovens:
                lit = m.NewBoolVar(f'warm_{step.id}_{oven.id}')
                size = m.NewIntVar(0, SAFE_HOT_HOLD, f'warm_for_{step.id}_{oven.id}')
                self.warm_in[oven.id].append((step, m.NewOptionalIntervalVar(self.end[step.id], size, served, lit,
                                                                             f'warm_iv_{step.id}_{oven.id}')))
                self.preferences.append(2 * lit)  # ...and a warmer before an oven someone may need.
                places.append((lit, oven.id))
            hot = m.NewBoolVar(f'hot_{step.id}')
            m.Add(sum(lit for lit, _ in places) == hot)
            self.kept_hot[step.id] = hot
            self.kept_where[step.id] = places
        if warmer_intervals:
            m.AddCumulative(warmer_intervals, [1] * len(warmer_intervals), sum(u.capacity for u in warmers))

    def _over(self, step_id):
        """How far past its waiting limit a step's result may sit: 0 normally; a penalised variable when stretched."""
        if not self.soft_holds:
            return 0
        if step_id not in self.over_of:
            over = self.model.NewIntVar(0, 24 * 60, f'over_{step_id}')
            self.over_of[step_id] = over
            self.overs.append(spoil_weight(self.steps[step_id].hold_after) * over)
        return self.over_of[step_id]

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
        """Every hands-on moment goes to exactly one chef who has the skill and is free; nobody does two at once."""
        m, data = self.model, self.data
        if not data.chefs:
            return
        busy = defaultdict(list)
        minutes = defaultdict(list)
        for step in data.steps:
            if step.done:
                continue
            allowed = candidate_chefs(step, data)
            for k, (off, mins) in enumerate(step.attention_segments()):
                if data.now is not None and step.pinned_start is not None and step.pinned_start + off + mins <= data.now:
                    continue  # A moment that's already happened (the start of something under way).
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
            away = [] if 'windows' in self.relax else unavailable(chef, data)
            intervals = busy[chef.id] + [m.NewIntervalVar(a, b - a, b, f'away_{chef.id}_{a}') for a, b in away]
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
            task['wait'] = min((solver.Value(w) for w in self.wait_of.get(step.id, [])), default=0)
            task['hold'] = step.hold_after
            task['over'] = solver.Value(self.over_of[step.id]) if step.id in self.over_of else 0
            task['final'] = step.final
            task['serve'] = step.serve
            task['kept_hot'] = bool(step.id in self.kept_hot and solver.Value(self.kept_hot[step.id]))
            task['kept_in'] = next((place for lit, place in self.kept_where.get(step.id, []) if solver.Value(lit)), None)
            task['kept_until'] = solver.Value(self.delay) + step.serve if task['kept_hot'] else None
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
            'chefs': chef_lists(tasks, self.data.chefs),
        }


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
        if step.final and delay + step.serve - t['end'] >= 10 and not t.get('over'):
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
                                  'start': seg['start'], 'end': seg['end'], 'part': seg['part'],
                                  'unskilled': bool(seg.get('unskilled'))})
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
        by_unit[t['kept_in']].append((t['end'], t['kept_until'], WARM_TEMP))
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
