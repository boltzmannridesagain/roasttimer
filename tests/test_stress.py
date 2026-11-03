"""The stress test's plan checker catches broken rules, and a small stress run works end to end."""
import copy

from planner.check import check_plan
from planner.solver import solve
from planner.types import Chef, PlanInput

from .test_any_cooking import unit
from .test_planner_kitchen import oven, step


def planned():
    a = step('chicken', 60, 'oven', (170, 190), trays=2, hold=20)
    b = step('potatoes', 50, 'oven', (190, 210), trays=2, hold=10)
    a.attention, b.attention = [(0, 5), (55, 5)], [(0, 5), (45, 5)]
    data = PlanInput(steps=[a, b], units=oven(capacity=3) + [unit('hob')], chefs=[Chef(id='1', name='You')])
    return data, solve(data)


def test_a_real_plan_keeps_every_rule():
    data, result = planned()
    assert result['status'] in ('planned', 'stretched') and check_plan(data, result) == []


def test_broken_rules_are_caught():
    data, result = planned()
    bad = copy.deepcopy(result)
    t = bad['tasks'][0]
    t['end'] += 5
    assert any('lasts' in b for b in check_plan(data, bad))

    bad = copy.deepcopy(result)
    a, b = bad['tasks']
    b['start'], b['end'] = a['start'], a['start'] + (b['end'] - b['start'])
    b['segments'][0].update(start=a['start'], end=a['start'] + 5)
    broken = check_plan(data, bad)
    assert any('holds 4' in x for x in broken) or any('two temperatures' in x for x in broken)

    # Two jobs away from an appliance at once (peeling while chopping) is never allowed.
    prep = PlanInput(steps=[step('peel', 10, hold=60), step('chop', 10, hold=60)], chefs=[Chef(id='1', name='You')])
    bad = copy.deepcopy(solve(prep))
    a, b = bad['tasks']
    b['start'], b['end'] = a['start'], a['end']
    b['segments'][0].update(start=a['start'], end=a['end'])
    assert any('two hands-on jobs away from an appliance' in x for x in check_plan(prep, bad))

    bad = copy.deepcopy(result)
    for t in bad['tasks']:
        t['start'] -= 200
        t['end'] -= 200
        for s in t['segments']:
            s['start'] -= 200
            s['end'] -= 200
    assert any('food safety' in x for x in check_plan(data, bad))


def test_a_small_stress_run(library):
    from meals.stress import run, summary

    results = run(count=6, seed=3)
    assert len(results) == 6 and all(r['broken'] == [] for r in results)
    assert summary(results)['meals'] == 6
