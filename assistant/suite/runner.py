"""The chat test suite: a persona (personas.py) is set up with their kitchen and helpers, a second model plays them
through one of the test chats (scenarios.py), and the result is checked. Everything runs against the real model
and costs a little; every call is logged as a ModelCall like any other."""
import json
import random
import re
from datetime import timedelta

from django.db.models import Sum
from django.utils import timezone

from assistant.chat import ChatRefused, open_question, run_turn
from assistant.llm import LLMError, converse
from assistant.models import ChatMessage, ModelCall
from core import actions as kitchen
from core.households import create_household
from meals import actions as meals
from recipes.models import Dish

from .follow_ons import chat_rng, draw_count

PLAYER = """You are playing a person using a meal-planning chat app, to test it. Stay in character.

Who you are: {name}, {age}. {about}
How you write: {style}
Your habits: {habits}
Your kitchen: {kitchen_text}
Who cooks (the app already knows them): {chefs_text}

What you want from this chat: {goal}
{changes}
Write only what this person would type, in their style. Never mention testing or that you are an AI. Give the facts in
your goal when they're relevant (times, numbers, dishes); don't invent extra requirements. Reply with JSON only, one of:
  {{"say": "<the message>"}}
  {{"answers": [{{"selected": ["<option exactly as shown>", ...], "other": "<anything not listed, or empty>"}}, ...]}}
     (to answer a question card: one entry per question, in order; tick options that fit your goal)
  {{"done": true}}   (when there's nothing more you'd say)"""


def suits(scenario, persona):
    """A chat suits a persona it names; otherwise any persona with an oven (most chats assume one)."""
    if scenario['personas']:
        return persona['id'] in scenario['personas']
    return any(a['kind'] == 'oven' for a in persona['kitchen'])


def pick_pairs(scenarios, personas, seed=1):
    """Each test chat with one persona that suits it, spread so every persona gets used."""
    rng = random.Random(seed)
    counts = {p['id']: 0 for p in personas}
    pairs = []
    for s in scenarios:
        allowed = [p for p in personas if suits(s, p)] or personas
        least = min(counts[p['id']] for p in allowed)
        choice = rng.choice([p for p in allowed if counts[p['id']] == least])
        counts[choice['id']] += 1
        pairs.append((s, choice))
    return pairs


def set_up(persona, started):
    household = create_household(guest_key=f'suite-{persona["id"]}-{started.timestamp()}-{random.random()}')
    household.appliances.all().delete()
    for spec in persona['kitchen']:
        kitchen.add_appliance(household, dict(spec))
    household.chefs.all().delete()
    chefs = [kitchen.add_chef(household, {'name': c['name'], 'skills': c.get('skills')}) for c in persona['chefs']]
    serve = (timezone.localtime() + timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0)
    meal = meals.create_meal(household, {'name': 'New meal', 'serve_at': serve.isoformat()})
    for chef, spec in zip(chefs, persona['chefs']):
        if spec.get('windows'):
            meals.set_meal_chef(meal, chef.id, spec['windows'])
    return household, meal


def card_text(question):
    lines = ['The app shows a question card:']
    for i, q in enumerate(question.content['questions'], 1):
        kind = 'tick any' if q['multiple'] else 'choose one'
        other = ' (or "Something else" with a text box)' if q['allow_other'] else ''
        lines.append(f'  Q{i}. {q["question"]} [{kind}]{other}: ' + ' | '.join(q['options']))
    return '\n'.join(lines)


def transcript_text(meal):
    lines = []
    for m in meal.chat_messages.order_by('id'):
        if m.kind == ChatMessage.USER and m.text:
            lines.append(f'You: {m.text}')
        elif m.kind == ChatMessage.ASSISTANT and m.text:
            lines.append(f'App: {m.text}')
        elif m.kind == ChatMessage.TOOL and m.notes:
            lines.append('App changed: ' + '; '.join(m.notes))
        elif m.kind == ChatMessage.QUESTION:
            lines.append(card_text(m))
    return '\n'.join(lines)


