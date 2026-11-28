"""Meals as plain dicts for the API and the chat."""
from datetime import timedelta

from django.utils import timezone

from .snapshots import undo_dict


def step_dict(s):
    return {
        'id': s.id, 'order': s.order, 'name': s.name, 'instructions': s.instructions,
        'skill': s.skill.key if s.skill else None, 'appliance_kind': s.appliance_kind or None,
        'duration': s.duration, 'hands_on': s.hands_on, 'attend_start': s.attend_start,
        'attend_end': s.attend_end, 'attend_mid': s.attend_mid, 'trays': s.trays,
        'temp_min': s.temp_min, 'temp_max': s.temp_max, 'hold_after': s.hold_after,
        'waits_for_category': s.waits_for_category or None, 'after': s.after,
        'pinned_start': s.pinned_start.isoformat() if s.pinned_start else None,
        'pinned_appliance': s.pinned_appliance_id, 'pinned_chef': s.pinned_chef_id, 'edited': s.edited,
        'started_at': s.started_at.isoformat() if s.started_at else None,
        'done_at': s.done_at.isoformat() if s.done_at else None, 'ticked_by': s.ticked_by_id,
        'day_before': s.day_before, 'for_ahead': s.for_ahead,
    }


def meal_dish_dict(md):
    return {
        'id': md.id, 'dish': md.dish_id, 'name': md.name, 'category': md.category,
        'quantity': float(md.quantity), 'unit': md.unit, 'pieces': md.pieces,
        'course': md.course_id, 'made_ahead': md.made_ahead,
        'extras': [{'id': e.id, 'name': e.name, 'amount': float(e.amount), 'unit': e.unit, 'replaces': e.replaces or None}
                   for e in md.extras.all()],
        # Whether it can be made the day before, and how (from its library dish).
        'make_ahead': ({'note': md.dish.make_ahead.get('note', '')} if md.dish and md.dish.make_ahead else None),
        'steps': [step_dict(s) for s in md.steps.all()],
    }


def meal_summary(meal):
    plan = meal.plan or {}
    start = None
    if plan.get('start') is not None and plan.get('tasks'):
        start = timezone.localtime(meal.serve_at + timedelta(minutes=plan['start'])).isoformat()
    return {
        'id': meal.id, 'name': meal.name, 'serve_at': timezone.localtime(meal.serve_at).isoformat(), 'guests': meal.guests,
        'updated_at': meal.updated_at.isoformat(),
        # For the meal cards on the home page.
        'status': plan.get('status') if plan and not meal.plan_stale else None, 'start_at': start,
        'dish_names': [d.name for d in meal.dishes.all()],
    }


def meal_dict(meal):
    data = meal_summary(meal)
    data.update({
        'notes': meal.notes,
        'dishes': [meal_dish_dict(md) for md in meal.dishes.select_related('dish').prefetch_related('steps__skill')],
        'courses': [{'id': c.id, 'name': c.name, 'serve_at': timezone.localtime(c.serve_at).isoformat()}
                    for c in meal.courses.all()],
        'chefs': [
            {'chef': mc.chef_id, 'name': mc.chef.name, 'windows': mc.windows, 'token': mc.token}
            for mc in meal.meal_chefs.select_related('chef')
        ],
        'plan': meal.plan,
        'plan_stale': meal.plan_stale,
        'plan_built_at': meal.plan_built_at.isoformat() if meal.plan_built_at else None,
        'started_at': meal.started_at.isoformat() if meal.started_at else None,
        'share_token': meal.share_token,
        'cook_events': cook_events(meal),
        'undo': undo_dict(meal),
    })
    return data


def cook_events(meal, limit=8):
    """What the cooks did from their own links while cooking, newest first, for the host's Cook tab."""
    if not meal.started_at:
        return []
    events = meal.cook_events.filter(created_at__gte=meal.started_at).exclude(kind='opened')[:limit]
    return [{'kind': e.kind, 'text': e.text, 'chef': e.chef_id,
             'at': timezone.localtime(e.created_at).strftime('%H:%M')} for e in events]

