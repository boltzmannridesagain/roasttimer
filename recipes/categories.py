"""Finding categories: the standard ones plus a household's own."""
from django.db.models import Q
from django.utils.text import slugify

from core.api import ActionError

from .models import Category


def categories_for(household):
    return list(Category.objects.filter(Q(household=None) | Q(household=household)).order_by('household', 'order', 'name'))


def resolve_category(household, value, create=False):
    """A category key from a key or a name ("Desserts and baking" or "dessert"). With create, an unknown name
    becomes one of the household's own categories."""
    text = str(value or '').strip()
    if not text:
        raise ActionError('Choose a category', 'category')
    for c in categories_for(household):
        if text.lower() in (c.key.lower(), c.name.lower()):
            return c.key
    if not create:
        names = ', '.join(c.key for c in categories_for(household))
        raise ActionError(f'There is no category "{text}". Choose one of: {names}', 'category')
    key = slugify(text)[:40] or 'other'
    order = Category.objects.filter(household=household).count() + 100
    Category.objects.get_or_create(household=household, key=key, defaults={'name': text[:60], 'order': order})
    return key


def category_dict(c):
    return {'key': c.key, 'name': c.name, 'standard': c.household_id is None}