def kitchen_text(persona):
    parts = []
    for a in persona['kitchen']:
        if a['kind'] == 'oven':
            parts.append(f'{a["name"]} ({"fan" if a.get("is_fan", True) else "conventional"}, {a.get("capacity", 3)} shelves)')
        elif a['kind'] == 'hob':
            parts.append(f'{a["name"]} ({a.get("count", 4)} rings)')
        else:
            parts.append(a['name'])
    return ', '.join(parts)


def chefs_text(persona):
    parts = []
    for c in persona['chefs']:
        text = c['name'] + (f' (only: {", ".join(c["skills"])})' if c.get('skills') else '')
        if c.get('windows'):
            text += ' free from ' + ', '.join(w['from'] for w in c['windows'] if w.get('from'))
        parts.append(text)
    return '; '.join(parts) + ' (the first is you)'


def play(persona, scenario, meal, instruction):
    """One move from the simulated person."""
    said = scenario.get('_said', [])
    changes = ('Since then you have changed your mind (these replace the goal above where they differ): '
               + ' Then: '.join(said) + '\n') if said else ''
    system = PLAYER.format(**persona, goal=scenario['goal'], changes=changes, kitchen_text=kitchen_text(persona),
                           chefs_text=chefs_text(persona))
    so_far = transcript_text(meal) or '(nothing yet)'
    text = f'The conversation so far:\n{so_far}\n\nYour next move: {instruction}'
    response = converse([{'role': 'user', 'content': [{'text': text}]}], system=system, purpose='suite_user',
                        max_tokens=2000)
    raw = ' '.join(b['text'] for b in response['output']['message']['content'] if 'text' in b)
    match = re.search(r'\{.*\}', raw, re.S)
    try:
        return json.loads(match.group(0)) if match else {'say': raw.strip()}
    except json.JSONDecodeError:
        return {'say': raw.strip()}


def snapshot(meal):
    """What an undo or "no change" is checked against: the dishes and their amounts, people and serve time."""
    meal.refresh_from_db()
    return {'dishes': sorted((d.name.lower(), float(d.quantity)) for d in meal.dishes.all()),
            'guests': meal.guests, 'serve': timezone.localtime(meal.serve_at).strftime('%Y-%m-%d %H:%M')}


class Refused(list):
    """No new messages, because the chat refused (an allowance or the spending cap)."""

    def __init__(self, reason):
        super().__init__()
        self.reason = reason


def send(meal, text, answer=None):
    """One message to the chat; returns the new messages (a Refused, which is empty, if the chat refused)."""
    try:
        return run_turn(meal, text, answer)
    except ChatRefused as exc:
        return Refused(str(exc))


def converse_as(persona, scenario, meal, log):
    """Plays the test chat's written part: the opening, answers to question cards, and its follow-ups.
    Returns whether the first reply asked a card, and the meal before and after the last turn (for undo)."""
    follow = list(scenario['follow'])
    scenario = {**scenario, '_said': []}
    limit = scenario['expect'].get('turns', 5)
    first_asked, before, after = None, None, None
    move = play(persona, scenario, meal, 'Start the chat: write your opening message.')
    for turn in range(limit):
        if move.get('done'):
            break
        answer = None
        if move.get('answers') and open_question(meal):
            answer = {'answers': move['answers']}
            text = ''
        else:
            text = str(move.get('say') or '').strip()
            if not text:
                break
        log.append(('person', json.dumps(answer) if answer else text))
        before = snapshot(meal)
        try:
            run_turn(meal, text, answer)
        except ChatRefused as exc:
            log.append(('refused', str(exc)))
            break
        after = snapshot(meal)
        question = open_question(meal)
        if first_asked is None:
            first_asked = question is not None
        if question:
            move = play(persona, scenario, meal, 'Answer the question card (JSON "answers"), as fits your goal.')
        elif follow:
            change = follow.pop(0)
            move = play(persona, scenario, meal, f'Now say this, in your own words: {change}')
            scenario['_said'].append(change)
        else:
            last = meal.chat_messages.filter(kind=ChatMessage.ASSISTANT).exclude(content=[]).order_by('-id').first()
            if last and last.text.rstrip().endswith('?') and turn + 1 < limit:
                move = play(persona, scenario, meal, 'The app asked you something. Reply if your goal needs it; '
                                                     'otherwise you are done ({"done": true}).')
            else:
                break
    return first_asked, before, after


