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


def test_nobody_with_the_skill_is_explained():
    result = solve(PlanInput(steps=[step('carve', 10, 'carve')], chefs=[Chef(id='a', name='Alex', skills={'peel'})]))
    assert result['status'] == 'impossible'
    assert 'nobody cooking can' in result['problems'][0]['message']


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


def test_given_to_someone_who_cannot_do_it():
    chefs = [Chef(id='a', name='Alex', skills=set())]
    result = solve(PlanInput(steps=[step('carve', 10, 'carve', chef='a')], chefs=chefs))
    assert "Alex, who can't do carve" in result['problems'][0]['message']


def test_work_is_shared_out_evenly():
    steps = [step(f'job{i}', 10, hold=120) for i in range(4)]
    result = solve(PlanInput(steps=steps, chefs=[Chef(id='a', name='Alex'), Chef(id='b', name='Bo')]))
    assert sorted(c['minutes'] for c in result['chefs']) == [20, 20]


def test_unavailable_blocks():
    data = PlanInput(steps=[], earliest=-100)
    assert unavailable(Chef(id='a', name='A'), data) == []
    assert unavailable(Chef(id='a', name='A', windows=[(-60, -30), (-10, 1440)]), data) == [(-101, -60), (-30, -10)]
