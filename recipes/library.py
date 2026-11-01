"""The standard recipe library. `load_library` copies this into the database (safe to run again).

Quantities are per person in the dish's unit (grams, millilitres or items) and rounded up. Times are minutes;
oven temperatures are fan-oven Celsius ranges (a conventional oven is shown 20 degrees higher).

Each step:
  name, skill, appliance, duration (minutes before scaling), and optionally
  per / scale  - extra minutes per kg of the whole quantity ('kg', the default), per item ('item'), or per kg
                 of one piece ('piece_kg': joints bigger than max_piece are cooked as several pieces side by side,
                 so a 3 kg order of chicken is two 1.5 kg birds that roast for the time of one 1.5 kg bird),
  ends         - (start, end) minutes a chef is needed, for steps that mostly look after themselves,
  mid          - minutes of attention halfway (turning, basting),
  per_tray     - quantity that fits on one oven shelf, air fryer basket or barbecue grill space,
  temp         - (min, max) fan oven temperature,
  hold         - how long the result can wait before the next step or serving,
  waits_for    - category of dishes that must have finished cooking first (gravy needs the main's juices),
  appliance    - any kind in planner/kinds.py (oven, hob, grill, air_fryer, slow_cooker, bbq, ...) or None,
  after        - indexes of earlier steps in this dish that must finish first (default: the previous step).

A dish can say it can be made ahead:
  ahead=dict(steps=N, reheat=step or None, extra=minutes, note=text): its first N steps can be done the day before;
  on the day, `reheat` is added as a final step (curries, soups), or the first step left gets `extra` minutes
  (a lasagne baked from the fridge).

Ingredients (for the shopping list): (name, amount per unit of the dish's quantity, unit, round up to).

Timings follow standard UK guidance (e.g. chicken 20 minutes per 450 g plus 20 minutes; beef seared then
roasted at 15 minutes per 450 g for medium; joints rested before carving).
"""

# Kinds of dish (key, name), in the order they're listed. Households can add their own.
CATEGORIES = [
    ('main', 'Mains'), ('side', 'Potatoes, rice, pasta and bread'), ('veg', 'Vegetables and salads'),
    ('sauce', 'Sauces and gravies'), ('starter', 'Starters, nibbles and finger food'), ('breakfast', 'Breakfast and brunch'),
    ('dessert', 'Desserts'), ('baking', 'Baking'), ('other', 'Other'),
]

# The standard skills (key, name, description). Each step needs one; each chef has some.
SKILLS = [
    ('peel', 'Peeling', 'Peeling potatoes, vegetables and fruit'),
    ('chop', 'Chopping', 'Chopping, trimming and cutting'),
    ('slice', 'Slicing', 'Slicing and fine knife work'),
    ('mix', 'Mixing and assembling', 'Batters, doughs, mixing, mashing, wrapping, layering and assembling'),
    ('hob', 'Hob cooking', 'Boiling, steaming, frying, stir-frying and simmering on the hob'),
    ('oven', 'Handling the oven', 'Putting things in and taking them out of a hot oven or air fryer, turning and basting'),
    ('grill', 'Grilling and barbecuing', 'Cooking under the grill or on a barbecue, and deep frying'),
    ('sauce', 'Sauces', 'Gravy, white and cheese sauces, custard'),
    ('bake', 'Baking', 'Cakes, bread, pastry and puddings'),
    ('carve', 'Carving and portioning', 'Carving meat, cutting pies and cakes into portions'),
]

CARVE = dict(skill='carve', duration=8, per=4, hold=30, instructions='Cover with foil to keep warm.')

# Where cooking times and safety checks come from. Meat and poultry times follow these published UK guides; the
# safety checks follow the Food Standards Agency. Dishes without sources use typical home-cooking or packet times.
FSA = dict(name='Food Standards Agency: Cooking your food', url='https://www.gov.uk/government/publications/cooking-your-food/cooking-your-food',
           note='Poultry, pork, burgers, sausages, kebabs, rolled joints and anything minced must be cooked through: '
                'steaming hot, no pink meat, juices clear. Whole cuts of beef and lamb can be pink inside once the outside '
                'is browned. The middle should reach 70°C for 2 minutes (or 75°C for 30 seconds). Reheat once only, '
                'until steaming hot.')
FSA_HOT = dict(name='Food hygiene for businesses: cooking and hot holding (GOV.UK)', url='https://www.gov.uk/food-hygiene-businesses/cooking',
               note='Hot food is kept at 63°C or above, or below 63°C for up to 2 hours.')
SBL_BEEF = dict(name='Simply Beef & Lamb (AHDB): How to roast beef', url='https://www.simplybeefandlamb.co.uk/how-to-guides/cooking/beef/roast/',
                note='160–170°C fan. Rare: 20 min per 450 g + 20 (about 60°C inside). Medium: 25 min per 450 g + 25 (70°C). '
                     'Well done: 30 min per 450 g + 30 (80°C). Rest at least 20 minutes.')
SBL_LAMB = dict(name='Simply Beef & Lamb (AHDB): How to roast lamb', url='https://www.simplybeefandlamb.co.uk/how-to-guides/cooking/lamb/roast/',
                note='160–170°C fan. Medium: 25 min per 450 g + 25 (70–75°C inside). Well done: 30 min per 450 g + 30 '
                     '(75–80°C). Rest 15–20 minutes.')
LOVE_PORK = dict(name='Love Pork (AHDB): Perfect pork crackling', url='https://www.lovepork.co.uk/discover-pork/how-to-guides/how-to-guide-perfect-pork-crackling/',
                 note='20 minutes at 210°C fan for the crackling, then 160–170°C fan. Medium: 30 min per 450 g + 30 '
                      '(75–80°C inside). Well done: 35 min per 450 g + 35 (80–85°C). Juices clear; rest 10–15 minutes.')
LOVE_PORK_GAMMON = dict(name='Love Pork (AHDB): How to cook gammon', url='https://www.lovepork.co.uk/discover-pork/how-to-guides/gammon-ham/how-to-cook-gammon/',
                        note='Boil 20 min per 450 g + 20. Roast at 160°C fan 30 min per 450 g + 30. Glaze about 20 minutes before the end.')
BRITISH_TURKEY = dict(name='British Turkey Information Service, as given by Which?', url='https://www.which.co.uk/reviews/food-and-drink/article/complete-christmas-dinner-menu/how-to-cook-a-turkey-crown-aTuzi7S468QX',
                      note='Turkey crown at 180°C fan: 20 min per kg + 70 (under 4 kg) or + 90 (over 4 kg). Rest 15–20 minutes; '
                           'juices clear when the thickest part is pierced.')
TESCO_CHICKEN = dict(name='Tesco whole chicken pack instructions', url='https://www.tesco.com/groceries/en-GB/products/321046461',
                     note='200°C, fan 180°C, gas 6: 40 min per kg + 20. Rest 15–20 minutes. Cooked when the juices run clear '
                          'from the deepest part.')

POULTRY_CHECK = 'Cooked through with no pink meat and clear juices: 70°C for 2 minutes in the thickest part (or 75°C for 30 seconds).'
COOK_THROUGH = 'Cook until steaming hot all the way through, with no pink meat and clear juices (FSA).'
REHEAT = 'Reheat once only, until steaming hot all the way through (FSA).'