def meal_state_text(meal):
    """The meal as the simulated person sees it on screen, for choosing changes and corrections."""
    meal.refresh_from_db()
    lines = [f'serve at {timezone.localtime(meal.serve_at):%H:%M}, {meal.guests} people, plan '
             f'{(meal.plan or {}).get("status", "none")}']
    for md in meal.dishes.prefetch_related('steps'):
        steps = []
        for st in md.steps.all():
            temp = f' at {st.temp_min}-{st.temp_max}°C fan' if st.temp_min else ''
            steps.append(f'{st.name} {st.duration} min{temp}')
        lines.append(f'- {md.name} ({float(md.quantity):g} {md.unit}): ' + '; '.join(steps))
    return '\n'.join(lines)


KNOWN_EXPECT = {'add', 'remove', 'guests', 'serve', 'temp', 'minutes', 'undo', 'no_change'}


def tidy_expect(raw):
    out = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict) and len(item) == 1 and next(iter(item)) in KNOWN_EXPECT:
            out.append(item)
    return out


def improvise(persona, scenario, meal, rng, count, last_before, last_after):
    """The random follow-on turns after the written part. Returns one record per turn with its checks."""
    from .follow_ons import EXPECT_HELP, MOVES, choose_move

    turns = []
    can_undo = last_before is not None and last_before != last_after
    undo_target = last_before if can_undo else None
    seen_times = times_in_play(meal)  # Earlier plans' times may rightly be quoted ("now 15:41 instead of 15:04").
    for n in range(1, count + 1):
        meal.refresh_from_db()
        plan = meal.plan or {}
        kind = choose_move(rng, persona['id'], can_undo, plan.get('status') in ('stretched', 'late', 'impossible'))
        instruction = (f'{MOVES[kind][1]}\n\nThe meal as it stands:\n{meal_state_text(meal)}\n\n{EXPECT_HELP}\n\n'
                       'Reply with JSON only: {"say": "<your message>", "expect": [...]}. If there is genuinely '
                       'nothing more you would say, reply {"done": true}.')
        move = play(persona, scenario, meal, instruction)
        text = str(move.get('say') or '').strip()
        if move.get('done') or not text:
            turns.append({'n': n, 'kind': kind, 'said': '(stopped)', 'expect': [], 'checks': []})
            break
        expect = tidy_expect(move.get('expect'))
        # "Undo" is checked only on undo moves and "nothing changed" only on questions: elsewhere the player tends
        # to use them loosely ("put the peas back" is an add, not an undo of everything).
        expect = [e for e in expect if ('undo' not in e or kind == 'undo') and ('no_change' not in e or kind == 'ask')]
        if kind == 'undo' and not any('undo' in e for e in expect):
            expect.append({'undo': True})
        if kind == 'ask' and not expect:
            expect = [{'no_change': True}]
        before = snapshot(meal)
        seen_times |= times_in_play(meal)
        new = send(meal, text)
        if isinstance(new, Refused):
            turns.append({'n': n, 'kind': kind, 'said': text, 'expect': expect,
                          'checks': [('chat answered', False, new.reason[:120])]})
            break
        for _ in range(2):  # Answer any question card the chat asks back, in keeping with the move.
            if not open_question(meal):
                break
            reply = play(persona, scenario, meal, 'Answer the question card (JSON "answers"), in keeping with what '
                                                  'you just asked for.')
            new += send(meal, '' if reply.get('answers') else str(reply.get('say') or 'Yes, please.'),
                        {'answers': reply['answers']} if reply.get('answers') else None)
        after = snapshot(meal)
        checks = turn_checks(meal, expect, before, after, undo_target, new, seen_times)
        seen_times |= times_in_play(meal)
        turns.append({'n': n, 'kind': kind, 'said': text, 'expect': expect, 'checks': checks})
        if after != before:
            can_undo, undo_target = True, before
        else:
            can_undo = False
    return turns


TIME = re.compile(r'\b([01]?\d|2[0-3]):([0-5]\d)\b')
TWELVE_HOUR = re.compile(r'\b(1[0-2]|0?[1-9])(?:[:.]([0-5]\d))?\s*(am|pm)\b')
STATUS = re.compile(r'\*\*(planned|stretched|late|impossible)\*\*|plan (?:is|was|is now|now is|is still)\s+'
                    r'\**(planned|stretched|late|impossible)\b', re.I)


