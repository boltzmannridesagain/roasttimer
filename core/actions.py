"""Edits to a household's kitchen and chefs. The screens' API and the chat's tools both use these."""
from django.db import transaction
from django.db.models import Max

from .api import ActionError, NotFound, as_int, as_text
from .models import Appliance

DEFAULT_CAPACITY = {Appliance.OVEN: 3, Appliance.HOB: 1, Appliance.MICROWAVE: 1, Appliance.OTHER: 1}


def get_appliance(household, appliance_id):
    appliance = household.appliances.filter(id=appliance_id).first()
    if appliance is None:
        raise NotFound('Appliance')
    return appliance


def _stale_meals(household):
    household.meals.update(plan_stale=True)


@transaction.atomic
def add_appliance(household, data):
    kind = data.get('kind')
    if kind not in dict(Appliance.KINDS):
        raise ActionError('Kind must be oven, hob, microwave or other', 'kind')
    order = (household.appliances.aggregate(m=Max('order'))['m'] or 0) + 1
    appliance = Appliance(household=household, kind=kind, order=order,
                          name=dict(Appliance.KINDS)[kind], capacity=DEFAULT_CAPACITY[kind])
    if kind == Appliance.HOB:
        appliance.count = 4
    _apply(appliance, data)
    appliance.save()
    _stale_meals(household)
    return appliance


@transaction.atomic
def update_appliance(appliance, data):
    if 'kind' in data and data['kind'] != appliance.kind:
        raise ActionError('An appliance can\'t change kind; remove it and add a new one', 'kind')
    _apply(appliance, data)
    appliance.save()
    _stale_meals(appliance.household)
    return appliance


def remove_appliance(appliance):
    household = appliance.household
    appliance.delete()
    _stale_meals(household)


def _apply(appliance, data):
    if 'name' in data:
        appliance.name = as_text(data['name'], 'name', 60)
    if 'count' in data:
        most = 12 if appliance.kind == Appliance.HOB else 6
        label = 'number of rings' if appliance.kind == Appliance.HOB else 'how many'
        appliance.count = as_int(data['count'], 'count', 1, most, label)
    if 'capacity' in data:
        if appliance.kind == Appliance.OVEN:
            appliance.capacity = as_int(data['capacity'], 'capacity', 1, 10, 'number of shelves')
        else:
            appliance.capacity = 1
    if 'is_fan' in data:
        appliance.is_fan = bool(data['is_fan'])
    if 'max_temp' in data:
        appliance.max_temp = as_int(data['max_temp'], 'max_temp', 100, 350, 'maximum temperature')
