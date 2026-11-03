"""Phase 2 scheduler: chefs, their skills and free times, and hands-on versus hands-off time."""
from planner.solver import solve, unavailable
from planner.types import Chef, Link, PlanInput, Step


def step(id, duration, skill=None, attention=None, hold=0, chef=None, after=None):
    return Step(id=id, dish=id, dish_name=id.title(), name=f'Do {id}', duration=duration, skill=skill,
                skill_name=skill, attention=attention, hold_after=hold, final=after is None, pinned_chef=chef,
                after=[Link(after, 0, 600)] if after else [])


def by_id(result):
    return {t['step']: t for t in result['tasks']}


def busy(result, chef_id):
    return sorted((s['start'], s['end']) for t in result['tasks'] for s in t['segments'] if s['chef'] == chef_id)


def no_overlaps(spans):
    return all(a[1] <= b[0] for a, b in zip(spans, spans[1:]))


def test_one_chef_never_does_two_hands_on_jobs_at_once():
    steps = [step('peel', 20, hold=60), step('chop', 15, hold=60), step('mix', 10, hold=60)]
    result = solve(PlanInput(steps=steps, chefs=[Chef(id='a', name='Alex')]))
    assert no_overlaps(busy(result, 'a'))
    assert result['chefs'][0]['minutes'] == 45


def test_two_chefs_work_in_parallel():
    steps = [step('peel', 20), step('chop', 20)]
    result = solve(PlanInput(steps=steps, chefs=[Chef(id='a', name='Alex'), Chef(id='b', name='Bo')]))
    tasks = by_id(result)
    assert tasks['peel']['end'] == 0 and tasks['chop']['end'] == 0
    assert {tasks['peel']['segments'][0]['chef'], tasks['chop']['segments'][0]['chef']} == {'a', 'b'}


def test_hands_off_time_frees_the_chef():
    # Roasting needs someone for 5 minutes at each end; peeling fits in the middle.
    roast = step('roast', 60, attention=[(0, 5), (55, 5)])
    peel = step('peel', 30, hold=30)
    result = solve(PlanInput(steps=[roast, peel], chefs=[Chef(id='a', name='Alex')]))
    tasks = by_id(result)
    assert tasks['roast']['end'] == 0 and tasks['peel']['end'] <= 0
    assert tasks['roast']['start'] == -60  # Not pushed earlier by the peeling.
    assert [s['part'] for s in tasks['roast']['segments']] == ['start', 'finish']


def test_skills_decide_who_does_what():
    chefs = [Chef(id='a', name='Alex', skills={'peel'}), Chef(id='b', name='Bo', skills={'carve'})]
    result = solve(PlanInput(steps=[step('peel', 10, 'peel'), step('carve', 10, 'carve')], chefs=chefs))
    tasks = by_id(result)
    assert tasks['peel']['segments'][0]['chef_name'] == 'Alex'
    assert tasks['carve']['segments'][0]['chef_name'] == 'Bo'


def test_when_nobody_has_the_skill_the_plan_says_it_cant_be_done():
    result = solve(PlanInput(steps=[step('carve', 10, 'carve')], chefs=[Chef(id='a', name='Alex', skills={'peel'})]))
    assert result['status'] == 'impossible'
    problem = result['problems'][0]
    assert problem['kind'] == 'skill'
    assert problem['message'] == 'Nobody cooking is ticked for carve: "Do carve" needs it.'
    assert 'Tick carve for someone' in problem['suggestion']


def test_someone_ticked_for_it_is_still_preferred():
    chefs = [Chef(id='a', name='Alex', skills={'peel'}), Chef(id='b', name='Bo', skills={'carve'})]
    steps = [step('carve', 10, 'carve', hold=60), step('carve2', 10, 'carve', hold=60)]
    result = solve(PlanInput(steps=steps, chefs=chefs))
    assert {s['chef_name'] for t in result['tasks'] for s in t['segments']} == {'Bo'}
    assert result['problems'] == []


