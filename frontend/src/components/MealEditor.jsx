import { useEffect, useState } from 'react'
import { get } from '../lib/api.js'
import { useCategoryNames, useHousehold } from '../lib/household.jsx'
import { clock, toLocalInput } from '../lib/time.js'
import { COOKING_KINDS, kindGroup, kindName, kindWhere } from '../lib/kinds.js'
import { Field, Select } from './Field.jsx'
import WhoIsCooking from './WhoIsCooking.jsx'

// Editing a meal: the basics first (name, when, how many, who), then the courses if it has any, then each dish with
// its steps as plain sentences. Every detail of a step is still editable, in the "fine-tune" panel of the step you open.
function applianceOptions(appliances) {
  const kinds = [['', 'No appliance'], ...COOKING_KINDS.map((k) => [k, kindName(k)])]
  const specific = appliances.filter((a) => a.kind !== 'warmer').map((a) => [`id:${a.id}`, `${a.name} only`])
  return [...kinds, ...specific]
}

// "80 min in the oven", "20 min, hands-off", "5 min at the counter".
export function stepSummary(step) {
  if (step.appliance_kind) return { text: `${step.duration} min ${kindWhere(step.appliance_kind)}`, chip: kindGroup(step.appliance_kind) === 'hob' ? 'hob' : 'oven' }
  if (step.hands_on === 'ends' && !step.attend_start && !step.attend_end && !step.attend_mid) return { text: `${step.duration} min, hands-off`, chip: 'plain' }
  return { text: `${step.duration} min at the counter`, chip: 'you' }
}

function quantityStep(dish) {
  if (dish.unit === 'each') return 1
  return dish.quantity >= 1000 ? 100 : 50
}

function FineTune({ step, edit, remove, skills, appliances, chefs, onClose }) {
  const set = (field) => (value) => edit(step.id, { [field]: value })
  const applianceValue = step.pinned_appliance ? `id:${step.pinned_appliance}` : (step.appliance_kind || '')
  function setAppliance(value) {
    if (value && value.startsWith('id:')) edit(step.id, { pinned_appliance: Number(value.slice(3)) })
    else edit(step.id, { appliance_kind: value || '', pinned_appliance: null })
  }
  return (
    <>
      <div className="fine-tune">
        <Field label="Step" value={step.name} onSave={set('name')} />
        <Field label="How long (minutes)" type="number" min="1" value={step.duration} onSave={set('duration')} />
        <label className="field">Someone's needed
          <Select value={step.hands_on} onSave={set('hands_on')} label="Someone's needed"
            options={[['all', 'The whole time'], ['ends', 'At the start and end']]} />
        </label>
        {step.hands_on === 'ends' && (
          <>
            <Field label="Minutes at the start" type="number" min="0" value={step.attend_start} onSave={set('attend_start')} />
            <Field label="Minutes at the end" type="number" min="0" value={step.attend_end} onSave={set('attend_end')} />
          </>
        )}
        <label className="field">Skill needed
          <Select value={step.skill || ''} onSave={set('skill')} label="Skill" options={[['', 'Anyone'], ...skills.map((s) => [s.key, s.name])]} />
        </label>
        <label className="field">Uses
          <Select value={applianceValue} onSave={setAppliance} label="Appliance" options={applianceOptions(appliances)} />
        </label>
        {step.appliance_kind === 'oven' && (
          <div className="field">Oven °C (fan)
            <span className="temps">
              <Field type="number" value={step.temp_min} onSave={set('temp_min')} label="Lowest oven temperature" data-bare />–
              <Field type="number" value={step.temp_max} onSave={set('temp_max')} label="Highest oven temperature" data-bare />
            </span>
          </div>
        )}
        <Field label="Can wait up to (minutes)" type="number" min="0" value={step.hold_after} onSave={set('hold_after')} />
        <label className="field">Who does it
          <Select value={step.pinned_chef ? String(step.pinned_chef) : ''} onSave={(v) => edit(step.id, { pinned_chef: v ? Number(v) : null })}
            label="Who does it" options={[['', 'Whoever is free'], ...chefs.map((c) => [String(c.id), c.name])]} />
        </label>
        <Field label="Fixed start time" type="datetime-local" value={step.pinned_start ? toLocalInput(step.pinned_start) : ''}
          onSave={(v) => edit(step.id, { pinned_start: v || null })} />
        <label className="field check">
          <input type="checkbox" checked={!!step.day_before} onChange={(e) => edit(step.id, { day_before: e.target.checked })} />
          Do this ahead (the day before, or earlier in the day)
        </label>
      </div>
      <div className="fine-actions">
        <button type="button" className="link" onClick={onClose}>Hide details</button>
        <button type="button" className="link" style={{ color: 'var(--error)' }} onClick={() => remove(step.id)} aria-label={`Remove ${step.name}`}>Remove this step</button>
      </div>
    </>
  )
}

