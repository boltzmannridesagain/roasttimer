def dish_step_dict(s):
    return {
        'id': s.id, 'order': s.order, 'name': s.name, 'instructions': s.instructions,
        'skill': s.skill.key if s.skill else None, 'appliance_kind': s.appliance_kind or None,
        'duration': s.duration, 'duration_per': float(s.duration_per), 'duration_scale': s.duration_scale,
        'hands_on': s.hands_on, 'attend_start': s.attend_start, 'attend_end': s.attend_end,
        'attend_mid': s.attend_mid, 'per_tray': float(s.per_tray) if s.per_tray else None,
        'temp_min': s.temp_min, 'temp_max': s.temp_max, 'hold_after': s.hold_after,
        'waits_for_category': s.waits_for_category or None, 'after': s.after,
    }


def dish_dict(d, full=False):
    data = {
        'id': d.id, 'key': d.key or None, 'name': d.name, 'category': d.category, 'description': d.description,
        'unit': d.unit, 'per_person': float(d.per_person), 'round_to': float(d.round_to),
        'min_quantity': float(d.min_quantity), 'max_piece': float(d.max_piece) if d.max_piece else None,
        'standard': d.is_standard, 'based_on': d.based_on_id, 'added_by_chat': d.added_by_chat,
        'safety': d.safety, 'sources': d.sources,
    }
    if full:
        data['tips'] = d.tips
        data['steps'] = [dish_step_dict(s) for s in d.steps.select_related('skill')]
        data['ingredients'] = [
            {'id': i.id, 'name': i.name, 'amount': float(i.amount), 'unit': i.unit, 'round_to': float(i.round_to)}
            for i in d.ingredients.all()
        ]
    return data


def template_dict(t):
    return {
        'id': t.id, 'key': t.key or None, 'name': t.name, 'description': t.description,
        'standard': t.household_id is None, 'dishes': [d.id for d in t.dishes.all()],
    }
