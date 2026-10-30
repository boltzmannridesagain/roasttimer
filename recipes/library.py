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

# Kinds of dish (key, name), in the order they're listed. Households can add their own.
CATEGORIES = [
    ('meat', 'Meat'), ('main', 'Mains'), ('potatoes', 'Potatoes and chips'), ('veg', 'Vegetables'),
    ('side', 'Sides'), ('sauce', 'Gravy and sauces'), ('starter', 'Starters'), ('party', 'Party food and snacks'),
    ('dessert', 'Desserts and baking'), ('other', 'Other'),
]

# The standard skills (key, name, description). Each step needs one; each chef has some.
SKILLS = [
    ('peel', 'Peeling', 'Peeling potatoes, vegetables and fruit'),
    ('chop', 'Chopping', 'Chopping, trimming and cutting'),
    ('slice', 'Slicing', 'Slicing and fine knife work'),
    ('mix', 'Mixing', 'Batters, doughs, mixing, mashing, wrapping, assembling'),
    ('hob', 'Hob cooking', 'Boiling, steaming, frying and simmering on the hob'),
    ('oven', 'Handling the oven', 'Putting things in and taking them out of a hot oven, turning and basting'),
    ('sauce', 'Sauces', 'Making gravy and sauces'),
    ('carve', 'Carving', 'Carving and portioning meat'),
]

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
    dict(key='yorkshire-puddings', name='Yorkshire puddings', category='side', unit='each', per_person=2,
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


# Oven food from the freezer, and party bits. Times and temperatures are typical packet instructions,
# converted to fan ovens (packets usually say 200-220°C, fan 180-200°C). Party bits are portioned as one of
# several things on the table (2-3 of each per person); oven trays that don't fit are cooked in batches.


def oven_food(key, name, category, unit, per_person, round_to, minutes, temp, per_tray, hold, description,
              turn=True, prep=None, ingredient=None, min_quantity=0, tips=''):
    """A dish that just goes on a tray in the oven (and is maybe turned halfway)."""
    steps = []
    if prep:
        steps.append(dict(name=prep[0], skill='mix', duration=prep[1], hold=240))
    steps.append(dict(name=f'Bake the {name.lower()}', skill='oven', appliance='oven', duration=minutes,
                      ends=(2, 2), mid=1 if turn else 0, per_tray=per_tray, temp=temp, hold=hold,
                      instructions='Turn halfway.' if turn else ''))
    item = ingredient or name
    return dict(key=key, name=name, category=category, unit=unit, per_person=per_person, round_to=round_to,
                min_quantity=min_quantity, description=description, tips=tips or 'Times are typical packet times: check yours.',
                steps=steps, ingredients=[(item, 1, 'g' if unit == 'g' else '', 25 if unit == 'g' else 1)])


DISHES += [
    # Mains
    oven_food('oven-pizza', 'Oven pizza', 'main', 'each', 0.5, 1, 14, (180, 200), 1, 5,
              'A shop-bought pizza (12 inch), from frozen or chilled.', turn=False, ingredient='Pizzas (12 inch)',
              min_quantity=1, tips='One pizza per shelf. Chilled pizzas take a few minutes less.'),
    oven_food('fish-fingers', 'Fish fingers', 'main', 'each', 4, 1, 15, (180, 200), 20, 5,
              'Breaded fish fingers from frozen.'),
    oven_food('chicken-nuggets', 'Chicken nuggets', 'main', 'each', 6, 1, 15, (180, 200), 30, 5,
              'Chicken nuggets from frozen.'),
    oven_food('chicken-goujons', 'Chicken goujons', 'main', 'each', 4, 1, 20, (180, 200), 20, 5,
              'Breaded chicken strips from frozen.'),
    oven_food('chicken-wings', 'Chicken wings', 'party', 'each', 3, 1, 35, (180, 200), 20, 15,
              'Chicken wings (ready-marinated or plain), from the fridge.', tips='Cook until the juices run clear.'),
    # Chips and potatoes
    oven_food('oven-chips', 'Oven chips', 'potatoes', 'g', 150, 100, 22, (180, 210), 1000, 5,
              'Frozen oven chips.', ingredient='Oven chips', tips='Spread them out in one layer for crisp chips.'),
    oven_food('potato-wedges', 'Potato wedges', 'potatoes', 'g', 150, 100, 25, (180, 210), 1000, 10,
              'Frozen seasoned potato wedges.', ingredient='Potato wedges'),
    oven_food('sweet-potato-fries', 'Sweet potato fries', 'potatoes', 'g', 120, 100, 20, (190, 210), 800, 5,
              'Frozen sweet potato fries.', ingredient='Sweet potato fries'),
    oven_food('hash-browns', 'Hash browns', 'potatoes', 'each', 2, 1, 20, (180, 210), 12, 10,
              'Frozen hash browns.'),
    # Party bits
    oven_food('garlic-bread', 'Garlic bread', 'party', 'each', 0.25, 1, 10, (180, 200), 2, 10,
              'A garlic baguette, shop-bought.', turn=False, ingredient='Garlic baguettes', min_quantity=1),
    oven_food('sausage-rolls', 'Sausage rolls', 'party', 'each', 2, 1, 20, (180, 200), 24, 30,
              'Mini sausage rolls from frozen.', turn=False, ingredient='Mini sausage rolls',
              tips='Fine served warm rather than hot.'),
    oven_food('cocktail-sausages', 'Cocktail sausages', 'party', 'each', 3, 1, 25, (170, 200), 50, 30,
              'Cocktail sausages, from the fridge.', tips='Fine served warm, or with a honey and mustard glaze.'),
    oven_food('mozzarella-sticks', 'Mozzarella sticks', 'party', 'each', 2, 1, 10, (190, 210), 20, 5,
              'Breaded mozzarella sticks from frozen.', turn=False,
              tips='Eat them quickly: the cheese sets as they cool.'),
    oven_food('onion-rings', 'Onion rings', 'party', 'each', 3, 1, 15, (190, 210), 30, 5,
              'Battered onion rings from frozen.'),
    oven_food('veg-samosas', 'Vegetable samosas', 'party', 'each', 2, 1, 20, (180, 200), 24, 20,
              'Mini vegetable samosas from frozen.'),
    oven_food('spring-rolls', 'Spring rolls', 'party', 'each', 2, 1, 20, (180, 200), 24, 15,
              'Mini vegetable spring rolls from frozen.'),
    oven_food('mini-quiches', 'Mini quiches', 'party', 'each', 2, 1, 15, (170, 190), 24, 30,
              'Mini quiches, chilled or frozen.', turn=False, tips='Nice warm or at room temperature.'),
    oven_food('jalapeno-poppers', 'Jalapeño poppers', 'party', 'each', 2, 1, 15, (180, 200), 20, 5,
              'Cream cheese jalapeño poppers from frozen.'),
    oven_food('halloumi-fries', 'Halloumi fries', 'party', 'g', 50, 50, 15, (190, 210), 500, 5,
              'Halloumi cut into fingers, oiled and baked.', prep=('Cut and oil the halloumi', 5),
              ingredient='Halloumi', tips='Drizzle with honey and pomegranate to serve.'),
    oven_food('pizza-bites', 'Mini pizza bites', 'party', 'each', 2, 1, 12, (180, 200), 30, 10,
              'Mini pizza bites from frozen.', turn=False),
    dict(key='nachos', name='Loaded nachos', category='party', unit='g', per_person=40, round_to=50,
         description='Tortilla chips with cheese, salsa and jalapeños, baked until melted.',
         steps=[
             dict(name='Layer the nachos', skill='mix', duration=5, hold=20,
                  instructions='Tortilla chips, salsa, grated cheese, jalapeños.'),
             dict(name='Bake the nachos', skill='oven', appliance='oven', duration=8, ends=(1, 2),
                  per_tray=400, temp=(170, 200), hold=5),
         ],
         ingredients=[('Tortilla chips', 1, 'g', 50), ('Grated cheddar', 0.6, 'g', 50), ('Salsa', 0.5, 'g', 50)]),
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
    dict(key='pizza-night', name='Pizza and chips night',
         description='Oven pizzas, oven chips and garlic bread.',
         dishes=['oven-pizza', 'oven-chips', 'garlic-bread']),
    dict(key='party-food', name='Party food',
         description='Sausage rolls, cocktail sausages, chicken wings, mozzarella sticks, onion rings, samosas and pizza bites.',
         dishes=['sausage-rolls', 'cocktail-sausages', 'chicken-wings', 'mozzarella-sticks', 'onion-rings',
                 'veg-samosas', 'pizza-bites']),
    dict(key='kids-tea', name="Kids' tea",
         description='Chicken nuggets, oven chips and peas.',
         dishes=['chicken-nuggets', 'oven-chips', 'peas']),
]
