"""The shopping list for a meal: each dish's ingredients at its quantity, added up and rounded up."""
import math
from collections import OrderedDict
from decimal import Decimal


# Things most kitchens already have. They're on the list (ticked off) but left out of a supermarket basket unless
# the shopper ticks them back in.
STAPLES = ['salt', 'black pepper', 'pepper', 'olive oil', 'sunflower oil', 'vegetable oil', 'rapeseed oil', 'oil',
           'dried herbs', 'dried oregano', 'dried basil', 'dried thyme', 'mixed herbs', 'sugar', 'caster sugar',
           'plain flour', 'stock cubes', 'stock cube', 'garlic granules', 'paprika', 'ground cumin', 'chilli powder',
           'curry powder', 'bicarbonate of soda', 'baking powder', 'vinegar', 'water']


def is_staple(name):
    n = name.lower().strip()
    return n in STAPLES or n.endswith(' oil')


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


def singular(word):
    if word.lower().endswith(('ss', 'us', 'is')) or not word.lower().endswith('s'):
        return word
    if word.lower().endswith('oes'):
        return word[:-2]  # potatoes -> potato
    if word.lower().endswith('ies'):
        return word[:-3] + 'y'
    return word[:-1]


def named(name, amount, unit):
    """"1 Garlic bulb", not "1 Garlic bulbs": a single counted thing reads as one. In "Baked beans (415 g tins)"
    it's the tin that's one; in "Chicken thighs (skin on)" it's the thigh."""
    if unit or amount != 1:
        return name
    head, bracket, note = name.partition(' (')
    if bracket:
        words = note.rstrip(')').split(' ')
        if words[-1].lower().endswith('s') and singular(words[-1]) != words[-1]:
            return f"{head} ({' '.join(words[:-1] + [singular(words[-1])])})"
        words = head.split(' ')
        return f"{' '.join(words[:-1] + [singular(words[-1])])} ({note}"
    words = name.split(' ')
    return ' '.join(words[:-1] + [singular(words[-1])])


def shopping_list(meal):
    items = OrderedDict()
    for md in meal.dishes.select_related('dish').prefetch_related('dish__ingredients', 'extras'):
        recipe = {ing.name.lower(): ing for ing in md.dish.ingredients.all()} if md.dish else {}
        replaced = set()
        for extra in md.extras.all():  # On top of the recipe, for this meal: amounts are already for the meal.
            amount, unit, round_to = extra.amount, extra.unit, Decimal(1)
            original = recipe.get(extra.replaces.lower()) if extra.replaces else None
            if original is not None:
                replaced.add(original.name.lower())
                if not amount:  # In place of the recipe's ingredient, at its amount.
                    amount, unit, round_to = original.amount * md.quantity, original.unit, original.round_to
            key = (extra.name.lower(), unit)
            item = items.setdefault(key, {'name': extra.name, 'unit': unit, 'raw': Decimal(0),
                                          'round_to': round_to, 'dishes': [], 'extra': True})
            item['raw'] += amount
            item['round_to'] = max(item['round_to'], round_to)
            if md.name not in item['dishes']:
                item['dishes'].append(md.name)
        if md.dish is None:
            continue
        for ing in md.dish.ingredients.all():
            if ing.name.lower() in replaced:
                continue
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
        out.append({'name': named(item['name'], amount, item['unit']), 'amount': float(amount), 'unit': item['unit'],
                    'shown': shown(amount, item['unit']), 'dishes': item['dishes'], 'extra': item.get('extra', False),
                    'staple': is_staple(item['name'])})
    return sorted(out, key=lambda i: i['name'].lower())