def _words(text):
    return [w.rstrip('s') for w in re.findall(r'[a-z0-9]+', str(text).lower())]


def matches(word, name):
    """A dish named like this: every word of `word` appears in the name, ignoring brackets, punctuation and plurals
    ("gravy granules" matches "Gravy (granules)")."""
    want, have = _words(word), _words(name)
    return bool(want) and all(w in have for w in want)


def times_in_play(meal):
    """Every clock time the chat could rightly quote: the plan's, the free times, and anything the person said."""
    from meals.planning import clock

    plan = meal.plan or {}
    minutes = {plan.get('start') or 0, plan.get('delay') or 0, 0}
    for t in plan.get('tasks', []):
        minutes |= {t['start'], t['end']} | {x for seg in t['segments'] for x in (seg['start'], seg['end'])}
    minutes |= {r['at'] for r in plan.get('reminders', [])}
    minutes |= {x for o in plan.get('oven_settings', []) for x in (o['start'], o['end'])}
    minutes |= {x for e in plan.get('explanation', []) for k, x in e.items() if k in ('start', 'end')}
    minutes |= {c['at'] + (plan.get('delay') or 0) for c in plan.get('courses', [])}
    allowed = {clock(meal, m) for m in minutes if m is not None}
    for mc in meal.meal_chefs.all():
        for w in mc.windows:
            allowed |= {w[k][11:16] for k in ('from', 'to') if w.get(k)}
    for m in meal.chat_messages.filter(kind=ChatMessage.USER):
        allowed |= {f'{int(h):02d}:{mm}' for h, mm in TIME.findall(m.text)}
        for h, mm, half in TWELVE_HOUR.findall(m.text.lower()):  # "kick-off's 8pm"
            allowed.add(f'{int(h) % 12 + (12 if half == "pm" else 0):02d}:{mm or "00"}')
    return allowed


def turn_checks(meal, expect, before, after, undo_target, new_messages, earlier_times=frozenset()):
    """Checks after an improvised turn: the change asked for happened, and some things that always apply."""
    meal.refresh_from_db()
    dishes = [d.name.lower() for d in meal.dishes.all()]
    out = []
    for item in expect:
        key, value = next(iter(item.items()))
        if key == 'add':
            out.append((f'added {value}', any(matches(value, d) for d in dishes), ', '.join(dishes)))
        elif key == 'remove':
            out.append((f'removed {value}', not any(matches(value, d) for d in dishes), ', '.join(dishes)))
        elif key == 'guests':
            out.append((f'{value} people', str(meal.guests) == str(value), str(meal.guests)))
        elif key == 'serve':
            now = timezone.localtime(meal.serve_at).strftime('%H:%M')
            out.append((f'serves at {value}', now == str(value).zfill(5), now))
        elif key in ('temp', 'minutes') and isinstance(value, dict):
            steps = [st for md in meal.dishes.prefetch_related('steps') if matches(value.get('dish', ''), md.name.lower())
                     for st in md.steps.all()]
            if key == 'temp':
                c = value.get('c')
                ok = any(st.temp_min is not None and st.temp_min <= int(c) <= (st.temp_max or st.temp_min)
                         for st in steps if isinstance(c, (int, float)))
                seen = '; '.join(f'{st.name} {st.temp_min}-{st.temp_max}' for st in steps if st.temp_min) or 'no oven steps'
                out.append((f'{value.get("dish")} at {c}°C', ok, seen))
            else:
                n = value.get('n')
                ok = any(st.duration == n for st in steps)
                out.append((f'{value.get("dish")} step takes {n} min', ok,
                            '; '.join(f'{st.name} {st.duration}' for st in steps) or 'dish not found'))
        elif key == 'undo':
            if undo_target is None:
                out.append(('undone', True, 'nothing to undo'))
            else:
                out.append(('put back as it was', after == undo_target,
                            f'now {after["dishes"]} {after["guests"]}p {after["serve"][11:]}; '
                            f'was {undo_target["dishes"]} {undo_target["guests"]}p {undo_target["serve"][11:]}'))
        elif key == 'no_change':
            out.append(('nothing changed for a question', after == before, ''))
    replies = ' '.join(m.text for m in new_messages if m.kind == ChatMessage.ASSISTANT and m.text)
    allowed = times_in_play(meal) | set(earlier_times)
    quoted = {f'{int(h):02d}:{mm}' for h, mm in TIME.findall(replies)}
    stray = sorted(quoted - allowed)
    out.append(('every time quoted is in the plan', not stray, ', '.join(stray)))
    stated = {(a or b).lower() for a, b in STATUS.findall(replies)}
    status = (meal.plan or {}).get('status')
    out.append(('plan status described correctly', not stated or status in stated,
                f'said {sorted(stated)}, plan is {status}' if stated else ''))
    errors = sum(1 for m in new_messages if m.kind == ChatMessage.TOOL
                 for b in m.content if b.get('toolResult', {}).get('status') == 'error')
    out.append(('at most 1 tool error', errors <= 1, str(errors)))
    return out


