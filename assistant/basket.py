"""A last look at a supermarket basket built from a meal's shopping list (by the Sainsbury's extension): for each
item, is what went in a sensible buy for what was wanted? The extension picks by rules (names and pack sizes),
which can't tell that chocolate milk isn't milk; the model can. One call per basket."""
import json
import re

from core.api import ActionError

from .limits import refusal
from .llm import LLMError, converse

MAX_ITEMS = 40
MAX_OPTIONS = 8

INSTRUCTIONS = """You check a supermarket basket that was filled automatically from a shopping list. For each item
you get what was wanted, the product that was added, and other products the search found (numbered).

Say whether the added product is a sensible buy for what was wanted: the same food, in an ordinary form for cooking.
Wrong means a different food or a different kind of product (a flavoured drink when milk was wanted, crisps when a
sauce was wanted, a different vegetable, a ready meal when an ingredient was wanted). Brand, own-brand, organic, size
and pack differences are fine and not wrong.

When it's wrong and one of the options is right, give that option's number in "use". Choose the plainest right one.
Reply with JSON only, no other text:
{"items": [{"n": 1, "ok": true}, {"n": 2, "ok": false, "use": 3, "why": "short reason"}]}"""


class BasketCheckRefused(Exception):
    pass


def _text(value, limit=120):
    return str(value or '').strip()[:limit]


def clean(items):
    if not isinstance(items, list) or not items:
        raise ActionError('Nothing to check', 'items')
    out = []
    for i, item in enumerate(items[:MAX_ITEMS], 1):
        if not isinstance(item, dict):
            continue
        out.append({'n': i, 'wanted': _text(item.get('wanted')), 'amount': _text(item.get('amount'), 30),
                    'added': _text(item.get('added')),
                    'options': [_text(o) for o in (item.get('options') or [])[:MAX_OPTIONS] if _text(o)]})
    return out


def prompt(items):
    lines = []
    for it in items:
        lines.append(f'{it["n"]}. Wanted: {it["wanted"]} ({it["amount"]}). Added: {it["added"]}.')
        for k, option in enumerate(it['options'], 1):
            lines.append(f'   option {k}: {option}')
    return '\n'.join(lines)


def parse(text, items):
    """The model's verdicts, kept to what makes sense: a known item, and a "use" that's one of its options."""
    match = re.search(r'\{.*\}', text or '', re.S)
    if not match:
        raise LLMError('The check gave no answer')
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise LLMError('The check gave an unreadable answer') from exc
    by_n = {it['n']: it for it in items}
    verdicts = []
    for v in data.get('items', []):
        it = by_n.get(v.get('n')) if isinstance(v, dict) else None
        if it is None:
            continue
        ok = bool(v.get('ok', True))
        use = v.get('use')
        option = it['options'][use - 1] if isinstance(use, int) and 1 <= use <= len(it['options']) else None
        verdicts.append({'n': it['n'], 'ok': ok, 'use': option if not ok else None, 'why': _text(v.get('why'), 160)})
    return verdicts


def check_basket(meal, items):
    reason = refusal(meal.household)
    if reason:
        raise BasketCheckRefused(reason)
    items = clean(items)
    response = converse([{'role': 'user', 'content': [{'text': prompt(items)}]}], system=INSTRUCTIONS,
                        household=meal.household, meal=meal, purpose='basket_check', max_tokens=2000)
    text = ''.join(b.get('text', '') for b in response['output']['message'].get('content', []))
    return parse(text, items)