def test_free_times_are_respected():
    # Sam only arrives 30 minutes before serving; the 60-minute job has to go to Alex.
    chefs = [Chef(id='a', name='Alex'), Chef(id='s', name='Sam', windows=[(-30, 60)])]
    result = solve(PlanInput(steps=[step('long', 60), step('short', 20)], chefs=chefs))
    tasks = by_id(result)
    assert tasks['long']['segments'][0]['chef'] == 'a'
    for start, end in busy(result, 's'):
        assert start >= -30


def test_a_step_can_be_given_to_one_chef():
    chefs = [Chef(id='a', name='Alex'), Chef(id='b', name='Bo')]
    result = solve(PlanInput(steps=[step('carve', 10, chef='b')], chefs=chefs))
    assert result['tasks'][0]['segments'][0]['chef'] == 'b'


def test_a_job_given_to_someone_not_ticked_for_it_cant_be_done():
    chefs = [Chef(id='a', name='Alex', skills=set()), Chef(id='b', name='Bo', skills={'carve'})]
    result = solve(PlanInput(steps=[step('carve', 10, 'carve', chef='a')], chefs=chefs))
    assert result['status'] == 'impossible'
    assert result['problems'][0]['message'] == 'Carve: "Do carve" is given to Alex, who isn\'t ticked for carve.'
    assert 'Tick carve for Alex' in result['problems'][0]['suggestion']


def test_a_job_given_to_someone_not_cooking_is_still_a_problem():
    result = solve(PlanInput(steps=[step('carve', 10, 'carve', chef='z')], chefs=[Chef(id='a', name='Alex')]))
    assert result['status'] == 'impossible'
    assert "isn't cooking this meal" in result['problems'][0]['message']


def test_a_cook_can_watch_two_pans_at_once():
    # Two 10-minute pans that need watching the whole time, both best at serving: one cook does them side by side
    # rather than finishing one 10 minutes early.
    from planner.types import ApplianceUnit
    rings = [ApplianceUnit(id=f'h{i}', appliance='h', name=f'Ring {i}', kind='hob') for i in range(2)]
    steps = [Step(id=n, dish=n, dish_name=n.title(), name=f'Fry {n}', duration=10, appliance_kind='hob', hold_after=3,
                  final=True) for n in ('eggs', 'mushrooms')]
    result = solve(PlanInput(steps=steps, units=rings, chefs=[Chef(id='a', name='Alex')]))
    tasks = by_id(result)
    assert tasks['eggs']['end'] >= -3 and tasks['mushrooms']['end'] >= -3
    assert result['status'] == 'planned'


def test_but_not_two_jobs_away_from_an_appliance():
    result = solve(PlanInput(steps=[step('peel', 10, hold=3), step('chop', 10, hold=3)], chefs=[Chef(id='a', name='Alex')]))
    assert no_overlaps(busy(result, 'a'))


def test_a_long_spell_of_two_things_at_once_is_flagged():
    from planner.types import ApplianceUnit
    rings = [ApplianceUnit(id=f'h{i}', appliance='h', name=f'Ring {i}', kind='hob') for i in range(2)]
    steps = [Step(id=n, dish=n, dish_name=n.title(), name=f'Fry {n}', duration=20, appliance_kind='hob', hold_after=0,
                  final=True) for n in ('eggs', 'mushrooms')]
    result = solve(PlanInput(steps=steps, units=rings, chefs=[Chef(id='a', name='Alex')]))
    assert result['status'] == 'stretched'
    assert any(p['kind'] == 'busy' and p['message'].startswith('Alex would be doing two things at once')
               for p in result['problems'])


def test_work_is_shared_out_evenly():
    steps = [step(f'job{i}', 10, hold=120) for i in range(4)]
    result = solve(PlanInput(steps=steps, chefs=[Chef(id='a', name='Alex'), Chef(id='b', name='Bo')]))
    assert sorted(c['minutes'] for c in result['chefs']) == [20, 20]


def test_unavailable_blocks():
    data = PlanInput(steps=[], earliest=-100)
    assert unavailable(Chef(id='a', name='A'), data) == []
    assert unavailable(Chef(id='a', name='A', windows=[(-60, -30), (-10, 1440)]), data) == [(-101, -60), (-30, -10)]
