"""Oven steps needing more trays than any oven holds are cooked in batches."""
from meals.planning import split_into_batches
from planner.solver import solve
from planner.types import ApplianceUnit, Link, PlanInput, Step

OVEN = [ApplianceUnit(id='o', appliance='o', name='Oven', kind='oven', capacity=3)]


def test_five_trays_in_a_three_shelf_oven_become_two_batches():
    prep = Step(id='1', dish='w', dish_name='Wings', name='Season the wings', duration=5, hold_after=120)
    bake = Step(id='2', dish='w', dish_name='Wings', name='Bake the wings', duration=35, appliance_kind='oven',
                temp_min=180, temp_max=200, trays=5, hold_after=15, final=True, after=[Link('1', 0, 120)])
    steps = split_into_batches([prep, bake], OVEN)
    assert [s.name for s in steps] == ['Season the wings', 'Bake the wings (batch 1 of 2)', 'Bake the wings (batch 2 of 2)']
    assert [s.trays for s in steps[1:]] == [3, 2]
    assert [s.meal_step for s in steps[1:]] == ['2', '2'] and steps[2].id == '2~2'
    result = solve(PlanInput(steps=steps, units=OVEN))
    tasks = {t['step']: t for t in result['tasks']}
    assert result['status'] in ('planned', 'stretched')
    assert tasks['2']['start'] <= tasks['2~2']['start']  # Batch 1 goes in first.
    assert tasks['2']['end'] <= tasks['2~2']['start'] or tasks['2~2']['end'] <= tasks['2']['start']
    assert {tasks['2']['meal_step'], tasks['2~2']['meal_step']} == {'2'}


def test_steps_waiting_for_a_batched_step_wait_for_every_batch():
    bake = Step(id='b', dish='y', dish_name='Y', name='Bake', duration=20, appliance_kind='oven', trays=4)
    after = Step(id='s', dish='y', dish_name='Y', name='Serve up', duration=5, final=True, after=[Link('b', 0, 30)])
    steps = split_into_batches([bake, after], OVEN)
    assert [link.step for link in steps[-1].after] == ['b', 'b~2']


def test_steps_that_fit_are_left_alone():
    bake = Step(id='b', dish='y', dish_name='Y', name='Bake', duration=20, appliance_kind='oven', trays=3)
    assert split_into_batches([bake], OVEN) == [bake]