// Ingredients added to this dish for this meal (by the chat or by hand), on top of its recipe.
function Extras({ dish, actions }) {
  const [adding, setAdding] = useState(false)
  const [name, setName] = useState('')
  const [amount, setAmount] = useState('')
  const [unit, setUnit] = useState('g')
  const extras = dish.extras || []
  if (!extras.length && !adding) {
    return <button type="button" className="link small extras-add" onClick={() => setAdding(true)}>+ Add an ingredient for this meal</button>
  }
  function submit(e) {
    e.preventDefault()
    if (!name.trim() || !(Number(amount) > 0)) return
    actions.addExtra(dish.id, { name: name.trim(), amount: Number(amount), unit: unit === 'items' ? '' : unit })
    setName(''); setAmount(''); setAdding(false)
  }
  return (
    <div className="extras">
      {extras.length > 0 && (
        <ul>
          {extras.map((x) => (
            <li key={x.id}>
              <span className="tag extra">{x.replaces ? 'instead of ' + x.replaces.toLowerCase() : 'added'}</span> {x.name}
              {!x.replaces || x.amount ? <span className="muted small">{x.amount} {x.unit}</span> : null}
              <button type="button" className="icon" aria-label={`Remove ${x.name}`} onClick={() => actions.removeExtra(x.id)}>×</button>
            </li>
          ))}
        </ul>
      )}
      {adding ? (
        <form className="extras-form" onSubmit={submit}>
          <input aria-label="Ingredient" placeholder="e.g. Smoked paprika" value={name} onChange={(e) => setName(e.target.value)} />
          <input aria-label="Amount" type="number" min="0" step="any" placeholder="Amount" value={amount} onChange={(e) => setAmount(e.target.value)} />
          <select aria-label="Unit" value={unit} onChange={(e) => setUnit(e.target.value)}>
            <option value="g">g</option><option value="ml">ml</option><option value="items">items</option>
          </select>
          <button type="submit" className="primary">Add</button>
          <button type="button" className="link" onClick={() => setAdding(false)}>Cancel</button>
        </form>
      ) : (
        <button type="button" className="link small extras-add" onClick={() => setAdding(true)}>+ Add an ingredient</button>
      )}
    </div>
  )
}

