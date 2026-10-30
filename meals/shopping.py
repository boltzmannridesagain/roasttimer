"""The shopping list for a meal: each dish's ingredients at its quantity, added up and rounded up."""
import math
from collections import OrderedDict
from decimal import Decimal


def round_up(amount, step):
    step = step or Decimal(1)
    return Decimal(math.ceil(amount / step)) * step


def shown(amount, unit):
    if unit == 'g' and amount >= 1000:
        return f'{float(amount / 1000):g} kg'
    if unit == 'ml' and amount >= 1000:
        return f'{float(amount / 1000):g} litres'
    number = f'{float(amount):g}'
    return f'{number} {unit}'.strip()


def shopping_list(meal):
    items = OrderedDict()
    for md in meal.dishes.select_related('dish').prefetch_related('dish__ingredients'):
        if md.dish is None:
            continue
        for ing in md.dish.ingredients.all():
            key = (ing.name.lower(), ing.unit)
            item = items.setdefault(key, {'name': ing.name, 'unit': ing.unit, 'raw': Decimal(0),
                                          'round_to': ing.round_to, 'dishes': []})
            item['raw'] += ing.amount * md.quantity
            item['round_to'] = max(item['round_to'], ing.round_to)
            if md.name not in item['dishes']:
                item['dishes'].append(md.name)
    out = []
    for item in items.values():
        amount = round_up(item['raw'], item['round_to'])
        if amount <= 0:
            continue
        out.append({'name': item['name'], 'amount': float(amount), 'unit': item['unit'],
                    'shown': shown(amount, item['unit']), 'dishes': item['dishes']})
    return sorted(out, key=lambda i: i['name'].lower())
