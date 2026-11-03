// Turning a plan into the friendly summary on the meal page: the big moments, phases of work with the quiet
// stretches between them, and who's doing what. Everything here is worked out from the plan, for any kind of meal.

import { kindGroup } from './kinds.js'

// What each step uses, from the meal's own steps, as a colour group (see kindGroup: oven, heat for grills, air fryers
// and barbecues, hob, microwave, other); "counter" for hands-on work with no appliance; "rest" for steps that just
// wait (resting meat, chilling).
export function stepKinds(meal) {
  const kinds = {}
  for (const d of meal.dishes || []) {
    for (const s of d.steps) kinds[String(s.id)] = s.appliance_kind || null
  }
  return kinds
}

export function kindOfTask(task, kinds) {
  const kind = kinds[String(task.meal_step || task.step)]
  if (kind) return kindGroup(kind)
  return task.segments && task.segments.length ? 'counter' : 'rest'
}

const MAX_MOMENTS = 6

// The handful of moments worth knowing without reading the whole plan: the first job, turning the oven on and
// changing it, the longest oven jobs going in and coming out, and serving.
// When each lot of food is served: each course, and the meal's own time if anything isn't in a course.
export function serves(plan) {
  const delay = plan.delay || 0
  const courses = (plan.courses || []).map((c) => ({ at: c.at + delay, text: `Serve the ${lowerFirst(c.name)}` }))
  const loose = !courses.length || plan.tasks.some((t) => t.final && !t.serve)
  const all = loose && !courses.some((c) => c.at === delay) ? [{ at: delay, text: 'Serve' }, ...courses] : courses
  return all.sort((a, b) => a.at - b.at)
}

export function lastServe(plan) {
  const list = serves(plan)
  return list.length ? list[list.length - 1].at : plan.delay || 0
}

export function bigMoments(plan, kinds) {
  if (!plan || !plan.tasks.length) return []
  const serveList = serves(plan)
  const serveAt = serveList[serveList.length - 1].at
  const candidates = []
  const first = [...plan.tasks].sort((a, b) => a.start - b.start)[0]
  candidates.push({ at: first.start, text: `Start: ${lowerFirst(first.name)}`, kind: kindOfTask(first, kinds), rank: 0 })
  for (const r of plan.reminders || []) {
    if (/^Turn off/.test(r.text) && r.at >= serveAt - 1) continue
    candidates.push({ at: r.at, text: shortReminder(r.text), kind: 'oven', rank: /^Turn on/.test(r.text) ? 1 : 3 })
  }
  const ovenJobs = plan.tasks.filter((t) => kindOfTask(t, kinds) === 'oven' && t.duration >= 30)
    .sort((a, b) => b.duration - a.duration).slice(0, 2)
  for (const t of ovenJobs) {
    candidates.push({ at: t.start, text: `${t.dish_name} in`, kind: 'oven', rank: 2 })
    candidates.push({ at: t.end, text: `${t.dish_name} out`, kind: 'oven', rank: 4 })
  }
  // One moment per time; the most useful wins.
  const byTime = new Map()
  for (const c of candidates.sort((a, b) => a.rank - b.rank)) if (!byTime.has(c.at)) byTime.set(c.at, c)
  for (const s of serveList) byTime.delete(s.at)
  const chosen = [...byTime.values()].filter((c) => c.at < serveAt).sort((a, b) => a.rank - b.rank || a.at - b.at)
    .slice(0, Math.max(2, MAX_MOMENTS - serveList.length))
  return [...chosen, ...serveList.map((s) => ({ ...s, kind: 'serve' }))].sort((a, b) => a.at - b.at)
}

// "Turn on the oven to 210°C" -> "Oven on, 210°C"; "Turn the oven down to 170°C" -> "Oven down to 170°C".
export function shortReminder(text) {
  const short = text
    .replace(/^Turn on the (.+) to (\d+°C)$/, '$1 on, $2')
    .replace(/^Turn the (.+) (up|down) to (\d+°C)$/, '$1 $2 to $3')
    .replace(/^Turn off the (.+)$/, '$1 off')
  return short[0].toUpperCase() + short.slice(1)
}

function lowerFirst(text) {
  return text ? text[0].toLowerCase() + text.slice(1) : text
}

const QUIET = 20 // Minutes with nothing to do that split the work into phases.

// The plan as phases of work, split at quiet stretches (20 minutes or more with nobody needed). Each phase lists its
// hands-on moments and oven reminders in time order; the quiet stretch that follows it is noted too.
export function phases(plan) {
  if (!plan || !plan.tasks.length) return []
  const items = []
  for (const t of plan.tasks) {
    for (const s of t.segments) {
      items.push({ at: s.start, end: s.end, name: t.name, dish: t.dish_name, part: s.part, chef: s.chef_name,
        step: t.meal_step || t.step, done: t.done })
    }
  }
  for (const r of plan.reminders || []) items.push({ at: r.at, end: r.at, name: r.text, reminder: true })
  // Plating up: from when the first dish done in the last few minutes comes off, it waits on the plate.
  for (const p of plan.plating || []) items.push({ at: p.from, end: p.from, name: 'Plate up as each thing is ready', reminder: true })
  items.sort((a, b) => a.at - b.at || (a.reminder ? -1 : 1))
  const out = []
  let current = null
  let lastEnd = null
  for (const item of items) {
    if (!current || (lastEnd !== null && item.at - lastEnd >= QUIET)) {
      if (current) current.quietUntil = item.at
      current = { start: item.at, end: item.end, items: [], cooks: new Set() }
      out.push(current)
    }
    current.items.push(item)
    current.end = Math.max(current.end, item.end)
    if (item.chef) current.cooks.add(item.chef)
    lastEnd = lastEnd === null ? item.end : Math.max(lastEnd, item.end)
  }
  const busiest = (plan.explanation || []).find((e) => e.kind === 'busiest')
  out.forEach((p, i) => {
    p.title = out.length === 1 ? 'What to do' : i === 0 ? 'Getting started' : i === out.length - 1 ? 'The final stretch' : 'Meanwhile'
    p.cooks = [...p.cooks]
    p.busy = !!busiest && p.start < busiest.end && p.end > busiest.start
  })
  return out
}

// "most of it is the oven doing the work", when hands-on time is under half the total.
export function effortLine(plan) {
  const total = lastServe(plan) - plan.start
  const handsOn = (plan.chefs || []).reduce((a, c) => a + c.minutes, 0)
  if (!total) return ''
  if (handsOn < total / 2) return 'most of it is the cooking looking after itself'
  return `with about ${handsOn} minutes of hands-on work`
}