DISHES = [
    # Roasts
    dict(key='roast-chicken', name='Roast chicken', category='main', unit='g', per_person=375, round_to=250,
         min_quantity=1250, max_piece=2500,
         description='Whole chicken roasted with butter, lemon and garlic.',
         tips='About 375 g of whole bird per person. Over 2.5 kg, roast two birds side by side.',
         steps=[
             dict(name='Prepare the chicken', skill='mix', duration=10, hold=60,
                  instructions='Butter the skin, season, and put lemon and garlic inside.'),
             dict(name='Roast the chicken', skill='oven', appliance='oven', duration=20, per=40, scale='piece_kg',
                  ends=(5, 5), mid=3, per_tray=3000, temp=(170, 190),
                  instructions='40 min per kg + 20 at 180°C fan. Baste halfway. ' + POULTRY_CHECK),
             dict(name='Rest the chicken', skill=None, duration=15, ends=(0, 0), hold=30,
                  instructions='Cover loosely with foil.'),
             dict(name='Carve the chicken', **CARVE),
         ],
         ingredients=[('Whole chicken', 1, 'g', 250), ('Butter', 0.02, 'g', 25), ('Lemons', 0.0007, '', 1),
                      ('Garlic bulbs', 0.0005, '', 1)],
         safety=POULTRY_CHECK, sources=[TESCO_CHICKEN, FSA]),
    dict(key='roast-beef', name='Roast beef', category='main', unit='g', per_person=225, round_to=250,
         min_quantity=1000, max_piece=3000,
         description='Topside or sirloin joint, roasted to medium.',
         tips='Times are for medium (Simply Beef & Lamb). Rare: 20 min per 450 g + 20; well done: 30 min per 450 g + 30.',
         steps=[
             dict(name='Season the beef', skill='mix', duration=5, hold=60,
                  instructions='Rub with oil, salt and pepper. Take it out of the fridge an hour before.'),
             dict(name='Roast the beef', skill='oven', appliance='oven', duration=25, per=55, scale='piece_kg',
                  ends=(3, 5), per_tray=3000, temp=(160, 170),
                  instructions='25 min per 450 g + 25 at 160–170°C fan for medium (70°C inside).'),
             dict(name='Rest the beef', skill=None, duration=20, ends=(0, 0), hold=30),
             dict(name='Carve the beef', **CARVE),
         ],
         ingredients=[('Beef joint (topside or sirloin)', 1, 'g', 250), ('Olive oil', 0.01, 'ml', 15)],
         safety='A whole joint can be pink inside once the outside is browned. Inside: rare about 60°C, medium 70°C, '
                'well done 80°C.', sources=[SBL_BEEF, FSA]),
    dict(key='roast-lamb', name='Roast lamb', category='main', unit='g', per_person=350, round_to=250,
         min_quantity=1250, max_piece=3000,
         description='Leg of lamb with garlic and rosemary, roasted to medium.',
         steps=[
             dict(name='Prepare the lamb', skill='slice', duration=10, hold=60,
                  instructions='Make small cuts all over and push in garlic slivers and rosemary.'),
             dict(name='Roast the lamb', skill='oven', appliance='oven', duration=25, per=55, scale='piece_kg',
                  ends=(5, 5), mid=3, per_tray=3000, temp=(160, 170),
                  instructions='25 min per 450 g + 25 at 160–170°C fan for medium (70–75°C inside).'),
             dict(name='Rest the lamb', skill=None, duration=15, ends=(0, 0), hold=30),
             dict(name='Carve the lamb', **CARVE),
         ],
         ingredients=[('Leg of lamb', 1, 'g', 250), ('Garlic cloves', 0.004, '', 1), ('Rosemary sprigs', 0.003, '', 1)],
         tips='Times are for medium (Simply Beef & Lamb). Well done: 30 min per 450 g + 30.',
         safety='A whole joint can be pink inside once the outside is browned. Inside: medium 70–75°C, well done 75–80°C.',
         sources=[SBL_LAMB, FSA]),
    dict(key='roast-pork', name='Roast pork', category='main', unit='g', per_person=275, round_to=250,
         min_quantity=1000, max_piece=3000,
         description='Pork loin with crackling: a hot blast for the crackling, then roasted slowly.',
         steps=[
             dict(name='Score and salt the skin', skill='slice', duration=10, hold=240,
                  instructions='Pat the skin dry, score it and rub in salt.'),
             dict(name='Crisp the crackling', skill='oven', appliance='oven', duration=20, ends=(3, 0),
                  per_tray=3000, temp=(200, 210), hold=0, instructions='Top shelf, 210°C fan. Don\'t baste.'),
             dict(name='Roast the pork', skill='oven', appliance='oven', duration=30, per=66, scale='piece_kg',
                  ends=(1, 5), per_tray=3000, temp=(160, 170),
                  instructions='30 min per 450 g + 30 at 160–170°C fan for medium (75–80°C inside, juices clear).'),
             dict(name='Rest the pork', skill=None, duration=10, ends=(0, 0), hold=30),
             dict(name='Carve the pork', **CARVE),
         ],
         ingredients=[('Pork loin joint, skin on', 1, 'g', 250), ('Sea salt', 0.01, 'g', 5)],
         safety='Pork must be cooked through: juices clear, no pink, 75–80°C inside for medium.', sources=[LOVE_PORK, FSA]),

    # Potatoes
    dict(key='roast-potatoes', name='Roast potatoes', category='side', unit='g', per_person=250, round_to=250,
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
    dict(key='mash', name='Mashed potatoes', category='side', unit='g', per_person=200, round_to=250,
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
             dict(name='Make the gravy', skill='sauce', appliance='hob', duration=12, per=5, hold=45, waits_for='main',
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


# Oven food from the freezer, and nibbles. Times and temperatures are typical packet instructions,
# converted to fan ovens (packets usually say 200-220°C, fan 180-200°C). Nibbles are portioned as one of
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
    oven_food('chicken-wings', 'Chicken wings', 'starter', 'each', 3, 1, 35, (180, 200), 20, 15,
              'Chicken wings (ready-marinated or plain), from the fridge.', tips='Cook until the juices run clear.'),
    # Chips and potatoes
    oven_food('oven-chips', 'Oven chips', 'side', 'g', 150, 100, 22, (180, 210), 1000, 5,
              'Frozen oven chips.', ingredient='Oven chips', tips='Spread them out in one layer for crisp chips.'),
    oven_food('potato-wedges', 'Potato wedges', 'side', 'g', 150, 100, 25, (180, 210), 1000, 10,
              'Frozen seasoned potato wedges.', ingredient='Potato wedges'),
    oven_food('sweet-potato-fries', 'Sweet potato fries', 'side', 'g', 120, 100, 20, (190, 210), 800, 5,
              'Frozen sweet potato fries.', ingredient='Sweet potato fries'),
    oven_food('hash-browns', 'Hash browns', 'side', 'each', 2, 1, 20, (180, 210), 12, 10,
              'Frozen hash browns.'),
    # Nibbles and finger food
    oven_food('garlic-bread', 'Garlic bread', 'starter', 'each', 0.25, 1, 10, (180, 200), 2, 10,
              'A garlic baguette, shop-bought.', turn=False, ingredient='Garlic baguettes', min_quantity=1),
    oven_food('sausage-rolls', 'Sausage rolls', 'starter', 'each', 2, 1, 20, (180, 200), 24, 30,
              'Mini sausage rolls from frozen.', turn=False, ingredient='Mini sausage rolls',
              tips='Fine served warm rather than hot.'),
    oven_food('cocktail-sausages', 'Cocktail sausages', 'starter', 'each', 3, 1, 25, (170, 200), 50, 30,
              'Cocktail sausages, from the fridge.', tips='Fine served warm, or with a honey and mustard glaze.'),
    oven_food('mozzarella-sticks', 'Mozzarella sticks', 'starter', 'each', 2, 1, 10, (190, 210), 20, 5,
              'Breaded mozzarella sticks from frozen.', turn=False,
              tips='Eat them quickly: the cheese sets as they cool.'),
    oven_food('onion-rings', 'Onion rings', 'starter', 'each', 3, 1, 15, (190, 210), 30, 5,
              'Battered onion rings from frozen.'),
    oven_food('veg-samosas', 'Vegetable samosas', 'starter', 'each', 2, 1, 20, (180, 200), 24, 20,
              'Mini vegetable samosas from frozen.'),
    oven_food('spring-rolls', 'Spring rolls', 'starter', 'each', 2, 1, 20, (180, 200), 24, 15,
              'Mini vegetable spring rolls from frozen.'),
    oven_food('mini-quiches', 'Mini quiches', 'starter', 'each', 2, 1, 15, (170, 190), 24, 30,
              'Mini quiches, chilled or frozen.', turn=False, tips='Nice warm or at room temperature.'),
    oven_food('jalapeno-poppers', 'Jalapeño poppers', 'starter', 'each', 2, 1, 15, (180, 200), 20, 5,
              'Cream cheese jalapeño poppers from frozen.'),
    oven_food('halloumi-fries', 'Halloumi fries', 'starter', 'g', 50, 50, 15, (190, 210), 500, 5,
              'Halloumi cut into fingers, oiled and baked.', prep=('Cut and oil the halloumi', 5),
              ingredient='Halloumi', tips='Drizzle with honey and pomegranate to serve.'),
    oven_food('pizza-bites', 'Mini pizza bites', 'starter', 'each', 2, 1, 12, (180, 200), 30, 10,
              'Mini pizza bites from frozen.', turn=False),
    dict(key='nachos', name='Loaded nachos', category='starter', unit='g', per_person=40, round_to=50,
         description='Tortilla chips with cheese, salsa and jalapeños, baked until melted.',
         steps=[
             dict(name='Layer the nachos', skill='mix', duration=5, hold=20,
                  instructions='Tortilla chips, salsa, grated cheese, jalapeños.'),
             dict(name='Bake the nachos', skill='oven', appliance='oven', duration=8, ends=(1, 2),
                  per_tray=400, temp=(170, 200), hold=5),
         ],
         ingredients=[('Tortilla chips', 1, 'g', 50), ('Grated cheddar', 0.6, 'g', 50), ('Salsa', 0.5, 'g', 50)]),
]


def step(name, minutes, skill=None, on=None, **more):
    """One step, in the same form as the dicts above: step('Simmer the sauce', 40, 'hob', 'hob', ends=(2, 2))."""
    return dict(name=name, duration=minutes, skill=skill, appliance=on, **more)


def dish(key, name, category, unit, per_person, round_to, description, steps, ingredients, **more):
    return dict(key=key, name=name, category=category, unit=unit, per_person=per_person, round_to=round_to,
                description=description, steps=steps, ingredients=ingredients, **more)


def reheat(name, minutes, on='hob', temp=None, hold=15):
    """The step added on the day when a dish was made the day before."""
    extra = dict(temp=temp, per_tray=2000) if on == 'oven' else {}
    return step(name, minutes, 'hob' if on == 'hob' else 'oven', on, ends=(2, 2), mid=2 if minutes >= 10 else 0,
                hold=hold, instructions='Until piping hot all the way through.', **extra)


# Everyday cooking, family favourites, cooking for a crowd, breakfasts, barbecues, desserts and baking. Times are
# typical home-cooking times (packet times for shop-bought food) and scale with the quantity where it matters.
DISHES += [
    # Mains: pasta, curries, stews and bakes
    dish('bolognese', 'Bolognese sauce', 'main', 'g', 220, 250,
         'Beef mince, onion, carrot and celery simmered in tomato.',
         [step('Chop the onion, carrot, celery and garlic', 10, 'chop', per=3, hold=120),
          step('Brown the mince and soften the veg', 15, 'hob', 'hob', per=3, hold=0),
          step('Simmer the sauce', 40, 'hob', 'hob', ends=(2, 2), mid=2, hold=60,
               instructions='Lid on, stir now and then. Add a splash of water if it gets thick.')],
         [('Beef mince', 0.5, 'g', 250), ('Chopped tomatoes', 0.45, 'g', 400), ('Onions', 0.0025, '', 1),
          ('Carrots', 0.15, 'g', 50), ('Celery sticks', 0.0025, '', 1), ('Garlic bulbs', 0.001, '', 1),
          ('Tomato purée', 0.03, 'g', 50), ('Beef stock', 0.15, 'ml', 250), ('Olive oil', 0.015, 'ml', 15)],
         ahead=dict(steps=3, reheat=reheat('Reheat the sauce', 15), note='Tastes even better made the day before.')),
    dish('pasta', 'Pasta', 'side', 'g', 90, 50, 'Dried pasta (spaghetti, penne or similar), boiled.',
         [step('Bring a big pan of water to the boil', 10, None, 'hob', ends=(1, 1), per=2, hold=15),
          step('Cook the pasta', 11, 'hob', 'hob', ends=(2, 3), mid=1, hold=5,
               instructions='Well salted water; check the packet time. Save a mug of the water.')],
         [('Dried pasta', 1, 'g', 500)]),
    dish('lasagne', 'Lasagne', 'main', 'g', 350, 250,
         'Beef ragu and white sauce layered with pasta sheets and baked.',
         [step('Make the meat sauce', 45, 'hob', 'hob', ends=(15, 2), mid=2, hold=60,
               instructions='Chop and soften the veg, brown the mince, then simmer.'),
          step('Make the white sauce', 15, 'sauce', 'hob', hold=60, after=[]),
          step('Layer the lasagne', 15, 'mix', per=2, hold=120, after=[0, 1]),
          step('Bake the lasagne', 40, 'oven', 'oven', ends=(2, 2), per_tray=2500, temp=(170, 190), hold=0),
          step('Rest the lasagne', 10, None, ends=(0, 0), hold=20),
          step('Cut the lasagne', 5, 'carve', hold=10)],
         [('Beef mince', 0.3, 'g', 250), ('Lasagne sheets', 0.08, 'g', 250), ('Milk', 0.3, 'ml', 500),
          ('Chopped tomatoes', 0.3, 'g', 400), ('Grated cheddar', 0.06, 'g', 100)],
         ahead=dict(steps=3, extra=15, note='Assemble it the day before and keep it in the fridge; it bakes a bit longer.')),
    dish('chilli', 'Chilli con carne', 'main', 'g', 300, 250, 'Beef mince with kidney beans, peppers and spices.',
         [step('Chop the onions, peppers and garlic', 10, 'chop', per=2, hold=120),
          step('Brown the mince with the spices', 15, 'hob', 'hob', per=3, hold=0),
          step('Simmer the chilli', 40, 'hob', 'hob', ends=(2, 2), mid=2, hold=60)],
         [('Beef mince', 0.45, 'g', 250), ('Kidney beans (tins)', 0.0025, '', 1), ('Chopped tomatoes', 0.4, 'g', 400),
          ('Peppers', 0.0025, '', 1), ('Onions', 0.0025, '', 1)],
         ahead=dict(steps=3, reheat=reheat('Reheat the chilli', 15))),
    dish('chicken-curry', 'Chicken curry', 'main', 'g', 300, 250,
         'Chicken thighs in a spiced tomato and onion sauce.',
         [step('Chop the chicken, onions, garlic and ginger', 15, 'chop', per=3, hold=120),
          step('Fry the onions and spices', 15, 'hob', 'hob', per=2, hold=0),
          step('Simmer the curry', 30, 'hob', 'hob', ends=(3, 2), mid=2, hold=45,
               instructions='Add the chicken and tomatoes; simmer until the chicken is cooked through.')],
         [('Chicken thigh fillets', 0.5, 'g', 250), ('Onions', 0.003, '', 1), ('Chopped tomatoes', 0.3, 'g', 400),
          ('Curry paste', 0.06, 'g', 50)],
         ahead=dict(steps=3, reheat=reheat('Reheat the curry', 15))),
    dish('veg-curry', 'Chickpea and spinach curry', 'main', 'g', 300, 250, 'Vegan: chickpeas, spinach and tomato.',
         [step('Chop the onions, garlic and ginger', 10, 'chop', per=2, hold=120),
          step('Fry the onions and spices', 12, 'hob', 'hob', per=2, hold=0),
          step('Simmer the curry', 20, 'hob', 'hob', ends=(3, 2), mid=2, hold=45,
               instructions='Add the chickpeas and tomatoes; stir in the spinach at the end.')],
         [('Chickpeas (tins)', 0.003, '', 1), ('Chopped tomatoes', 0.35, 'g', 400), ('Spinach', 0.2, 'g', 100),
          ('Onions', 0.003, '', 1), ('Curry paste', 0.06, 'g', 50)],
         ahead=dict(steps=3, reheat=reheat('Reheat the curry', 12))),
    dish('beef-stew', 'Slow-cooked beef stew', 'main', 'g', 350, 250,
         'Braising steak with carrots and onions, slow-cooked until tender.',
         [step('Chop the beef and veg', 20, 'chop', per=3, hold=120),
          step('Brown the beef', 15, 'hob', 'hob', per=4, hold=30),
          step('Slow-cook the stew', 360, None, 'slow_cooker', ends=(5, 2), hold=60,
               instructions='On low. Thicken at the end if you like.')],
         [('Braising steak', 0.5, 'g', 250), ('Carrots', 0.2, 'g', 50), ('Onions', 0.003, '', 1), ('Beef stock', 0.4, 'ml', 500)],
         tips='No slow cooker? Change the last step to the oven at 140°C for about 3 hours.',
         ahead=dict(steps=3, reheat=reheat('Reheat the stew', 20))),
    dish('pulled-pork', 'Pulled pork', 'main', 'g', 250, 250, 'Pork shoulder slow-cooked with a sticky rub, then shredded.',
         [step('Rub the pork', 10, 'mix', hold=720),
          step('Slow-cook the pork', 480, None, 'slow_cooker', ends=(3, 2), hold=60),
          step('Shred the pork', 10, 'carve', per=2, hold=45)],
         [('Pork shoulder', 1.3, 'g', 250), ('BBQ sauce', 0.2, 'ml', 250)],
         ahead=dict(steps=3, reheat=reheat('Reheat the pork', 15))),
    dish('cottage-pie', 'Cottage pie', 'main', 'g', 400, 250, 'Beef mince in gravy under mashed potato, baked golden.',
         [step('Make the filling', 40, 'hob', 'hob', ends=(15, 2), mid=2, hold=60),
          step('Peel the potatoes', 15, 'peel', per=4, hold=60, after=[]),
          step('Boil the potatoes', 20, 'hob', 'hob', ends=(2, 2), hold=10, after=[1]),
          step('Mash and top the pie', 10, 'mix', per=2, hold=120, after=[0, 2]),
          step('Bake the pie', 30, 'oven', 'oven', ends=(2, 2), per_tray=2500, temp=(180, 200), hold=15)],
         [('Beef mince', 0.3, 'g', 250), ('Potatoes', 0.6, 'g', 500), ('Onions', 0.002, '', 1), ('Butter', 0.03, 'g', 25)],
         ahead=dict(steps=4, extra=15, note='Make it the day before and bake from the fridge.')),
    dish('fish-pie', 'Fish pie', 'main', 'g', 350, 250, 'Fish pie mix in a creamy sauce under mash, baked.',
         [step('Make the sauce and add the fish', 15, 'sauce', 'hob', hold=60),
          step('Peel the potatoes', 15, 'peel', per=4, hold=60, after=[]),
          step('Boil the potatoes', 20, 'hob', 'hob', ends=(2, 2), hold=10, after=[1]),
          step('Mash and top the pie', 10, 'mix', per=2, hold=120, after=[0, 2]),
          step('Bake the pie', 30, 'oven', 'oven', ends=(2, 2), per_tray=2500, temp=(180, 200), hold=10)],
         [('Fish pie mix', 0.35, 'g', 250), ('Potatoes', 0.6, 'g', 500), ('Milk', 0.3, 'ml', 500)],
         ahead=dict(steps=4, extra=15)),
    dish('mac-cheese', 'Macaroni cheese', 'main', 'g', 300, 250, 'Macaroni in cheese sauce, baked until bubbling.',
         [step('Boil the macaroni', 10, 'hob', 'hob', ends=(2, 2), hold=15),
          step('Make the cheese sauce', 12, 'sauce', 'hob', hold=20, after=[]),
          step('Mix and bake', 20, 'oven', 'oven', ends=(4, 2), per_tray=2000, temp=(180, 200), hold=10, after=[0, 1])],
         [('Macaroni', 0.3, 'g', 500), ('Mature cheddar', 0.2, 'g', 100), ('Milk', 0.5, 'ml', 500)]),
    dish('risotto', 'Mushroom risotto', 'main', 'g', 300, 250, 'Arborio rice cooked slowly with stock and mushrooms.',
         [step('Chop the onion and mushrooms', 10, 'chop', per=2, hold=60),
          step('Cook the risotto', 25, 'hob', 'hob', hold=5, instructions='Add the stock a ladle at a time, stirring.'),
          step('Rest and stir in the cheese', 2, None, hold=5)],
         [('Arborio rice', 0.27, 'g', 250), ('Mushrooms', 0.4, 'g', 250), ('Vegetable stock', 1, 'ml', 500),
          ('Parmesan', 0.05, 'g', 50)]),
    dish('nut-roast', 'Nut roast', 'main', 'g', 200, 250, 'Vegetarian: nuts, lentils and veg baked in a loaf tin.',
         [step('Make the nut roast mix', 20, 'mix', hold=720),
          step('Bake the nut roast', 45, 'oven', 'oven', ends=(2, 2), per_tray=1500, temp=(170, 190), hold=0),
          step('Rest and slice', 10, 'carve', ends=(0, 5), hold=20)],
         [('Mixed nuts', 0.3, 'g', 100), ('Red lentils', 0.2, 'g', 250), ('Onions', 0.003, '', 1)]),
    dish('quiche', 'Quiche', 'main', 'g', 150, 250, 'A homemade quiche in a shortcrust case.',
         [step('Make the filling and fill the case', 15, 'mix', hold=120),
          step('Bake the quiche', 35, 'oven', 'oven', ends=(2, 2), per_tray=1200, temp=(160, 180), hold=60)],
         [('Shortcrust pastry case', 0.0008, '', 1), ('Eggs', 0.016, '', 1), ('Double cream', 0.6, 'ml', 300)],
         tips='Good warm or at room temperature.',
         ahead=dict(steps=2, note='Fine made the day before and served cold or warmed through.')),
    dish('turkey-crown', 'Roast turkey crown', 'main', 'g', 300, 250, 'A turkey crown (breast on the bone), roasted.',
         [step('Prepare the turkey', 10, 'mix', hold=60, instructions='Butter under the skin, season, cover with bacon or foil.'),
          step('Roast the turkey', 70, 'oven', 'oven', per=20, scale='piece_kg', ends=(5, 5), mid=3, per_tray=5000,
               temp=(175, 185), instructions='20 min per kg + 70 at 180°C fan. ' + POULTRY_CHECK),
          step('Rest the turkey', 20, None, ends=(0, 0), hold=30, instructions='Cover with foil.'),
          dict(name='Carve the turkey', **CARVE)],
         [('Turkey crown', 1, 'g', 500), ('Butter', 0.02, 'g', 25), ('Streaky bacon rashers', 0.003, '', 1)],
         min_quantity=1500, max_piece=4000, safety=POULTRY_CHECK, sources=[BRITISH_TURKEY, FSA],
         tips='Over 4 kg of crown is roasted as two crowns side by side (one crown over 4 kg needs 90 minutes, not 70, on top).'),
    dish('glazed-ham', 'Glazed ham', 'main', 'g', 200, 250, 'A gammon joint simmered, then glazed and roasted.',
         [step('Simmer the gammon', 20, None, 'hob', per=44, ends=(5, 2), hold=60,
               instructions='20 min per 450 g + 20, gently simmering.'),
          step('Glaze the ham', 10, 'mix', hold=30),
          step('Roast the glazed ham', 20, 'oven', 'oven', ends=(2, 2), per_tray=4000, temp=(160, 170), hold=60),
          dict(name='Carve the ham', **CARVE)],
         [('Gammon joint', 1, 'g', 500), ('Honey', 0.03, 'g', 50), ('Mustard', 0.02, 'g', 50)],
         min_quantity=1000, tips='Lovely cold too.', safety='Pork must be cooked through: 70°C for 2 minutes in the middle.',
         sources=[LOVE_PORK_GAMMON, FSA]),

    # Mains: quick cooking
    dish('stir-fry', 'Chicken stir-fry', 'main', 'g', 250, 250, 'Chicken and vegetables stir-fried with a sauce.',
         [step('Slice the chicken and vegetables', 15, 'slice', per=4, hold=120),
          step('Stir-fry the chicken', 6, 'hob', 'hob', per=3, hold=10),
          step('Stir-fry the veg and add the sauce', 6, 'hob', 'hob', per=2, hold=5)],
         [('Chicken breast', 0.5, 'g', 250), ('Stir-fry vegetables', 0.5, 'g', 300), ('Stir-fry sauce', 0.2, 'ml', 120)],
         tips='Cook in batches if the wok is crowded; that is what the extra minutes for bigger amounts are.'),
    dish('noodles', 'Egg noodles', 'side', 'g', 75, 50, 'Dried egg noodles.',
         [step('Cook the noodles', 5, 'hob', 'hob', ends=(1, 2), hold=10)],
         [('Dried egg noodles', 1, 'g', 250)]),
    dish('fajitas', 'Chicken fajitas', 'main', 'g', 200, 250, 'Spiced chicken, peppers and onions with warm tortillas.',
         [step('Slice the chicken, peppers and onions', 15, 'slice', per=4, hold=120),
          step('Fry the fajita filling', 15, 'hob', 'hob', per=3, hold=15),
          step('Warm the tortillas', 5, None, 'oven', ends=(1, 1), per_tray=2000, temp=(150, 200), hold=10, after=[0])],
         [('Chicken breast', 0.6, 'g', 250), ('Peppers', 0.005, '', 1), ('Tortilla wraps', 0.01, '', 8),
          ('Fajita seasoning', 0.03, 'g', 30)]),
    dish('salmon', 'Baked salmon fillets', 'main', 'each', 1, 1, 'Salmon fillets baked with lemon.',
         [step('Season the salmon', 5, 'mix', per=0.5, scale='item', hold=60),
          step('Bake the salmon', 15, 'oven', 'oven', ends=(2, 2), per_tray=8, temp=(180, 200), hold=5)],
         [('Salmon fillets', 1, '', 1), ('Lemons', 0.25, '', 1)]),
    dish('battered-fish', 'Battered fish (frozen)', 'main', 'each', 1, 1, 'Frozen battered fish fillets, baked.',
         [step('Bake the fish', 25, 'oven', 'oven', ends=(2, 2), mid=1, per_tray=6, temp=(190, 210), hold=5)],
         [('Frozen battered fish fillets', 1, '', 1)]),
    dish('sausages', 'Sausages', 'main', 'each', 2.5, 1, 'Pork sausages, baked in the oven.',
         [step('Bake the sausages', 25, 'oven', 'oven', ends=(2, 2), mid=1, per_tray=16, temp=(180, 200), hold=15)],
         [('Pork sausages', 1, '', 1)]),
    dish('steak', 'Steak', 'main', 'each', 1, 1, 'Sirloin or rib-eye steaks, pan-fried and rested.',
         [step('Season the steaks', 3, 'mix', hold=60),
          step('Fry the steaks', 4, 'hob', 'hob', per=2.5, scale='item', hold=0,
               instructions='Very hot pan, two at a time. 2-3 minutes each side for medium-rare.'),
          step('Rest the steaks', 5, None, ends=(0, 0), hold=5)],
         [('Steaks', 1, '', 1), ('Butter', 10, 'g', 25)]),
    dish('jacket-potatoes', 'Jacket potatoes', 'side', 'each', 1, 1, 'Baking potatoes baked until crisp outside.',
         [step('Bake the potatoes', 75, 'oven', 'oven', ends=(3, 2), per_tray=10, temp=(180, 200), hold=20,
               instructions='Prick, rub with oil and salt.')],
         [('Baking potatoes', 1, '', 1)]),

    # Barbecue and grill
    dish('burgers', 'Burgers', 'main', 'each', 1.5, 1, 'Beef burgers, grilled.',
         [step('Grill the burgers', 12, 'grill', 'grill', ends=(2, 2), mid=2, per_tray=6, hold=10)],
         [('Beef burgers', 1, '', 1), ('Burger buns', 1, '', 1)]),
    dish('bbq-burgers', 'Barbecue burgers', 'main', 'each', 1.5, 1, 'Beef burgers on the barbecue.',
         [step('Barbecue the burgers', 12, 'grill', 'bbq', ends=(2, 2), mid=2, per_tray=4, hold=10)],
         [('Beef burgers', 1, '', 1), ('Burger buns', 1, '', 1)]),
    dish('bbq-sausages', 'Barbecue sausages', 'main', 'each', 2, 1, 'Pork sausages on the barbecue.',
         [step('Barbecue the sausages', 15, 'grill', 'bbq', ends=(2, 2), mid=3, per_tray=8, hold=15)],
         [('Pork sausages', 1, '', 1), ('Hot dog rolls', 0.5, '', 1)]),
    dish('bbq-chicken', 'Barbecue chicken thighs', 'main', 'each', 2, 1, 'Marinated chicken thighs on the barbecue.',
         [step('Marinate the chicken', 10, 'mix', hold=720),
          step('Barbecue the chicken', 30, 'grill', 'bbq', ends=(3, 2), mid=3, per_tray=6, hold=15,
               instructions='Turn often; cooked through with no pink.')],
         [('Chicken thighs (skin on)', 1, '', 1), ('Marinade', 15, 'ml', 50)]),
    dish('halloumi-skewers', 'Halloumi and veg skewers', 'main', 'each', 2, 1, 'Vegetarian skewers for the barbecue or grill.',
         [step('Thread the skewers', 3, 'chop', per=1, scale='item', hold=240),
          step('Barbecue the skewers', 10, 'grill', 'bbq', ends=(2, 2), mid=2, per_tray=8, hold=5)],
         [('Halloumi', 50, 'g', 250), ('Peppers', 0.25, '', 1), ('Courgettes', 0.2, '', 1)]),
    dish('corn-on-the-cob', 'Corn on the cob', 'veg', 'each', 1, 1, 'Sweetcorn cobs, boiled and buttered.',
         [step('Boil the corn', 8, 'hob', 'hob', ends=(1, 1), hold=15)],
         [('Corn on the cob', 1, '', 1), ('Butter', 8, 'g', 25)]),
    dish('deep-fried-chips', 'Chips (deep fried)', 'side', 'g', 200, 100, 'Proper chips, twice-fried in a deep fat fryer.',
         [step('Peel and cut the chips', 15, 'peel', per=6, hold=60),
          step('Fry the chips the first time', 6, 'grill', 'deep_fryer', ends=(1, 1), per_tray=500, hold=120),
          step('Fry the chips until golden', 3, 'grill', 'deep_fryer', ends=(1, 1), per_tray=500, hold=5)],
         [('Maris Piper potatoes', 1.3, 'g', 500)]),

    # Breakfast and brunch
    dish('bacon', 'Bacon', 'breakfast', 'each', 2, 1, 'Back bacon rashers, grilled.',
         [step('Grill the bacon', 10, 'grill', 'grill', ends=(1, 1), mid=1, per_tray=8, hold=10)],
         [('Back bacon rashers', 1, '', 1)]),
    dish('fried-eggs', 'Fried eggs', 'breakfast', 'each', 1, 1, 'Eggs fried in a pan, four at a time.',
         [step('Fry the eggs', 4, 'hob', 'hob', per=1, scale='item', hold=3)],
         [('Eggs', 1, '', 1)]),
    dish('scrambled-eggs', 'Scrambled eggs', 'breakfast', 'each', 2, 1, 'Eggs scrambled with butter.',
         [step('Beat the eggs', 3, 'mix', per=0.2, scale='item', hold=30),
          step('Scramble the eggs', 5, 'hob', 'hob', per=0.3, scale='item', hold=3)],
         [('Eggs', 1, '', 1), ('Butter', 5, 'g', 25)]),
    dish('baked-beans', 'Baked beans', 'breakfast', 'g', 100, 100, 'Tinned baked beans, heated.',
         [step('Heat the beans', 6, 'hob', 'hob', ends=(1, 1), mid=1, hold=15)],
         [('Baked beans (415 g tins)', 0.0025, '', 1)]),
    dish('mushrooms', 'Fried mushrooms', 'breakfast', 'g', 60, 50, 'Mushrooms fried in butter.',
         [step('Slice the mushrooms', 5, 'slice', per=5, hold=60),
          step('Fry the mushrooms', 8, 'hob', 'hob', ends=(1, 1), mid=2, hold=10)],
         [('Mushrooms', 1, 'g', 250)]),
    dish('toast', 'Toast', 'breakfast', 'each', 2, 1, 'Toast made under the grill.',
         [step('Toast the bread', 4, None, 'grill', ends=(1, 1), mid=1, per_tray=6, hold=5)],
         [('Bread (slices)', 1, '', 1)], tips='Under the grill. Using a toaster? Add it as "Other" in My kitchen and change the step.'),
    dish('pancakes', 'Pancakes', 'breakfast', 'each', 3, 1, 'Thin pancakes, cooked one by one.',
         [step('Make the batter', 5, 'mix', hold=120),
          step('Cook the pancakes', 2, 'hob', 'hob', per=1.5, scale='item', hold=10,
               instructions='Keep them warm in a low oven or under a tea towel.')],
         [('Plain flour', 35, 'g', 100), ('Eggs', 0.35, '', 1), ('Milk', 100, 'ml', 250)]),

    # Sides
    dish('rice', 'Boiled rice', 'side', 'g', 75, 50, 'Basmati or long-grain rice.',
         [step('Rinse the rice', 3, None, hold=60),
          step('Cook the rice', 12, 'hob', 'hob', ends=(2, 1), hold=0),
          step('Steam the rice off the heat', 5, None, ends=(0, 1), hold=15)],
         [('Basmati rice', 1, 'g', 500)]),
    dish('naan', 'Naan breads', 'side', 'each', 0.5, 1, 'Shop-bought naans, warmed.',
         [step('Warm the naans', 4, None, 'oven', ends=(1, 1), per_tray=4, temp=(180, 200), hold=5)],
         [('Naan breads', 1, '', 1)]),
    dish('new-potatoes', 'New potatoes', 'side', 'g', 200, 250, 'Baby new potatoes, boiled and buttered.',
         [step('Boil the potatoes', 18, 'hob', 'hob', ends=(2, 2), per=1, hold=15)],
         [('New potatoes', 1, 'g', 500), ('Butter', 0.02, 'g', 25)]),
    dish('couscous', 'Couscous', 'side', 'g', 70, 50, 'Couscous soaked in hot stock.',
         [step('Soak the couscous', 8, None, ends=(2, 1), hold=15)],
         [('Couscous', 1, 'g', 250), ('Vegetable stock', 1.3, 'ml', 250)]),
    dish('bread-rolls', 'Bread rolls', 'side', 'each', 1, 1, 'Part-baked bread rolls, finished in the oven.',
         [step('Bake the rolls', 10, None, 'oven', ends=(1, 1), per_tray=12, temp=(180, 200), hold=15)],
         [('Part-baked bread rolls', 1, '', 1)]),

    # Vegetables and salads
    dish('roast-veg', 'Roasted vegetables', 'veg', 'g', 150, 250, 'Peppers, courgettes, onions and tomatoes roasted.',
         [step('Chop the vegetables', 15, 'chop', per=4, hold=120),
          step('Roast the vegetables', 35, 'oven', 'oven', ends=(2, 2), mid=1, per_tray=1200, temp=(180, 200), hold=20)],
         [('Mixed vegetables', 1, 'g', 500), ('Olive oil', 0.03, 'ml', 50)]),
    dish('green-salad', 'Green salad', 'veg', 'g', 50, 50, 'Mixed leaves, cucumber and a dressing.',
         [step('Make the salad', 10, 'chop', per=10, hold=30, instructions='Dress it just before serving.')],
         [('Mixed salad leaves', 0.7, 'g', 100), ('Cucumber', 0.004, '', 1)]),
    dish('coleslaw', 'Coleslaw', 'veg', 'g', 70, 50, 'Homemade coleslaw.',
         [step('Make the coleslaw', 15, 'chop', per=8, hold=240)],
         [('White cabbage', 0.6, 'g', 500), ('Carrots', 0.3, 'g', 50), ('Mayonnaise', 0.25, 'g', 100)]),
    dish('mushy-peas', 'Mushy peas', 'veg', 'g', 80, 50, 'Tinned mushy peas, heated.',
         [step('Heat the mushy peas', 5, 'hob', 'hob', ends=(1, 1), hold=15)],
         [('Mushy peas (300 g tins)', 0.0034, '', 1)]),

    # Sauces
    dish('cheese-sauce', 'Cheese sauce', 'sauce', 'ml', 80, 50, 'A white sauce with mature cheddar.',
         [step('Make the cheese sauce', 12, 'sauce', 'hob', per=4, hold=20)],
         [('Milk', 0.9, 'ml', 500), ('Mature cheddar', 0.4, 'g', 100), ('Butter', 0.08, 'g', 25), ('Plain flour', 0.08, 'g', 25)]),
    dish('custard', 'Custard', 'sauce', 'ml', 100, 50, 'Custard made from powder and milk.',
         [step('Make the custard', 10, 'sauce', 'hob', per=3, hold=20)],
         [('Milk', 1, 'ml', 500), ('Custard powder', 0.04, 'g', 50)]),
    dish('bread-sauce', 'Bread sauce', 'sauce', 'ml', 60, 50, 'Milk infused with onion and cloves, thickened with bread.',
         [step('Infuse the milk', 20, None, 'hob', ends=(3, 1), hold=60),
          step('Finish the bread sauce', 5, 'sauce', 'hob', hold=30)],
         [('Milk', 1, 'ml', 500), ('White bread', 0.4, 'g', 100)],
         ahead=dict(steps=2, reheat=reheat('Reheat the bread sauce', 5))),

    # Starters and finger food
    dish('soup', 'Vegetable soup', 'starter', 'ml', 300, 250, 'A smooth vegetable soup (carrot and coriander, or tomato).',
         [step('Chop the vegetables', 15, 'chop', per=4, hold=120),
          step('Soften the onions', 10, 'hob', 'hob', ends=(2, 2), hold=0),
          step('Simmer the soup', 25, 'hob', 'hob', ends=(2, 2), hold=30),
          step('Blend the soup', 5, 'mix', per=1, hold=30)],
         [('Carrots', 0.6, 'g', 500), ('Onions', 0.002, '', 1), ('Vegetable stock', 0.7, 'ml', 500)],
         ahead=dict(steps=4, reheat=reheat('Reheat the soup', 10))),
    dish('garlic-mushrooms', 'Garlic mushrooms', 'starter', 'g', 100, 50, 'Mushrooms in garlic butter.',
         [step('Fry the garlic mushrooms', 10, 'hob', 'hob', ends=(2, 2), mid=2, hold=5)],
         [('Mushrooms', 1, 'g', 250), ('Butter', 0.15, 'g', 25), ('Garlic bulbs', 0.002, '', 1)]),
    dish('prawn-cocktail', 'Prawn cocktail', 'starter', 'each', 1, 1, 'Prawns in Marie Rose sauce on lettuce.',
         [step('Make the prawn cocktails', 3, 'mix', per=2, scale='item', hold=60, instructions='Keep in the fridge.')],
         [('Cooked prawns', 80, 'g', 150), ('Mayonnaise', 25, 'g', 100), ('Little Gem lettuces', 0.25, '', 1)]),
    dish('sandwiches', 'Sandwich platter', 'starter', 'each', 1.5, 1, 'Rounds of sandwiches cut into quarters.',
         [step('Make the sandwiches', 5, 'mix', per=3, scale='item', hold=60, instructions='Cover and keep cool.')],
         [('Bread (slices)', 2, '', 1), ('Sandwich fillings', 40, 'g', 100)]),

    # Desserts
    dish('apple-crumble', 'Apple crumble', 'dessert', 'g', 150, 250, 'Bramley apples under a buttery crumble.',
         [step('Make the crumble', 20, 'peel', per=4, hold=240),
          step('Bake the crumble', 40, 'oven', 'oven', ends=(2, 2), per_tray=2000, temp=(170, 190), hold=30)],
         [('Bramley apples', 0.6, 'g', 500), ('Plain flour', 0.25, 'g', 250), ('Butter', 0.15, 'g', 250), ('Sugar', 0.15, 'g', 250)],
         ahead=dict(steps=1, extra=5, note='Assemble the day before; bake from the fridge.')),
    dish('sticky-toffee', 'Sticky toffee pudding', 'dessert', 'g', 120, 250, 'Date sponge with toffee sauce.',
         [step('Make the sponge mix', 20, 'bake', hold=30),
          step('Bake the pudding', 35, 'oven', 'oven', ends=(2, 2), per_tray=1500, temp=(160, 180), hold=30),
          step('Make the toffee sauce', 8, 'sauce', 'hob', hold=30, after=[])],
         [('Dates', 0.25, 'g', 200), ('Self-raising flour', 0.25, 'g', 500), ('Double cream', 0.4, 'ml', 300)],
         ahead=dict(steps=3, reheat=reheat('Warm the pudding', 15, on='oven', temp=(150, 170)))),
    dish('christmas-pudding', 'Christmas pudding', 'dessert', 'g', 115, 454, 'A shop-bought Christmas pudding, steamed.',
         [step('Steam the pudding', 60, None, 'hob', ends=(3, 3), mid=2, hold=20,
               instructions='Top up the water if needed. Or microwave following the packet.')],
         [('Christmas pudding (454 g)', 0.0022, '', 1)]),
    dish('cheesecake', 'Cheesecake', 'dessert', 'g', 120, 250, 'A no-bake lemon cheesecake.',
         [step('Make the base and filling', 25, 'mix', hold=120),
          step('Chill the cheesecake', 240, None, ends=(0, 0), hold=1440)],
         [('Digestive biscuits', 0.2, 'g', 250), ('Cream cheese', 0.4, 'g', 180), ('Double cream', 0.25, 'ml', 300)],
         ahead=dict(steps=2, note='Best made the day before.')),
    dish('trifle', 'Trifle', 'dessert', 'g', 180, 250, 'Sponge, fruit, jelly, custard and cream.',
         [step('Make the jelly layer', 15, 'mix', hold=60),
          step('Let the jelly set', 180, None, ends=(0, 0), hold=1440),
          step('Add the custard and cream', 10, 'mix', hold=720)],
         [('Trifle sponges', 0.02, '', 1), ('Jelly', 0.0007, '', 1), ('Ready-made custard', 0.4, 'ml', 500),
          ('Double cream', 0.25, 'ml', 300)],
         ahead=dict(steps=3, note='Make it the day before.')),

    # Baking
    dish('victoria-sponge', 'Victoria sponge', 'baking', 'each', 0.1, 1, 'Two sponges sandwiched with jam and cream.',
         [step('Make the cake mix', 15, 'bake', hold=10),
          step('Bake the sponges', 22, 'oven', 'oven', ends=(2, 2), per_tray=1, temp=(160, 170), hold=0),
          step('Cool the sponges', 30, None, ends=(0, 0), hold=720),
          step('Fill the cake', 10, 'mix', hold=240)],
         [('Self-raising flour', 225, 'g', 500), ('Butter', 225, 'g', 250), ('Caster sugar', 225, 'g', 500),
          ('Eggs', 4, '', 1), ('Strawberry jam', 100, 'g', 340)], min_quantity=1),
    dish('scones', 'Scones', 'baking', 'each', 1.5, 1, 'Plain or fruit scones.',
         [step('Make and cut the scones', 15, 'bake', per=0.3, scale='item', hold=30),
          step('Bake the scones', 12, 'oven', 'oven', ends=(2, 2), per_tray=12, temp=(200, 210), hold=0),
          step('Cool the scones', 10, None, ends=(0, 0), hold=180)],
         [('Self-raising flour', 40, 'g', 500), ('Butter', 10, 'g', 250), ('Milk', 20, 'ml', 250)]),
    dish('brownies', 'Chocolate brownies', 'baking', 'each', 1, 1, 'A tray of fudgy brownies, cut into squares.',
         [step('Make the brownie mix', 15, 'bake', hold=15),
          step('Bake the brownies', 25, 'oven', 'oven', ends=(2, 2), per_tray=16, temp=(160, 170), hold=0),
          step('Cool and cut the brownies', 45, 'carve', ends=(0, 5), hold=1440)],
         [('Dark chocolate', 12, 'g', 100), ('Butter', 12, 'g', 250), ('Caster sugar', 18, 'g', 500), ('Eggs', 0.2, '', 1)],
         ahead=dict(steps=3)),
    dish('cupcakes', 'Cupcakes', 'baking', 'each', 1.5, 1, 'Iced cupcakes.',
         [step('Make the cupcake mix', 15, 'bake', hold=10),
          step('Bake the cupcakes', 18, 'oven', 'oven', ends=(2, 2), per_tray=12, temp=(160, 170), hold=0),
          step('Cool the cupcakes', 30, None, ends=(0, 0), hold=720),
          step('Ice the cupcakes', 2, 'mix', per=1, scale='item', hold=720)],
         [('Self-raising flour', 15, 'g', 500), ('Butter', 25, 'g', 250), ('Icing sugar', 25, 'g', 500), ('Eggs', 0.2, '', 1)],
         ahead=dict(steps=4)),
]

# Meal templates: a starting point the chat or a person can change. Templates with courses serve each course at
# its own time (offset in minutes from the meal's serve time); dishes in no course are served at the meal's time.
TEMPLATES = [
    dict(key='roast-chicken-dinner', name='Roast chicken dinner',
         description='Roast chicken, roast potatoes, carrots, broccoli, stuffing and gravy.',
         dishes=['roast-chicken', 'roast-potatoes', 'carrots', 'broccoli', 'stuffing', 'gravy']),
    dict(key='roast-beef-dinner', name='Roast beef dinner',
         description='Roast beef, roast potatoes, Yorkshire puddings, carrots, parsnips, broccoli and gravy.',
         dishes=['roast-beef', 'roast-potatoes', 'yorkshire-puddings', 'carrots', 'roast-parsnips', 'broccoli', 'gravy']),
    dict(key='spaghetti-bolognese', name='Spaghetti bolognese',
         description='Bolognese sauce, pasta, garlic bread and a green salad.',
         dishes=['bolognese', 'pasta', 'garlic-bread', 'green-salad']),
    dict(key='curry-night', name='Curry night',
         description='Chicken curry, chickpea and spinach curry, rice and naan breads.',
         dishes=['chicken-curry', 'veg-curry', 'rice', 'naan']),
    dict(key='stir-fry-night', name='Stir-fry', description='Chicken stir-fry with egg noodles.',
         dishes=['stir-fry', 'noodles']),
    dict(key='fajita-night', name='Fajitas', description='Chicken fajitas with salad.',
         dishes=['fajitas', 'green-salad']),
    dict(key='pie-night', name='Cottage pie', description='Cottage pie with peas and carrots.',
         dishes=['cottage-pie', 'peas', 'carrots']),
    dict(key='fish-and-chips', name='Fish and chips', description='Battered fish, oven chips and mushy peas.',
         dishes=['battered-fish', 'oven-chips', 'mushy-peas']),
    dict(key='full-english', name='Full English breakfast',
         description='Sausages, bacon, eggs, beans, mushrooms, hash browns and toast.',
         dishes=['sausages', 'bacon', 'fried-eggs', 'baked-beans', 'mushrooms', 'hash-browns', 'toast']),
    dict(key='barbecue', name='Barbecue',
         description='Burgers, sausages, chicken, halloumi skewers, corn on the cob, coleslaw and salad.',
         dishes=['bbq-burgers', 'bbq-sausages', 'bbq-chicken', 'halloumi-skewers', 'corn-on-the-cob', 'coleslaw',
                 'green-salad']),
    dict(key='pizza-night', name='Pizza and chips night',
         description='Oven pizzas, oven chips and garlic bread.',
         dishes=['oven-pizza', 'oven-chips', 'garlic-bread']),
    dict(key='kids-tea', name="Kids' tea",
         description='Chicken nuggets, oven chips and peas.',
         dishes=['chicken-nuggets', 'oven-chips', 'peas']),
    dict(key='dinner-party', name='Three-course dinner party',
         description='Soup to start, salmon with new potatoes and green beans, then sticky toffee pudding.',
         courses=[dict(name='Starter', offset=0, dishes=['soup', 'bread-rolls']),
                  dict(name='Main', offset=40, dishes=['salmon', 'new-potatoes', 'green-beans']),
                  dict(name='Dessert', offset=95, dishes=['sticky-toffee', 'custard'])]),
    dict(key='christmas-dinner', name='Christmas dinner',
         description='Prawn cocktail; turkey with all the trimmings; Christmas pudding and custard.',
         courses=[dict(name='Starter', offset=0, dishes=['prawn-cocktail']),
                  dict(name='Main', offset=30, dishes=['turkey-crown', 'roast-potatoes', 'pigs-in-blankets', 'stuffing',
                                                       'sprouts', 'carrots', 'roast-parsnips', 'gravy', 'bread-sauce']),
                  dict(name='Pudding', offset=105, dishes=['christmas-pudding', 'custard'])]),
    dict(key='buffet', name='Buffet in two waves',
         description='Finger food for a crowd: one lot out at the start, a hot second wave an hour later.',
         courses=[dict(name='First wave', offset=0, dishes=['sandwiches', 'sausage-rolls', 'mini-quiches', 'veg-samosas']),
                  dict(name='Second wave', offset=60, dishes=['chicken-wings', 'cocktail-sausages', 'pizza-bites',
                                                              'spring-rolls'])]),
    dict(key='afternoon-tea', name='Afternoon tea', description='Sandwiches, scones and a Victoria sponge.',
         dishes=['sandwiches', 'scones', 'victoria-sponge']),
]


# Dishes that must be cooked through (minced meat, poultry, pork, sausages) or are reheated get the FSA's check.
_COOK_THROUGH = {'bolognese', 'chilli', 'lasagne', 'cottage-pie', 'chicken-curry', 'stir-fry', 'fajitas', 'sausages',
                 'burgers', 'bbq-burgers', 'bbq-sausages', 'bbq-chicken', 'pulled-pork', 'pigs-in-blankets', 'bacon',
                 'chicken-wings', 'cocktail-sausages', 'sausage-rolls', 'fish-pie', 'salmon', 'battered-fish'}
for _d in DISHES:
    if _d['key'] in _COOK_THROUGH:
        _d.setdefault('safety', COOK_THROUGH)
        _d.setdefault('sources', [FSA])
    if _d.get('ahead') and _d['ahead'].get('reheat'):
        _d['safety'] = (_d.get('safety', '') + ' ' + REHEAT).strip() if REHEAT not in _d.get('safety', '') else _d['safety']
        _d.setdefault('sources', [FSA])
