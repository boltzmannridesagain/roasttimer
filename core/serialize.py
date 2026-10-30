from django.conf import settings


def skill_dict(s):
    return {'key': s.key, 'name': s.name, 'description': s.description, 'standard': s.household_id is None}


def appliance_dict(a):
    return {
        'id': a.id, 'kind': a.kind, 'name': a.name, 'count': a.count, 'capacity': a.capacity,
        'is_fan': a.is_fan, 'max_temp': a.max_temp, 'order': a.order,
    }


def chef_dict(c):
    return {'id': c.id, 'name': c.name, 'notes': c.notes, 'skills': sorted(s.key for s in c.skills.all())}


def household_dict(h, user=None):
    return {
        'id': h.id, 'name': h.name, 'guest': h.is_guest,
        'user': {'username': user.username, 'name': user.first_name} if user and user.is_authenticated else None,
        'appliances': [appliance_dict(a) for a in h.appliances.all()],
        'chefs': [chef_dict(c) for c in h.chefs.prefetch_related('skills')],
        'bug_reports': settings.BUG_REPORTS,
    }
