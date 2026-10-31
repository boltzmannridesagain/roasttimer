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


def converse_as(persona, scenario, meal, log):
    """Plays the whole chat. Returns the number of the person's turns and whether the first reply asked a card."""
    follow = list(scenario['follow'])
    scenario = {**scenario, '_said': []}
    limit = scenario['expect'].get('turns', 5)
    first_asked = None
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
        try:
            run_turn(meal, text, answer)
        except ChatRefused as exc:
            log.append(('refused', str(exc)))
            break
        meal.refresh_from_db()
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
    return first_asked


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


def run_suite(pairs, budget, started=None, keep=False, progress=print):
    """Runs each (scenario, persona) pair until the budget is spent. Returns the results."""
    started = started or timezone.now()
    results = []
    for scenario, persona in pairs:
        if spent_since(started) >= budget:
            progress(f'Budget of ${budget} reached; stopping.')
            break
        household, meal = set_up(persona, started)
        before = spent_since(started)
        log, error = [], None
        try:
            first_asked = converse_as(persona, scenario, meal, log)
            checks = check(scenario, meal, household, first_asked)
        except (LLMError, Exception) as exc:  # A crash is a failure to report, not a reason to stop the run.
            error, checks = f'{type(exc).__name__}: {exc}', [('ran without crashing', False, str(exc)[:200])]
        meal.refresh_from_db()
        results.append({
            'scenario': scenario['id'], 'title': scenario['title'], 'tags': scenario['tags'], 'persona': persona['id'],
            'persona_name': persona['name'], 'checks': checks, 'passed': all(c[1] for c in checks), 'error': error,
            'transcript': transcript_text(meal), 'dishes': [d.name for d in meal.dishes.all()],
            'plan_status': (meal.plan or {}).get('status'), 'cost': round(spent_since(started) - before, 5),
        })
        mark = 'PASS' if results[-1]['passed'] else 'FAIL'
        progress(f'{mark} {scenario["id"]} {scenario["title"]} ({persona["name"]}) ${results[-1]["cost"]:.4f}')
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
        failed = '; '.join(f'{c[0]} ({c[2]})' for c in r['checks'] if not c[1]) or ''
        lines.append(f'| {r["scenario"]} {r["title"]} | {r["persona_name"]} | {"pass" if r["passed"] else "**fail**"} | {failed} |')
    lines += ['', '## Transcripts', '']
    for r in results:
        lines += [f'### {r["scenario"]} {r["title"]} ({r["persona_name"]}): {"pass" if r["passed"] else "FAIL"}', '',
                  f'Dishes: {", ".join(r["dishes"]) or "none"}. Plan: {r["plan_status"]}. Cost ${r["cost"]:.4f}.', '']
        lines += [f'- {"✓" if c[1] else "✗"} {c[0]}' + (f': {c[2]}' if c[2] else '') for c in r['checks']]
        lines += ['', '```', r['transcript'] or '(no conversation)', '```', '']
        if r['error']:
            lines += [f'Error: {r["error"]}', '']
    (folder / 'report.md').write_text('\n'.join(lines))
    return folder / 'report.md'

