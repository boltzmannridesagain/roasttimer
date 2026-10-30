"""The standard recipe library. `load_library` copies this into the database (safe to run again).

Quantities are per person in the dish's unit (grams, millilitres or items) and rounded up. Times are minutes;
oven temperatures are fan-oven Celsius ranges (a conventional oven is shown 20 degrees higher).

Each step:
  name, skill, appliance (oven/hob/microwave or None), duration (minutes before scaling), and optionally
  per / scale  - extra minutes per kg of the whole quantity ('kg', the default), per item ('item'), or per kg
                 of one piece ('piece_kg': joints bigger than max_piece are cooked as several pieces side by side,
                 so a 3 kg order of chicken is two 1.5 kg birds that roast for the time of one 1.5 kg bird),
  ends         - (start, end) minutes a chef is needed, for steps that mostly look after themselves,
  mid          - minutes of attention halfway (turning, basting),
  per_tray     - quantity that fits on one oven tray,
  temp         - (min, max) fan oven temperature,
  hold         - how long the result can wait before the next step or serving,
  waits_for    - category of dishes that must be out of the oven first (gravy needs the meat's juices),
  after        - indexes of earlier steps in this dish that must finish first (default: the previous step).

Ingredients (for the shopping list): (name, amount per unit of the dish's quantity, unit, round up to).

Timings follow standard UK guidance (e.g. chicken 20 minutes per 450 g plus 20 minutes; beef seared then
roasted at 15 minutes per 450 g for medium; joints rested before carving).
"""

CARVE = dict(skill='carve', duration=8, per=4, hold=30, instructions='Cover with foil to keep warm.')