function DishCard({ dish, actions, skills, appliances, chefs, courses }) {
  const [open, setOpen] = useState(false)
  const [openStep, setOpenStep] = useState(null)
  const total = dish.steps.reduce((a, s) => a + s.duration, 0)
  const by = quantityStep(dish)
  return (
    <div className={`dish-card${open ? ' open' : ''}`}>
      <div className="dish-head">
        <button className="link" onClick={() => setOpen(!open)} aria-expanded={open}>
          {dish.name}<span className="sub">{dish.steps.length} {dish.steps.length === 1 ? 'step' : 'steps'} · {total} min of cooking{dish.pieces > 1 ? ` · in ${dish.pieces} pieces` : ''}</span>
        </button>
        <div className="stepper small" role="group" aria-label={`How much ${dish.name}`}>
          <button type="button" aria-label={`Less ${dish.name}`} onClick={() => actions.dish(dish.id, { quantity: Math.max(by, dish.quantity - by) })}>–</button>
          <label className="qty">
            <Field type="number" min="1" step="any" value={dish.quantity} onSave={(q) => actions.dish(dish.id, { quantity: q })} label={`Quantity of ${dish.name}`} data-bare />
            <span>{dish.unit === 'each' ? 'items' : dish.unit}</span>
          </label>
          <button type="button" aria-label={`More ${dish.name}`} onClick={() => actions.dish(dish.id, { quantity: dish.quantity + by })}>+</button>
        </div>
        <button type="button" className="link" style={{ color: 'var(--muted)' }} aria-label={`Remove ${dish.name}`} onClick={() => actions.removeDish(dish.id)}>Remove</button>
      </div>
      {(courses.length > 0 || dish.make_ahead) && (
        <div className="dish-options">
          {courses.length > 0 && (
            <label className="field inline">Served with
              <select value={dish.course || ''} aria-label={`Course for ${dish.name}`}
                onChange={(e) => actions.dish(dish.id, { course: e.target.value ? Number(e.target.value) : null })}>
                <option value="">The meal's time</option>
                {courses.map((c) => <option key={c.id} value={c.id}>{c.name} ({clock(new Date(c.serve_at))})</option>)}
              </select>
            </label>
          )}
          {dish.make_ahead && (
            <label className="field check" title={dish.make_ahead.note}>
              <input type="checkbox" checked={dish.made_ahead} onChange={(e) => actions.dish(dish.id, { made_ahead: e.target.checked })} />
              Make it ahead{dish.make_ahead.note && <span className="muted small"> · {dish.make_ahead.note}</span>}
            </label>
          )}
        </div>
      )}
      <Extras dish={dish} actions={actions} />
      {open && (
        <>
          <ol className="step-list">
            {dish.steps.map((s, i) => {
              const summary = stepSummary(s)
              const isOpen = openStep === s.id
              return (
                <li key={s.id} className={`step-row${isOpen ? ' open' : ''}${s.done_at ? ' done' : ''}`}>
                  <button type="button" className="step-line" aria-expanded={isOpen} onClick={() => setOpenStep(isOpen ? null : s.id)}>
                    <span className="step-num">{i + 1}</span>
                    <span className="what">{s.name}{s.pinned_start && <span className="tag pin">fixed time</span>}{s.day_before && <span className="tag">done ahead</span>}</span>
                    <span className={`chip ${summary.chip}`}>{summary.text}</span>
                  </button>
                  {isOpen && <FineTune step={s} edit={actions.step} remove={actions.removeStep} skills={skills}
                    appliances={appliances} chefs={chefs} onClose={() => setOpenStep(null)} />}
                </li>
              )
            })}
          </ol>
          <span className="muted small">Tap a step to change how long it takes, who does it or when. <button type="button" className="link" onClick={() => actions.addStep(dish.id, { name: 'New step', duration: 10 })}>+ Add a step</button></span>
        </>
      )}
    </div>
  )
}

// Courses: serving times for food eaten in stages (starter, main, dessert; or waves of food at a party).
function Courses({ meal, actions }) {
  const courses = meal.courses || []
  function addCourse() {
    const last = courses.length ? new Date(courses[courses.length - 1].serve_at) : new Date(meal.serve_at)
    const when = courses.length ? new Date(last.getTime() + 45 * 60000) : last
    const used = new Set(courses.map((c) => c.name.toLowerCase()))
    const name = ['Starter', 'Main', 'Dessert'].find((n) => !used.has(n.toLowerCase())) || `Course ${courses.length + 1}`
    actions.addCourse({ name, serve_at: toLocalInput(when.toISOString()) })
  }
  return (
    <section className="card courses">
      <div className="phase-head">
        <h3 style={{ margin: 0 }}>Courses</h3>
        <button type="button" className="link" onClick={addCourse}>+ Add a course</button>
      </div>
      {courses.length === 0 ? (
        <p className="muted small" style={{ margin: '6px 0 0' }}>Everything is served together. Add courses for a starter, main and dessert, or for food brought out in waves.</p>
      ) : courses.map((c) => (
        <div className="course-row" key={c.id}>
          <Field label="Course" value={c.name} onSave={(v) => actions.course(c.id, { name: v })} />
          <Field label="Served at" type="datetime-local" value={toLocalInput(c.serve_at)} onSave={(v) => actions.course(c.id, { serve_at: v })} />
          <button type="button" className="link" style={{ color: 'var(--muted)' }} aria-label={`Remove ${c.name}`} onClick={() => actions.removeCourse(c.id)}>Remove</button>
        </div>
      ))}
    </section>
  )
}