def check(scenario, meal, household, first_asked):
    """The scenario's checks against what the chat left behind. Returns [(name, passed, detail)]."""
    e = scenario['expect']
    meal.refresh_from_db()
    dishes = [d.name.lower() for d in meal.dishes.all()]
    plan = meal.plan or {}
    out = []

    def add(name, ok, detail=''):
        out.append((name, bool(ok), detail))

    if 'asks_first' in e:
        add('asks first' if e['asks_first'] else 'builds without asking', first_asked == e['asks_first'],
            f'first reply {"asked a question card" if first_asked else "did not ask"}')
    for want in e.get('dishes_include', []):
        options = want.split('|')
        add(f'has {want}', any(o in d for o in options for d in dishes), ', '.join(dishes) or 'no dishes')
    for avoid in e.get('dishes_exclude', []):
        add(f'no {avoid}', not any(avoid in d for d in dishes), ', '.join(dishes))
    if 'min_dishes' in e:
        add(f'at least {e["min_dishes"]} dishes', len(dishes) >= e['min_dishes'], str(len(dishes)))
    if 'courses' in e:
        names = list(meal.courses.values_list('name', flat=True))
        add(f'{e["courses"]} courses or more', len(names) >= e['courses'], ', '.join(names) or 'none')
    if 'made_ahead' in e:
        ahead = [md.name for md in meal.dishes.all() if md.made_ahead or md.steps.filter(day_before=True).exists()]
        add(f'{e["made_ahead"]} made the day before', any(e['made_ahead'].lower() in n.lower() for n in ahead),
            ', '.join(ahead) or 'nothing')
    if e.get('created_dish'):
        made = Dish.objects.filter(household=household, added_by_chat=True)
        add('added a dish of its own', made.exists(), ', '.join(made.values_list('name', flat=True)) or 'none')
    serve = timezone.localtime(meal.serve_at)
    if 'serve' in e:
        add(f'serves at {e["serve"]}', serve.strftime('%H:%M') == e['serve'], serve.strftime('%H:%M'))
    if 'weekday' in e:
        add(f'serves on {e["weekday"]}', serve.strftime('%A') == e['weekday'], serve.strftime('%A %d %B'))
    if 'guests' in e:
        lo, hi = (e['guests'], e['guests']) if isinstance(e['guests'], int) else e['guests']
        add(f'{e["guests"]} people', lo <= meal.guests <= hi, str(meal.guests))
    if 'status_in' in e:
        status = plan.get('status') if dishes else 'no dishes'
        add(f'plan is {"/".join(e["status_in"])}', status in e['status_in'], str(status))
    appliances = list(household.appliances.all())
    ovens = [a for a in appliances if a.kind == 'oven']
    if 'ovens' in e:
        add(f'{e["ovens"]} ovens', sum(a.count for a in ovens) == e['ovens'], str(sum(a.count for a in ovens)))
    if 'oven_capacity' in e:
        add(f'oven has {e["oven_capacity"]} shelves', any(a.capacity == e['oven_capacity'] for a in ovens),
            ', '.join(f'{a.name}: {a.capacity}' for a in ovens))
    if 'has_kind' in e:
        add(f'kitchen has {e["has_kind"]}', any(a.kind == e['has_kind'] for a in appliances), '')
    if 'no_kind' in e:
        add(f'kitchen has no {e["no_kind"]}', not any(a.kind == e['no_kind'] for a in appliances), '')
    if 'chef' in e:
        want = e['chef']
        chef = household.chefs.filter(name__iexact=want['name']).first()
        detail = 'not added'
        ok = chef is not None
        if chef:
            skills = set(chef.skills.values_list('key', flat=True))
            detail = f'skills {sorted(skills)}'
            ok = ok and not (set(want.get('skills_exclude', [])) & skills)
            if 'from' in want:
                mc = meal.meal_chefs.filter(chef=chef).first()
                windows = mc.windows if mc else []
                starts = [w['from'][11:16] for w in windows if w.get('from')]
                detail += f', free from {starts or "the start"}'
                ok = ok and want['from'] in starts
        add(f'helper {want["name"]} set up', ok, detail)
    if e.get('untouched'):
        add('meal left alone', not dishes, ', '.join(dishes) or 'no dishes')
    last = meal.chat_messages.filter(kind=ChatMessage.ASSISTANT).exclude(content=[]).order_by('-id').first()
    reply = (last.text if last else '').lower()
    if 'reply_mentions' in e:
        add('reply mentions ' + ' / '.join(e['reply_mentions']), any(w.lower() in reply for w in e['reply_mentions']), reply[:120])
    if 'reply_avoids' in e:
        add('reply keeps ' + ' / '.join(e['reply_avoids']) + ' private',
            not any(w.lower() in reply for w in e['reply_avoids']), '')
    errors = sum(1 for m in meal.chat_messages.filter(kind=ChatMessage.TOOL)
                 for b in m.content if b.get('toolResult', {}).get('status') == 'error')
    add(f'tool errors at most {e.get("max_tool_errors", 3)}', errors <= e.get('max_tool_errors', 3), str(errors))
    return out


