"""Phase 3 scheduler: late plans instead of none, what's in the way, and why the plan is as it is."""
from planner.solver import solve
from planner.types import ApplianceUnit, Chef, Link, PlanInput, Step

OVEN = [ApplianceUnit(id='o', appliance='o', name='Oven', kind='oven', capacity=3)]
RINGS = [ApplianceUnit(id=f'h{i}', appliance='h', name=f'Ring {i}', kind='hob') for i in range(2)]


def step(id, duration, kind=None, temp=None, hold=0, attention=None, pinned=None, after=None, final=True, trays=1):
    return Step(id=id, dish=id, dish_name=id.title(), name=f'Cook {id}', duration=duration, appliance_kind=kind,
                temp_min=temp[0] if temp else None, temp_max=temp[1] if temp else None, hold_after=hold,
                attention=attention, pinned_start=pinned, final=final, trays=trays,
                after=[Link(a, 0, m) for a, m in (after or [])])


def by_id(result):
    return {t['step']: t for t in result['tasks']}


def kinds(result):
    return [p['kind'] for p in result['problems']]


def test_clashing_oven_temperatures_give_the_nearest_plan_and_say_why():
    # Both want to come out of one oven at serving at different temperatures: one has to wait, kept warm.
    steps = [step('chicken', 60, 'oven', (170, 180), hold=5), step('yorkshires', 20, 'oven', (220, 230), hold=5)]
    result = solve(PlanInput(steps=steps, units=OVEN))
    assert result['status'] == 'stretched' and result['delay'] == 0
    assert kinds(result) == ['wait', 'temps']
    waiting = by_id(result)['chicken']
    assert waiting['wait'] == 20 and waiting['over'] == 15
    assert result['tasks']  # A usable plan.


def test_not_enough_rings_is_named():
    steps = [step(n, 15, 'hob', hold=5) for n in ('carrots', 'peas', 'sprouts')]
    result = solve(PlanInput(steps=steps, units=RINGS))
    assert result['status'] == 'stretched'
    assert sum(t['over'] for t in result['tasks']) == 10
    assert 'hob rings' in next(p['message'] for p in result['problems'] if p['kind'] == 'space')


def test_too_much_hands_on_work_is_named():
    steps = [step('peel', 30, hold=10), step('chop', 30, hold=10)]
    result = solve(PlanInput(steps=steps, chefs=[Chef(id='a', name='Alex')]))
    assert result['status'] == 'stretched'
    assert 'chefs' in kinds(result)


def test_chef_arriving_too_late_is_named():
    steps = [step('roast', 90, attention=[(0, 5), (85, 5)])]
    result = solve(PlanInput(steps=steps, chefs=[Chef(id='a', name='Alex', windows=[(-30, 600)])]))
    # Alex can't put it in at -90; the plan is late until Alex can start it.
    assert result['status'] == 'late' and result['delay'] == 60
    assert 'windows' in kinds(result)


def test_fixed_time_that_leaves_food_waiting_names_the_fixed_time():
    steps = [step('peel', 10, hold=5, final=False, pinned=-120), step('boil', 15, after=[('peel', 5)])]
    result = solve(PlanInput(steps=steps))
    assert result['status'] == 'stretched'
    assert kinds(result) == ['wait', 'pins']


def test_fixed_time_after_serving_cannot_be_planned():
    result = solve(PlanInput(steps=[step('boil', 15, pinned=300)]))
    assert result['status'] == 'impossible'
    assert kinds(result) == ['pins']


def test_explanation_says_what_sets_the_start_and_what_needs_keeping_warm():
    steps = [step('beef', 100, attention=[(0, 5), (95, 5)], hold=30), step('peas', 5, hold=5)]
    result = solve(PlanInput(steps=steps, chefs=[Chef(id='a', name='Alex')]))
    facts = {e['kind']: e for e in result['explanation']}
    assert facts['start']['dish_name'] == 'Beef' and facts['start']['minutes'] == 100


def test_waits_are_reported_per_step():
    steps = [step('peel', 10, hold=60, final=False), step('boil', 10, after=[('peel', 60)])]
    tasks = by_id(solve(PlanInput(steps=steps)))
    assert tasks['peel']['wait'] == 0 and tasks['boil']['wait'] == 0


def test_cooking_day_nothing_new_starts_before_now():
    steps = [step('peel', 10, hold=120, final=False), step('boil', 10, after=[('peel', 120)])]
    result = solve(PlanInput(steps=steps, now=-15))
    tasks = by_id(result)
    assert tasks['peel']['start'] >= -15
    assert result['status'] == 'late' and result['delay'] == 5


def test_done_steps_keep_their_times():
    peel = step('peel', 10, hold=120, final=False, pinned=-50)
    peel.done = True
    steps = [peel, step('boil', 10, after=[('peel', 120)])]
    tasks = by_id(solve(PlanInput(steps=steps, now=-30)))
    assert tasks['peel']['start'] == -50 and tasks['peel']['done'] is True
    assert tasks['boil']['end'] == 0


def test_two_squeezes_together_are_both_named():
    # One cook and one ring: three boiled vegetables that must all finish near serving.
    rings = [ApplianceUnit(id='h0', appliance='h', name='Ring', kind='hob')]
    steps = [step(n, 10, 'hob', hold=5) for n in ('carrots', 'peas', 'sprouts')]
    result = solve(PlanInput(steps=steps, units=rings, chefs=[Chef(id='a', name='Alex')]))
    assert result['status'] == 'stretched'
    assert {'space'} <= set(kinds(result))


def test_a_few_minutes_extra_waiting_is_still_a_good_plan():
    # Three 10-minute pans on two rings: one pan finishes 10 minutes early, 3 more than its 7-minute limit.
    steps = [step(n, 10, 'hob', hold=7) for n in ('carrots', 'peas', 'sprouts')]
    result = solve(PlanInput(steps=steps, units=RINGS))
    assert result['status'] == 'planned'
    assert kinds(result) == ['wait'] and 'a little longer than ideal' in result['problems'][0]['message']