export default function MealEditor({ meal, actions }) {
  const { skills, household } = useHousehold()
  const categoryNames = useCategoryNames()
  const appliances = household ? household.appliances : []
  const chefs = meal.chefs.map((c) => ({ id: c.chef, name: c.name }))
  const [dishes, setDishes] = useState([])
  const [templates, setTemplates] = useState([])
  const [choice, setChoice] = useState('')
  useEffect(() => {
    get('dishes').then(setDishes)
    get('templates').then(setTemplates)
  }, [])
  const groups = {}
  for (const d of dishes) (groups[d.category] = groups[d.category] || []).push(d)
  const kitchen = appliances.map((a) => (a.kind === 'oven' ? `${a.name} (${a.capacity} shelves)` : a.kind === 'hob' ? `${a.count}-ring hob` : a.name.toLowerCase())).join(', ')

  return (
    <div className="editor">
      <section className="card meal-fields">
        <Field label="Name" value={meal.name} onSave={(v) => actions.meal({ name: v })} />
        <Field label="On the table at" type="datetime-local" value={toLocalInput(meal.serve_at)} onSave={(v) => actions.meal({ serve_at: v })} />
        <div className="field">People eating
          <div className="stepper" role="group" aria-label="People eating">
            <button type="button" aria-label="One fewer" disabled={meal.guests <= 1} onClick={() => actions.meal({ guests: meal.guests - 1 })}>–</button>
            <strong>{meal.guests}</strong>
            <button type="button" aria-label="One more" onClick={() => actions.meal({ guests: meal.guests + 1 })}>+</button>
          </div>
          <span className="muted small" style={{ fontWeight: 400 }}>Amounts change to match</span>
        </div>
      </section>
      <section className="card"><WhoIsCooking meal={meal} actions={actions} /></section>
      <Courses meal={meal} actions={actions} />
      <section className="editor">
        <div className="phase-head">
          <h2 style={{ margin: 0 }}>On the menu</h2>
          {kitchen && <span className="muted small">Using {kitchen} · <a href="/kitchen">change</a></span>}
        </div>
        {templates.length > 0 && meal.dishes.length === 0 && (
          <div className="templates">
            <span className="muted">Start from:</span>
            {templates.map((t) => <button key={t.id} type="button" className="pill" title={t.description} onClick={() => actions.applyTemplate(t.id)}>{t.name}</button>)}
          </div>
        )}
        {meal.dishes.map((d) => <DishCard key={d.id} dish={d} actions={actions} skills={skills} appliances={appliances} chefs={chefs} courses={meal.courses || []} />)}
        <form className="add-dish" onSubmit={(e) => { e.preventDefault(); if (choice) actions.addDish(Number(choice)); setChoice('') }}>
          <select value={choice} onChange={(e) => setChoice(e.target.value)} aria-label="Dish to add">
            <option value="">Add a dish…</option>
            {Object.entries(groups).map(([cat, list]) => (
              <optgroup key={cat} label={categoryNames[cat] || cat}>
                {list.map((d) => <option key={d.id} value={d.id}>{d.name}{d.standard ? '' : ' (yours)'}</option>)}
              </optgroup>
            ))}
          </select>
          <button type="submit" className="primary" disabled={!choice}>Add</button>
        </form>
        {templates.length > 0 && meal.dishes.length > 0 && (
          <div className="templates">
            <span className="muted small">Or add a whole meal:</span>
            {templates.map((t) => <button key={t.id} type="button" className="pill small" title={t.description} onClick={() => actions.applyTemplate(t.id)}>{t.name}</button>)}
          </div>
        )}
      </section>
    </div>
  )
}