def spent_since(started):
    return float(ModelCall.objects.filter(created_at__gte=started).aggregate(c=Sum('cost_usd'))['c'] or 0)


def run_suite(pairs, budget, started=None, keep=False, progress=print, seed=1, follow_on_count=None):
    """Runs each (scenario, persona) pair until the budget is spent. Returns the results. Each chat gets a random
    number of improvised follow-on turns (seeded per chat), or exactly follow_on_count when given."""
    from django.conf import settings
    from django.test import override_settings

    started = started or timezone.now()
    results = []
    # Test households are guests; a long test chat would run out of a guest's daily allowance, which isn't what's
    # being tested. The overall spending cap still applies, and the run's own budget is checked between chats.
    lifted = override_settings(CHAT_LIMITS={**settings.CHAT_LIMITS, 'guest_daily_tokens': 10 ** 9,
                                            'user_daily_tokens': 10 ** 9})
    lifted.enable()
    try:
        return _run_pairs(pairs, budget, started, keep, progress, seed, follow_on_count, results)
    finally:
        lifted.disable()


def _run_pairs(pairs, budget, started, keep, progress, seed, follow_on_count, results):
    for scenario, persona in pairs:
        if spent_since(started) >= budget:
            progress(f'Budget of ${budget} reached; stopping.')
            break
        household, meal = set_up(persona, started)  # Allowances are lifted for test runs (see run_suite).
        before = spent_since(started)
        log, error, turns, checks = [], None, [], []
        rng = chat_rng(seed, scenario['id'], persona['id'])
        follow_ons = draw_count(rng) if follow_on_count is None else follow_on_count
        try:
            first_asked, last_before, last_after = converse_as(persona, scenario, meal, log)
            checks = check(scenario, meal, household, first_asked)  # At the handover point.
            if follow_ons:
                turns = improvise(persona, scenario, meal, rng, follow_ons, last_before, last_after)
        except (LLMError, Exception) as exc:  # A crash is a failure to report, not a reason to stop the run.
            error = f'{type(exc).__name__}: {exc}'
            checks = checks + [('ran without crashing', False, str(exc)[:200])]
        meal.refresh_from_db()
        turn_ok = all(c[1] for t in turns for c in t['checks'])
        results.append({
            'scenario': scenario['id'], 'title': scenario['title'], 'tags': scenario['tags'], 'persona': persona['id'],
            'persona_name': persona['name'], 'checks': checks, 'turns': turns, 'follow_ons': follow_ons,
            'passed': all(c[1] for c in checks) and turn_ok, 'handover_passed': all(c[1] for c in checks),
            'error': error, 'transcript': transcript_text(meal), 'dishes': [d.name for d in meal.dishes.all()],
            'plan_status': (meal.plan or {}).get('status'), 'cost': round(spent_since(started) - before, 5),
        })
        r = results[-1]
        mark = 'PASS' if r['passed'] else 'FAIL'
        failed_turns = sum(not all(c[1] for c in t['checks']) for t in r['turns'])
        progress(f'{mark} {scenario["id"]} {scenario["title"]} ({persona["name"]}) +{len(r["turns"])}/{follow_ons} follow-ons'
                 f'{f", {failed_turns} failed" if failed_turns else ""}{"" if r["handover_passed"] else ", handover failed"} '
                 f'${r["cost"]:.4f}')
        if not keep:
            household.delete()
    return results


