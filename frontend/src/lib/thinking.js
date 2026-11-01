// Which kitchen scenes the chat plays while it works out an answer. It has to start the moment you press Send,
// before the chat has said anything, so it reads what's already known instead of asking the model: the words
// you typed, then where the meal's steps cook and what its dishes are. Up to three scenes, then always the plan.

// What each scene says under it, in turn.
export const CAPTIONS = {
  timer: ['Checking the clock…', 'Working back from serving…'],
  pot: ['Finding a gap on the hob…', 'Putting the kettle on…'],
  oven: ['Counting oven shelves…', 'Preheating…'],
  chop: ['Sorting the prep…', 'Sharpening the knives…'],
  plan: ['Writing it all down…', 'Ticking things off…'],
  peas: ['Giving it a stir…', 'Tossing it about…'],
  bbq: ['Lighting the coals…', 'Finding room on the grill…'],
  mixer: ['Creaming the butter…', 'Whisking it up…'],
  airfryer: ['Shaking the basket…', 'Heating the basket…'],
  microwave: ['Spinning it round…', 'Nearly ding…'],
  slow: ['Low and slow…', 'Letting it tick over…'],
}

// Words in a message, dish or step, checked in this order.
const WORDS = [
  ['bbq', /\b(barbecue|bbq|burgers?|kebabs?|grill(ed|ing)?)\b/i],
  ['mixer', /\b(cakes?|cupcakes?|sponge|batter|whisk|brownies?|pancakes?|yorkshires?|meringues?|icing)\b/i],
  ['airfryer', /\b(air ?fryer|chips|fries|wings|nuggets)\b/i],
  ['microwave', /\b(microwave|reheat|ready meal)\b/i],
  ['slow', /\b(slow cooker|stew|casserole|pulled pork)\b/i],
  ['oven', /\b(oven|roast(ed|ing)?|bake[ds]?|baking|lasagne|pies?|sausage rolls?|traybake|jacket)\b/i],
  ['pot', /\b(boil(ed|ing)?|simmer|gravy|soups?|curry|pasta|rice|sauce|hob|custard)\b/i],
  ['chop', /\b(chop(ped|ping)?|peel(ed|ing|s)?|slice|dice|veg|vegetables|salad|carrots?|onions?|potato(es)?|prep)\b/i],
  ['peas', /\b(peas?|stir[- ]?fry|wok|frying pan|greens)\b/i],
  ['timer', /\b(\d{1,2}(:\d\d)?\s?(am|pm)|\d{1,2}:\d\d|earlier|later|move|hours?|minutes)\b/i],
]

// Where a step cooks (the planner's appliance kinds). A warmer only keeps food hot, so it has no scene.
const KIND_SCENE = {
  oven: 'oven', hob: 'pot', pressure_cooker: 'pot', rice_cooker: 'pot', deep_fryer: 'pot', bbq: 'bbq', grill: 'bbq',
  air_fryer: 'airfryer', microwave: 'microwave', slow_cooker: 'slow',
}

export function pickScenes(message, meal) {
  const picks = []
  const add = (scene) => { if (scene && picks.length < 3 && !picks.includes(scene)) picks.push(scene) }
  const words = (text, timer) => WORDS.forEach(([scene, re]) => { if ((timer || scene !== 'timer') && re.test(text || '')) add(scene) })
  words(message, true)
  const dishes = (meal && meal.dishes) || []
  const steps = dishes.flatMap((d) => d.steps || [])
  steps.forEach((s) => add(KIND_SCENE[s.appliance_kind]))
  dishes.forEach((d) => words(d.name))
  steps.forEach((s) => words(s.name))
  if (steps.some((s) => !s.appliance_kind)) add('chop')
  if (!picks.length) { add('timer'); add('peas') }
  return [...picks, 'plan']
}
