// Kinds of appliance, as in planner/kinds.py (the back end checks they match). `holds` is what one unit holds
// several of at once; `temps` means one temperature at a time for everything inside.
export const KINDS = {
  oven: { name: 'Oven', where: 'in the oven', holds: 'shelves', temps: true },
  hob: { name: 'Hob', where: 'on the hob', count: 'rings' },
  grill: { name: 'Grill', where: 'under the grill', holds: 'grill pans' },
  microwave: { name: 'Microwave', where: 'in the microwave' },
  air_fryer: { name: 'Air fryer', where: 'in the air fryer', holds: 'baskets', temps: true },
  slow_cooker: { name: 'Slow cooker', where: 'in the slow cooker' },
  pressure_cooker: { name: 'Pressure cooker', where: 'in the pressure cooker' },
  rice_cooker: { name: 'Rice cooker', where: 'in the rice cooker' },
  deep_fryer: { name: 'Deep fat fryer', where: 'in the fryer', holds: 'baskets' },
  bbq: { name: 'Barbecue', where: 'on the barbecue', holds: 'grill spaces' },
  warmer: { name: 'Warming drawer or hot cupboard', where: 'kept hot', holds: 'dishes' },
  other: { name: 'Other', where: 'on other kit' },
}

export const kindName = (kind) => (KINDS[kind] || KINDS.other).name
export const kindWhere = (kind) => (KINDS[kind] || KINDS.other).where

// For a step's "Uses" choice: everything you cook on (a warmer only keeps finished food hot).
export const COOKING_KINDS = Object.keys(KINDS).filter((k) => k !== 'warmer')

// The colour group each kind is drawn in on the charts: oven-like, hob-like, or other kit.
export function kindGroup(kind) {
  if (['oven', 'air_fryer', 'grill', 'bbq', 'deep_fryer'].includes(kind)) return kind === 'oven' ? 'oven' : 'heat'
  if (['hob', 'pressure_cooker', 'rice_cooker', 'slow_cooker'].includes(kind)) return 'hob'
  if (kind === 'microwave') return 'microwave'
  return 'other'
}