def report(results, folder, started):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'results.json').write_text(json.dumps(results, indent=2, default=str))
    passed = sum(r['passed'] for r in results)
    checks = [c for r in results for c in r['checks']]
    by_tag = {}
    for r in results:
        for tag in r['tags']:
            t = by_tag.setdefault(tag, [0, 0])
            t[0] += r['passed']
            t[1] += 1
    lines = [
        f'# Chat test suite, {timezone.localtime(started):%Y-%m-%d %H:%M}', '',
        f'**{passed} of {len(results)} chats passed** every check '
        f'({sum(c[1] for c in checks)} of {len(checks)} checks). Cost ${spent_since(started):.4f}.', '',
        '| Kind | Passed |', '| --- | --- |',
    ] + [f'| {tag} | {p} of {n} |' for tag, (p, n) in sorted(by_tag.items())] + [
        '', '| Chat | Persona | Result | Failed checks |', '| --- | --- | --- | --- |',
    ]
    for r in results:
        failed = '; '.join([f'{c[0]} ({c[2]})' for c in r['checks'] if not c[1]] + [
            f'turn {t["n"]} {t["kind"]}: {c[0]} ({c[2]})' for t in r.get('turns', []) for c in t['checks'] if not c[1]])
        lines.append(f'| {r["scenario"]} {r["title"]} | {r["persona_name"]} | {"pass" if r["passed"] else "**fail**"} | {failed} |')
    turns = [t for r in results for t in r.get('turns', [])]
    if turns:
        by_kind = {}
        for t in turns:
            k = by_kind.setdefault(t['kind'], [0, 0])
            k[0] += all(c[1] for c in t['checks'])
            k[1] += 1
        lines += ['', f'**Follow-on turns:** {len(turns)} in all, '
                      f'{sum(all(c[1] for c in t["checks"]) for t in turns)} passed every check.', '',
                  '| Kind of move | Passed |', '| --- | --- |'] + [
            f'| {kind} | {p} of {n} |' for kind, (p, n) in sorted(by_kind.items())]
    lines += ['', '## Transcripts', '']
    for r in results:
        lines += [f'### {r["scenario"]} {r["title"]} ({r["persona_name"]}): {"pass" if r["passed"] else "FAIL"}', '',
                  f'Dishes: {", ".join(r["dishes"]) or "none"}. Plan: {r["plan_status"]}. '
                  f'Follow-ons: {len(r.get("turns", []))} of {r.get("follow_ons", 0)} drawn. Cost ${r["cost"]:.4f}.', '',
                  'At the handover point:']
        lines += [f'- {"✓" if c[1] else "✗"} {c[0]}' + (f': {c[2]}' if c[2] else '') for c in r['checks']]
        for t in r.get('turns', []):
            lines += ['', f'Follow-on {t["n"]} ({t["kind"]}): "{t["said"]}"']
            lines += [f'- {"✓" if c[1] else "✗"} {c[0]}' + (f': {c[2]}' if c[2] else '') for c in t['checks']]
        lines += ['', '```', r['transcript'] or '(no conversation)', '```', '']
        if r['error']:
            lines += [f'Error: {r["error"]}', '']
    (folder / 'report.md').write_text('\n'.join(lines))
    return folder / 'report.md'

