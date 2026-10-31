"""Edits to a household's kitchen and chefs. The screens' API and the chat's tools both use these."""
from django.db import transaction
from django.db.models import Max

from planner.kinds import KINDS

from .api import ActionError, NotFound, as_int, as_text
from .models import Appliance

DEFAULT_CAPACITY = {'oven': 3, 'bbq': 4, 'warmer': 4}  # Everything else holds one thing at a time to start with.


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
        raise ActionError('Kind must be one of: ' + ', '.join(k for k, _ in Appliance.KINDS), 'kind')
    order = (household.appliances.aggregate(m=Max('order'))['m'] or 0) + 1
    appliance = Appliance(household=household, kind=kind, order=order,
                          name=dict(Appliance.KINDS)[kind], capacity=DEFAULT_CAPACITY.get(kind, 1))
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
        holds = KINDS.get(appliance.kind, {}).get('holds')
        if holds:
            appliance.capacity = as_int(data['capacity'], 'capacity', 1, 20, f'number of {holds}')
        else:
            appliance.capacity = 1
    if 'is_fan' in data:
        appliance.is_fan = bool(data['is_fan'])
    if 'max_temp' in data:
        appliance.max_temp = as_int(data['max_temp'], 'max_temp', 100, 350, 'maximum temperature')


def get_chef(household, chef_id):
    chef = household.chefs.filter(id=chef_id).first()
    if chef is None:
        raise NotFound('Chef')
    return chef


def _skills(household, keys):
    from django.db.models import Q

    from .models import Skill

    if keys is None:
        return list(Skill.objects.filter(Q(household=None) | Q(household=household)))
    if not isinstance(keys, (list, tuple)):
        raise ActionError('Skills must be a list', 'skills')
    found = {s.key: s for s in Skill.objects.filter(Q(household=None) | Q(household=household), key__in=keys)}
    missing = [k for k in keys if k not in found]
    if missing:
        raise ActionError(f'There is no skill called "{missing[0]}"', 'skills')
    return list(found.values())


@transaction.atomic
def add_chef(household, data):
    """A new chef. Without a list of skills they can do everything."""
    from .models import Chef

    order = (household.chefs.aggregate(m=Max('order'))['m'] or 0) + 1
    chef = Chef.objects.create(household=household, name=as_text(data.get('name'), 'name', 60), order=order,
                               notes=as_text(data.get('notes'), 'notes', 200, required=False))
    chef.skills.set(_skills(household, data.get('skills')))
    _stale_meals(household)
    return chef


@transaction.atomic
def update_chef(chef, data):
    if 'name' in data:
        chef.name = as_text(data['name'], 'name', 60)
    if 'notes' in data:
        chef.notes = as_text(data['notes'], 'notes', 200, required=False)
    chef.save()
    if 'skills' in data:
        chef.skills.set(_skills(chef.household, data['skills']))
    _stale_meals(chef.household)
    return chef


def remove_chef(chef):
    household = chef.household
    chef.delete()
    _stale_meals(household)
