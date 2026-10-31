"""Kinds of appliance, and what the scheduler and the screens need to know about each.

holds  - what one unit holds several of at once (oven shelves, air fryer baskets), or None for one thing at a time.
         Steps say how many of these they need (their "trays"); bigger orders are cooked in batches.
temps  - one temperature for everything inside at once (ovens, air fryers): dishes that need different
         temperatures can't share it, and the plan says when to turn it on, change it and turn it off.
count  - what identical units are called when there are several (hob rings).
"""

KINDS = {
    'oven': dict(name='Oven', a='an oven', where='in the oven', holds='shelves', temps=True),
    'hob': dict(name='Hob', a='a hob', where='on the hob', count='rings'),
    'grill': dict(name='Grill', a='a grill', where='under the grill', holds='grill pans'),
    'microwave': dict(name='Microwave', a='a microwave', where='in the microwave'),
    'air_fryer': dict(name='Air fryer', a='an air fryer', where='in the air fryer', holds='baskets', temps=True),
    'slow_cooker': dict(name='Slow cooker', a='a slow cooker', where='in the slow cooker'),
    'pressure_cooker': dict(name='Pressure cooker', a='a pressure cooker', where='in the pressure cooker'),
    'rice_cooker': dict(name='Rice cooker', a='a rice cooker', where='in the rice cooker'),
    'deep_fryer': dict(name='Deep fat fryer', a='a deep fat fryer', where='in the fryer', holds='baskets'),
    'bbq': dict(name='Barbecue', a='a barbecue', where='on the barbecue', holds='grill spaces'),
    'warmer': dict(name='Warming drawer or hot cupboard', a='somewhere to keep food hot', where='kept hot',
                   holds='dishes'),
    'other': dict(name='Other', a='that appliance', where='on other kit'),
}
KIND_KEYS = list(KINDS)
HOLDS = {k for k, v in KINDS.items() if v.get('holds')}
TEMPS = {k for k, v in KINDS.items() if v.get('temps')}
# Steps cook on these; a warmer only keeps finished food hot (see the scheduler's keeping-warm rule).
COOKING = [k for k in KINDS if k != 'warmer']


def a(kind):
    return KINDS.get(kind, KINDS['other'])['a']


def name(kind):
    return KINDS.get(kind, KINDS['other'])['name']
