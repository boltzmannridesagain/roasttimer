"""Phase 0 scheduler: steps in order, everything ready by serving, nothing waiting longer than allowed."""
from planner.solver import solve
from planner.types import Link, PlanInput, Step


def chain(dish, *steps, hold_last=0):
    """Steps of one dish in order. Each item: (name, duration, hold_after)."""
    out = []
    for i, (name, duration, hold) in enumerate(steps):
        out.append(Step(
            id=f'{dish}-{i}', dish=dish, dish_name=dish.title(), name=name, duration=duration,
            hold_after=hold,
            after=[Link(f'{dish}-{i - 1}', 0, out[-1].hold_after)] if i else [],
            final=i == len(steps) - 1,
        ))
    return out


def by_id(result):
    return {t['step']: t for t in result['tasks']}


def test_single_dish_works_back_from_serving():
    result = solve(PlanInput(steps=chain('chicken', ('Prepare', 10, 0), ('Roast', 90, 0), ('Rest', 15, 0))))
    tasks = by_id(result)
    assert result['status'] == 'planned'
    assert tasks['chicken-2']['end'] == 0
    assert tasks['chicken-2']['start'] == -15
    assert tasks['chicken-1']['start'] == -105
    assert tasks['chicken-0']['start'] == -115
    assert result['start'] == -115


def test_steps_start_as_late_as_possible_when_they_can_wait():
    # Peeled potatoes can wait up to 2 hours, but the plan shouldn't make them wait at all.
    result = solve(PlanInput(steps=chain('potatoes', ('Peel', 15, 120), ('Boil', 20, 0))))
    tasks = by_id(result)
    assert tasks['potatoes-0']['end'] == tasks['potatoes-1']['start']
    assert tasks['potatoes-1']['end'] == 0


def test_pinned_start_is_kept_and_waits_are_respected():
    steps = chain('carrots', ('Peel', 10, 60), ('Boil', 15, 0))
    steps[0].pinned_start = -60
    tasks = by_id(solve(PlanInput(steps=steps)))
    assert tasks['carrots-0']['start'] == -60
    assert tasks['carrots-1']['end'] == 0


def test_pin_that_breaks_the_waiting_limit_is_reported():
    steps = chain('carrots', ('Peel', 10, 5), ('Boil', 15, 0))
    steps[0].pinned_start = -120  # Peeled 2 hours early, but they can only wait 5 minutes.
    result = solve(PlanInput(steps=steps))
    assert result['status'] == 'stretched'  # Still a plan, with the over-long wait and its cause named.
    assert [p['kind'] for p in result['problems']] == ['wait', 'pins']
    assert result['problems'][1]['steps'] == ['carrots-0']


def test_several_dishes_each_ready_for_serving():
    steps = chain('beef', ('Roast', 80, 30), ('Rest', 20, 10)) + chain('peas', ('Boil', 5, 0))
    result = solve(PlanInput(steps=steps))
    tasks = by_id(result)
    assert tasks['peas-0']['end'] == 0
    assert tasks['beef-1']['end'] == 0
    assert result['start'] == -100


def test_cross_dish_link_gravy_after_meat():
    steps = chain('beef', ('Roast', 80, 0), ('Rest', 20, 0)) + chain('gravy', ('Make gravy', 15, 0))
    steps[-1].after.append(Link('beef-0'))
    tasks = by_id(solve(PlanInput(steps=steps)))
    assert tasks['gravy-0']['start'] >= tasks['beef-0']['end']
    assert tasks['gravy-0']['end'] == 0


def test_bad_inputs_are_reported_not_crashed():
    result = solve(PlanInput(steps=[Step(id='x', dish='d', dish_name='D', name='Nothing', duration=0, final=True)]))
    assert result['status'] == 'impossible'
    assert 'no duration' in result['problems'][0]['message']


def test_same_input_gives_same_plan():
    steps = chain('beef', ('Roast', 80, 30), ('Rest', 20, 10)) + chain('peas', ('Boil', 5, 0))
    a, b = solve(PlanInput(steps=steps)), solve(PlanInput(steps=steps))
    a.pop('timing'), b.pop('timing')  # How long it took varies; the plan doesn't.
    assert a == b
