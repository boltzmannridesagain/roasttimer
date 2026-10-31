"""Phase 1 scheduler: appliances with counts and space, and oven temperatures."""
from planner.solver import solve, temps_clash
from planner.types import ApplianceUnit, Link, PlanInput, Step


def oven(n=1, capacity=3, max_temp=250, fan=True):
    return [ApplianceUnit(id=f'oven:{i}', appliance='oven', name=f'Oven {i + 1}' if n > 1 else 'Oven', kind='oven',
                          capacity=capacity, max_temp=max_temp, is_fan=fan) for i in range(n)]


def rings(n):
    return [ApplianceUnit(id=f'hob:{i}', appliance='hob', name=f'Hob ring {i + 1}', kind='hob') for i in range(n)]


def step(id, duration, kind=None, temp=None, trays=1, hold=0, after=None, max_gap=None):
    return Step(id=id, dish=id, dish_name=id.title(), name=f'Cook {id}', duration=duration, appliance_kind=kind,
                temp_min=temp[0] if temp else None, temp_max=temp[1] if temp else None, trays=trays,
                hold_after=hold, final=True, after=[Link(after, 0, max_gap)] if after else [])


def by_id(result):
    return {t['step']: t for t in result['tasks']}


def overlap(a, b):
    return a['start'] < b['end'] and b['start'] < a['end']


def test_dishes_share_an_oven_when_temperatures_agree_and_there_is_space():
    result = solve(PlanInput(steps=[step('chicken', 90, 'oven', (170, 190)), step('stuffing', 30, 'oven', (180, 200))],
                             units=oven()))
    tasks = by_id(result)
    assert tasks['chicken']['end'] == 0 and tasks['stuffing']['end'] == 0
    assert tasks['stuffing']['temp'] == 180  # The setting that suits both.


def test_clashing_temperatures_take_turns_in_one_oven():
    steps = [step('chicken', 60, 'oven', (170, 180), hold=30), step('yorkshires', 20, 'oven', (220, 230))]
    tasks = by_id(solve(PlanInput(steps=steps, units=oven())))
    assert not overlap(tasks['chicken'], tasks['yorkshires'])


def test_clashing_temperatures_use_both_ovens_when_there_are_two():
    steps = [step('chicken', 60, 'oven', (170, 180)), step('yorkshires', 20, 'oven', (220, 230))]
    tasks = by_id(solve(PlanInput(steps=steps, units=oven(2))))
    assert tasks['chicken']['end'] == 0 and tasks['yorkshires']['end'] == 0
    assert tasks['chicken']['unit'] != tasks['yorkshires']['unit']


def test_oven_space_is_shared_by_trays():
    steps = [step('potatoes', 50, 'oven', (180, 200), trays=2), step('parsnips', 40, 'oven', (180, 200), trays=2, hold=60)]
    tasks = by_id(solve(PlanInput(steps=steps, units=oven(capacity=3))))
    assert not overlap(tasks['potatoes'], tasks['parsnips'])
    tasks = by_id(solve(PlanInput(steps=steps, units=oven(capacity=4))))
    assert overlap(tasks['potatoes'], tasks['parsnips'])


def test_each_hob_ring_holds_one_pan():
    steps = [step(name, 15, 'hob', hold=40) for name in ('carrots', 'peas', 'sprouts')]
    tasks = by_id(solve(PlanInput(steps=steps, units=rings(2))))
    units = [tasks[n]['unit'] for n in ('carrots', 'peas', 'sprouts')]
    assert all(units)
    busy = [t for t in tasks.values()]
    for i, a in enumerate(busy):
        for b in busy[i + 1:]:
            if a['unit'] == b['unit']:
                assert not overlap(a, b)


def test_missing_appliance_is_a_plain_problem():
    result = solve(PlanInput(steps=[step('peas', 5, 'microwave')], units=oven()))
    assert result['status'] == 'impossible'
    assert "doesn't have one" in result['problems'][0]['message']


def test_too_hot_or_too_big_for_any_oven():
    result = solve(PlanInput(steps=[step('pizza', 10, 'oven', (300, 320))], units=oven(max_temp=250)))
    assert result['problems'][0]['kind'] == 'temperature'
    result = solve(PlanInput(steps=[step('turkey', 200, 'oven', (160, 180), trays=5)], units=oven(capacity=3)))
    assert result['problems'][0]['kind'] == 'space'


def test_follow_on_oven_step_stays_in_the_same_oven():
    heat = Step(id='heat', dish='y', dish_name='Yorkshires', name='Heat the tins', duration=10, appliance_kind='oven',
                temp_min=220, temp_max=230)
    bake = Step(id='bake', dish='y', dish_name='Yorkshires', name='Bake', duration=20, appliance_kind='oven',
                temp_min=220, temp_max=230, final=True, after=[Link('heat', 0, 0)])
    tasks = by_id(solve(PlanInput(steps=[heat, bake], units=oven(2))))
    assert tasks['heat']['unit'] == tasks['bake']['unit']
    assert tasks['heat']['end'] == tasks['bake']['start']


def test_oven_reminders_preheat_change_and_turn_off():
    steps = [step('chicken', 60, 'oven', (170, 180), hold=40), step('yorkshires', 20, 'oven', (220, 230))]
    result = solve(PlanInput(steps=steps, units=oven()))
    texts = [r['text'] for r in result['reminders']]
    assert texts[0] == 'Turn on the oven to 170°C'
    assert result['reminders'][0]['at'] == by_id(result)['chicken']['start'] - 15
    assert 'Turn the oven up to 220°C' in texts
    assert texts[-1] == 'Turn off the oven'


def test_conventional_oven_shows_twenty_degrees_more():
    result = solve(PlanInput(steps=[step('chicken', 60, 'oven', (170, 180))], units=oven(fan=False)))
    assert result['tasks'][0]['temp'] == 190


def test_temperature_ranges():
    a = step('a', 1, 'oven', (170, 190))
    assert not temps_clash(a, step('b', 1, 'oven', (190, 200)))
    assert temps_clash(a, step('c', 1, 'oven', (200, 220)))
    assert not temps_clash(a, step('d', 1, 'oven'))


def test_the_first_listed_oven_is_used_when_either_would_do():
    units = [ApplianceUnit(id='main', appliance='main', name='Main oven', kind='oven', capacity=4),
             ApplianceUnit(id='top', appliance='top', name='Top oven', kind='oven', capacity=2, is_fan=False)]
    result = solve(PlanInput(steps=[step('chicken', 60, 'oven', (170, 190))], units=units))
    assert result['tasks'][0]['unit'] == 'main'
