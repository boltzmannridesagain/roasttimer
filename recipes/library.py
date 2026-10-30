"""The standard recipe library. `load_library` copies this into the database (safe to run again).

Times are minutes; oven temperatures are fan-oven Celsius ranges. Each step:
  name, skill, appliance (oven/hob/microwave or None), duration, and optionally
  per / scale  - extra minutes per kg (or per item) of the dish's quantity,
  ends         - (start, end) minutes a chef is needed, for steps that mostly look after themselves,
  mid          - minutes of attention halfway (turning, basting),
  per_tray     - quantity that fits on one oven tray,
  temp         - (min, max) fan oven temperature,
  hold         - how long the result can wait before the next step or serving,
  waits_for    - category of dishes that must be out of the oven first,
  after        - indexes of earlier steps in this dish that must finish first (default: the previous step).
"""

DISHES = [
    dict(key='roast-chicken', name='Roast chicken', category='meat', unit='g', per_person=375, round_to=250,
         max_piece=2500, description='Whole chicken roasted with butter and herbs.',
         steps=[
             dict(name='Prepare the chicken', skill='mix', duration=10, hold=60),
             dict(name='Roast the chicken', skill='oven', appliance='oven', duration=90, ends=(5, 5),
                  per_tray=3000, temp=(170, 190)),
             dict(name='Rest the chicken', skill=None, duration=15, ends=(0, 0), hold=30),
             dict(name='Carve the chicken', skill='carve', duration=10, hold=30, instructions='Cover with foil to keep warm.'),
         ]),
    dict(key='roast-beef', name='Roast beef', category='meat', unit='g', per_person=225, round_to=250,
         max_piece=3000, description='Beef topside or sirloin joint, served medium.',
         steps=[
             dict(name='Season the beef', skill='mix', duration=5, hold=60),
             dict(name='Roast the beef', skill='oven', appliance='oven', duration=75, ends=(5, 5),
                  per_tray=3000, temp=(160, 190)),
             dict(name='Rest the beef', skill=None, duration=20, ends=(0, 0), hold=30),
             dict(name='Carve the beef', skill='carve', duration=10, hold=30, instructions='Cover with foil to keep warm.'),
         ]),
    dict(key='roast-lamb', name='Roast lamb', category='meat', unit='g', per_person=350, round_to=250,
         max_piece=3000, description='Leg of lamb with garlic and rosemary.',
         steps=[
             dict(name='Prepare the lamb', skill='mix', duration=10, hold=60),
             dict(name='Roast the lamb', skill='oven', appliance='oven', duration=90, ends=(5, 5),
                  per_tray=3000, temp=(170, 190)),
             dict(name='Rest the lamb', skill=None, duration=20, ends=(0, 0), hold=30),
             dict(name='Carve the lamb', skill='carve', duration=10, hold=30, instructions='Cover with foil to keep warm.'),
         ]),
    dict(key='roast-pork', name='Roast pork', category='meat', unit='g', per_person=275, round_to=250,
         max_piece=3000, description='Pork loin or shoulder with crackling.',
         steps=[
             dict(name='Score and salt the skin', skill='slice', duration=10, hold=120),
             dict(name='Roast the pork', skill='oven', appliance='oven', duration=120, ends=(5, 5),
                  per_tray=3000, temp=(160, 180)),
             dict(name='Rest the pork', skill=None, duration=20, ends=(0, 0), hold=30),
             dict(name='Carve the pork', skill='carve', duration=10, hold=30, instructions='Cover with foil to keep warm.'),
         ]),
    dict(key='roast-potatoes', name='Roast potatoes', category='potatoes', unit='g', per_person=250, round_to=250,
         description='Crisp roast potatoes, parboiled and roasted in hot fat.',
         steps=[
             dict(name='Peel the potatoes', skill='peel', duration=20, hold=240),
             dict(name='Cut the potatoes', skill='chop', duration=10, hold=240),
             dict(name='Parboil the potatoes', skill='hob', appliance='hob', duration=15, ends=(3, 3), hold=30),
             dict(name='Drain and rough up the potatoes', skill='hob', duration=5, hold=30),
             dict(name='Roast the potatoes', skill='oven', appliance='oven', duration=50, ends=(5, 5), mid=3,
                  per_tray=1500, temp=(180, 220), hold=20,
                  instructions='Keep warm at the bottom of the oven if they are ready early.'),
         ]),
    dict(key='carrots', name='Carrots', category='veg', unit='g', per_person=80, round_to=50,
         description='Boiled carrots with butter.',
         steps=[
             dict(name='Peel the carrots', skill='peel', duration=10, hold=240),
             dict(name='Chop the carrots', skill='chop', duration=5, hold=240),
             dict(name='Boil the carrots', skill='hob', appliance='hob', duration=15, ends=(2, 2), hold=10),
         ]),
    dict(key='broccoli', name='Broccoli', category='veg', unit='g', per_person=80, round_to=50,
         description='Steamed broccoli.',
         steps=[
             dict(name='Cut the broccoli into florets', skill='chop', duration=5, hold=240),
             dict(name='Steam the broccoli', skill='hob', appliance='hob', duration=6, ends=(1, 1), hold=5),
         ]),
    dict(key='sprouts', name='Brussels sprouts', category='veg', unit='g', per_person=80, round_to=50,
         description='Boiled Brussels sprouts.',
         steps=[
             dict(name='Trim the sprouts', skill='chop', duration=15, hold=240),
             dict(name='Boil the sprouts', skill='hob', appliance='hob', duration=8, ends=(1, 1), hold=10),
         ]),
    dict(key='cauliflower-cheese', name='Cauliflower cheese', category='veg', unit='g', per_person=100, round_to=100,
         description='Cauliflower baked in cheese sauce.',
         steps=[
             dict(name='Cut the cauliflower', skill='chop', duration=5, hold=240),
             dict(name='Parboil the cauliflower', skill='hob', appliance='hob', duration=6, ends=(1, 1), hold=30),
             dict(name='Make the cheese sauce', skill='sauce', appliance='hob', duration=15, hold=30, after=[]),
             dict(name='Bake the cauliflower cheese', skill='oven', appliance='oven', duration=25, ends=(3, 3),
                  per_tray=1200, temp=(170, 210), hold=20, after=[1, 2]),
         ]),
    dict(key='yorkshire-puddings', name='Yorkshire puddings', category='yorkshire', unit='each', per_person=2,
         round_to=1, min_quantity=4, description='Yorkshire puddings in a hot muffin tin.',
         steps=[
             dict(name='Make the batter', skill='mix', duration=10, hold=240),
             dict(name='Heat the oil in the tins', skill='oven', appliance='oven', duration=10, ends=(2, 0),
                  per_tray=12, temp=(210, 230), hold=0),
             dict(name='Bake the Yorkshire puddings', skill='oven', appliance='oven', duration=22, ends=(2, 2),
                  per_tray=12, temp=(210, 230), hold=5),
         ]),
    dict(key='gravy', name='Gravy', category='sauce', unit='ml', per_person=100, round_to=50,
         description='Gravy made with the meat juices.',
         steps=[
             dict(name='Make the gravy', skill='sauce', appliance='hob', duration=15, hold=45, waits_for='meat'),
         ]),
    dict(key='stuffing', name='Sage and onion stuffing', category='side', unit='g', per_person=50, round_to=50,
         description='Stuffing balls baked on a tray.',
         steps=[
             dict(name='Mix and shape the stuffing', skill='mix', duration=10, hold=240),
             dict(name='Bake the stuffing', skill='oven', appliance='oven', duration=30, ends=(3, 3),
                  per_tray=1000, temp=(180, 220), hold=30),
         ]),
]

TEMPLATES = []