DISHES = [
    # Meat
    dict(key='roast-chicken', name='Roast chicken', category='meat', unit='g', per_person=375, round_to=250,
         min_quantity=1250, max_piece=2500,
         description='Whole chicken roasted with butter, lemon and garlic.',
         tips='About 375 g of whole bird per person. Over 2.5 kg, roast two birds side by side.',
         steps=[
             dict(name='Prepare the chicken', skill='mix', duration=10, hold=60,
                  instructions='Butter the skin, season, and put lemon and garlic inside.'),
             dict(name='Roast the chicken', skill='oven', appliance='oven', duration=20, per=44, scale='piece_kg',
                  ends=(5, 5), mid=3, per_tray=3000, temp=(170, 190),
                  instructions='Juices run clear when done. Baste halfway.'),
             dict(name='Rest the chicken', skill=None, duration=15, ends=(0, 0), hold=30,
                  instructions='Cover loosely with foil.'),
             dict(name='Carve the chicken', **CARVE),
         ],
         ingredients=[('Whole chicken', 1, 'g', 250), ('Butter', 0.02, 'g', 25), ('Lemons', 0.0007, '', 1),
                      ('Garlic bulbs', 0.0005, '', 1)]),
    dict(key='roast-beef', name='Roast beef', category='meat', unit='g', per_person=225, round_to=250,
         min_quantity=1000, max_piece=3000,
         description='Topside or sirloin joint, seared hot then roasted to medium.',
         tips='For rare take 5 minutes per 450 g off the roasting time; for well done add 5.',
         steps=[
             dict(name='Season the beef', skill='mix', duration=5, hold=60,
                  instructions='Rub with oil, salt and pepper. Take it out of the fridge an hour before.'),
             dict(name='Sear the beef', skill='oven', appliance='oven', duration=20, ends=(3, 0),
                  per_tray=3000, temp=(210, 230), hold=0),
             dict(name='Roast the beef', skill='oven', appliance='oven', duration=0, per=33, scale='piece_kg',
                  ends=(1, 5), per_tray=3000, temp=(160, 180), instructions='Turn the oven down; no need to open it.'),
             dict(name='Rest the beef', skill=None, duration=20, ends=(0, 0), hold=30),
             dict(name='Carve the beef', **CARVE),
         ],
         ingredients=[('Beef joint (topside or sirloin)', 1, 'g', 250), ('Olive oil', 0.01, 'ml', 15)]),
    dict(key='roast-lamb', name='Roast lamb', category='meat', unit='g', per_person=350, round_to=250,
         min_quantity=1250, max_piece=3000,
         description='Leg of lamb with garlic and rosemary, roasted to medium.',
         steps=[
             dict(name='Prepare the lamb', skill='slice', duration=10, hold=60,
                  instructions='Make small cuts all over and push in garlic slivers and rosemary.'),
             dict(name='Roast the lamb', skill='oven', appliance='oven', duration=20, per=40, scale='piece_kg',
                  ends=(5, 5), mid=3, per_tray=3000, temp=(170, 190)),
             dict(name='Rest the lamb', skill=None, duration=20, ends=(0, 0), hold=30),
             dict(name='Carve the lamb', **CARVE),
         ],
         ingredients=[('Leg of lamb', 1, 'g', 250), ('Garlic cloves', 0.004, '', 1), ('Rosemary sprigs', 0.003, '', 1)]),
    dict(key='roast-pork', name='Roast pork', category='meat', unit='g', per_person=275, round_to=250,
         min_quantity=1000, max_piece=3000,
         description='Pork loin with crackling: a hot blast for the crackling, then roasted slowly.',
         steps=[
             dict(name='Score and salt the skin', skill='slice', duration=10, hold=240,
                  instructions='Pat the skin dry, score it and rub in salt.'),
             dict(name='Crisp the crackling', skill='oven', appliance='oven', duration=25, ends=(3, 0),
                  per_tray=3000, temp=(210, 230), hold=0),
             dict(name='Roast the pork', skill='oven', appliance='oven', duration=0, per=50, scale='piece_kg',
                  ends=(1, 5), per_tray=3000, temp=(160, 180)),
             dict(name='Rest the pork', skill=None, duration=20, ends=(0, 0), hold=30),
             dict(name='Carve the pork', **CARVE),
         ],
         ingredients=[('Pork loin joint, skin on', 1, 'g', 250), ('Sea salt', 0.01, 'g', 5)]),

    # Potatoes
    dict(key='roast-potatoes', name='Roast potatoes', category='potatoes', unit='g', per_person=250, round_to=250,
         description='Crisp roast potatoes, parboiled and roasted in hot fat.',
         steps=[
             dict(name='Peel the potatoes', skill='peel', duration=5, per=12, hold=240,
                  instructions='Keep them in cold water once peeled.'),
             dict(name='Cut the potatoes', skill='chop', duration=2, per=5, hold=240),
             dict(name='Parboil the potatoes', skill='hob', appliance='hob', duration=15, per=2, ends=(3, 3), hold=30,
                  instructions='Into cold salted water, bring to the boil, then simmer 8 minutes.'),
             dict(name='Drain and rough up the potatoes', skill='hob', duration=5, hold=30,
                  instructions='Shake in the pan to fluff the edges.'),
             dict(name='Roast the potatoes', skill='oven', appliance='oven', duration=50, ends=(5, 5), mid=3,
                  per_tray=1500, temp=(180, 220), hold=20,
                  instructions='Into hot fat. Turn halfway. Keep warm at the bottom of the oven if ready early.'),
         ],
         ingredients=[('Floury potatoes (e.g. Maris Piper)', 1, 'g', 250), ('Goose fat or oil', 0.06, 'g', 25)]),
    dict(key='mash', name='Mashed potatoes', category='potatoes', unit='g', per_person=200, round_to=250,
         description='Smooth buttery mash.',
         steps=[
             dict(name='Peel the potatoes for mash', skill='peel', duration=5, per=12, hold=240),
             dict(name='Cut the potatoes for mash', skill='chop', duration=2, per=5, hold=240),
             dict(name='Boil the potatoes for mash', skill='hob', appliance='hob', duration=20, per=2, ends=(3, 3), hold=10),
             dict(name='Mash the potatoes', skill='mix', duration=5, per=3, hold=25,
                  instructions='Mash with butter and warm milk. Keep warm with the lid on.'),
         ],
         ingredients=[('Floury potatoes (e.g. Maris Piper)', 1, 'g', 250), ('Butter', 0.06, 'g', 25),
                      ('Milk', 0.1, 'ml', 50)]),

    # Vegetables
    dict(key='carrots', name='Carrots', category='veg', unit='g', per_person=80, round_to=50,
         description='Boiled carrots with butter.',
         steps=[
             dict(name='Peel the carrots', skill='peel', duration=3, per=10, hold=240),
             dict(name='Chop the carrots', skill='chop', duration=2, per=6, hold=240),
             dict(name='Boil the carrots', skill='hob', appliance='hob', duration=15, ends=(2, 2), hold=10),
         ],
         ingredients=[('Carrots', 1, 'g', 50), ('Butter', 0.02, 'g', 25)]),
    dict(key='roast-parsnips', name='Roast parsnips', category='veg', unit='g', per_person=80, round_to=50,
         description='Parsnips roasted with a little honey.',
         steps=[
             dict(name='Peel the parsnips', skill='peel', duration=3, per=12, hold=240),
             dict(name='Cut the parsnips', skill='chop', duration=2, per=6, hold=240),
             dict(name='Roast the parsnips', skill='oven', appliance='oven', duration=35, ends=(3, 3), mid=2,
                  per_tray=1200, temp=(180, 220), hold=15, instructions='Drizzle with honey for the last 10 minutes.'),
         ],
         ingredients=[('Parsnips', 1, 'g', 50), ('Olive oil', 0.04, 'ml', 15), ('Honey', 0.02, 'g', 15)]),
    dict(key='broccoli', name='Broccoli', category='veg', unit='g', per_person=80, round_to=50,
         description='Steamed broccoli.',
         steps=[
             dict(name='Cut the broccoli into florets', skill='chop', duration=3, per=6, hold=240),
             dict(name='Steam the broccoli', skill='hob', appliance='hob', duration=6, ends=(1, 1), hold=5),
         ],
         ingredients=[('Broccoli', 1, 'g', 50)]),
    dict(key='sprouts', name='Brussels sprouts', category='veg', unit='g', per_person=80, round_to=50,
         description='Boiled Brussels sprouts.',
         steps=[
             dict(name='Trim the sprouts', skill='chop', duration=5, per=20, hold=240),
             dict(name='Boil the sprouts', skill='hob', appliance='hob', duration=8, ends=(1, 1), hold=10),
         ],
         ingredients=[('Brussels sprouts', 1, 'g', 50)]),
    dict(key='peas', name='Peas', category='veg', unit='g', per_person=80, round_to=50,
         description='Frozen garden peas.',
         steps=[
             dict(name='Boil the peas', skill='hob', appliance='hob', duration=5, ends=(1, 1), hold=5),
         ],
         ingredients=[('Frozen peas', 1, 'g', 50)]),
    dict(key='green-beans', name='Green beans', category='veg', unit='g', per_person=80, round_to=50,
         description='Boiled green beans.',
         steps=[
             dict(name='Trim the green beans', skill='chop', duration=3, per=10, hold=240),
             dict(name='Boil the green beans', skill='hob', appliance='hob', duration=6, ends=(1, 1), hold=5),
         ],
         ingredients=[('Green beans', 1, 'g', 50)]),
    dict(key='cauliflower-cheese', name='Cauliflower cheese', category='veg', unit='g', per_person=100, round_to=100,
         description='Cauliflower baked in cheese sauce.',
         steps=[
             dict(name='Cut the cauliflower', skill='chop', duration=3, per=5, hold=240),
             dict(name='Parboil the cauliflower', skill='hob', appliance='hob', duration=6, ends=(1, 1), hold=30),
             dict(name='Make the cheese sauce', skill='sauce', appliance='hob', duration=12, per=4, hold=30, after=[]),
             dict(name='Bake the cauliflower cheese', skill='oven', appliance='oven', duration=25, ends=(3, 3),
                  per_tray=1200, temp=(170, 210), hold=20, after=[1, 2]),
         ],
         ingredients=[('Cauliflower', 1, 'g', 100), ('Mature cheddar', 0.25, 'g', 25), ('Milk', 0.6, 'ml', 50),
                      ('Butter', 0.06, 'g', 25), ('Plain flour', 0.06, 'g', 25)]),

    # Yorkshire puddings
    dict(key='yorkshire-puddings', name='Yorkshire puddings', category='yorkshire', unit='each', per_person=2,
         round_to=1, min_quantity=4, description='Yorkshire puddings in a hot muffin tin.',
         tips='Keep the oven door shut while they bake.',
         steps=[
             dict(name='Make the batter', skill='mix', duration=10, hold=240,
                  instructions='Whisk flour, eggs and milk; rest it in the fridge.'),
             dict(name='Heat the oil in the tins', skill='oven', appliance='oven', duration=10, ends=(2, 0),
                  per_tray=12, temp=(210, 230), hold=10, instructions='The oil should be smoking hot.'),
             dict(name='Bake the Yorkshire puddings', skill='oven', appliance='oven', duration=22, ends=(2, 2),
                  per_tray=12, temp=(210, 230), hold=5),
         ],
         ingredients=[('Plain flour', 12, 'g', 25), ('Eggs', 0.34, '', 1), ('Milk', 17, 'ml', 50),
                      ('Sunflower oil', 3, 'ml', 15)]),

    # Gravy and sauces
    dict(key='gravy', name='Gravy', category='sauce', unit='ml', per_person=100, round_to=50,
         description='Gravy made with the meat juices.',
         steps=[
             dict(name='Make the gravy', skill='sauce', appliance='hob', duration=12, per=5, hold=45, waits_for='meat',
                  instructions='Stir flour into the roasting tin juices, add stock, simmer. Keep warm.'),
         ],
         ingredients=[('Stock', 0.9, 'ml', 50), ('Plain flour', 0.03, 'g', 25)]),
    dict(key='gravy-granules', name='Gravy (granules)', category='sauce', unit='ml', per_person=100, round_to=50,
         description='Quick gravy from granules; no meat juices needed.',
         steps=[
             dict(name='Make the gravy from granules', skill='sauce', appliance='hob', duration=5, hold=30),
         ],
         ingredients=[('Gravy granules', 0.06, 'g', 25)]),

    # Sides
    dict(key='stuffing', name='Sage and onion stuffing', category='side', unit='g', per_person=50, round_to=50,
         description='Stuffing balls baked on a tray.',
         steps=[
             dict(name='Mix and shape the stuffing', skill='mix', duration=10, hold=240),
             dict(name='Bake the stuffing', skill='oven', appliance='oven', duration=30, ends=(3, 3),
                  per_tray=1000, temp=(180, 220), hold=30),
         ],
         ingredients=[('Sage and onion stuffing mix', 0.35, 'g', 25)]),
    dict(key='pigs-in-blankets', name='Pigs in blankets', category='side', unit='each', per_person=3, round_to=1,
         description='Chipolatas wrapped in streaky bacon.',
         steps=[
             dict(name='Wrap the sausages in bacon', skill='mix', duration=3, per=0.5, scale='item', hold=240),
             dict(name='Roast the pigs in blankets', skill='oven', appliance='oven', duration=30, ends=(2, 2), mid=1,
                  per_tray=30, temp=(180, 220), hold=15),
         ],
         ingredients=[('Chipolata sausages', 1, '', 1), ('Streaky bacon rashers', 0.5, '', 1)]),
]

TEMPLATES = [
    dict(key='roast-chicken-dinner', name='Roast chicken dinner',
         description='Roast chicken, roast potatoes, carrots, broccoli, stuffing and gravy.',
         dishes=['roast-chicken', 'roast-potatoes', 'carrots', 'broccoli', 'stuffing', 'gravy']),
    dict(key='roast-beef-dinner', name='Roast beef dinner',
         description='Roast beef, roast potatoes, Yorkshire puddings, carrots, parsnips, broccoli and gravy.',
         dishes=['roast-beef', 'roast-potatoes', 'yorkshire-puddings', 'carrots', 'roast-parsnips', 'broccoli', 'gravy']),
    dict(key='roast-lamb-dinner', name='Roast lamb dinner',
         description='Roast lamb, roast potatoes, carrots, peas, green beans and gravy.',
         dishes=['roast-lamb', 'roast-potatoes', 'carrots', 'peas', 'green-beans', 'gravy']),
    dict(key='roast-pork-dinner', name='Roast pork dinner',
         description='Roast pork with crackling, roast potatoes, carrots, cauliflower cheese, stuffing and gravy.',
         dishes=['roast-pork', 'roast-potatoes', 'carrots', 'cauliflower-cheese', 'stuffing', 'gravy']),
]
