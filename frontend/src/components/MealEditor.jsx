import { useEffect, useState } from 'react'
import { get } from '../lib/api.js'
import { useHousehold } from '../lib/household.jsx'
import { toLocalInput } from '../lib/time.js'
import { Field, Select } from './Field.jsx'
import WhoIsCooking from './WhoIsCooking.jsx'

const KINDS = [['', 'No appliance'], ['oven', 'Oven'], ['hob', 'Hob'], ['microwave', 'Microwave'], ['other', 'Other']]
export const CATEGORY = { meat: 'Meat', main: 'Mains', potatoes: 'Potatoes and chips', veg: 'Vegetables', yorkshire: 'Yorkshire puddings', sauce: 'Gravy and sauces', side: 'Sides', party: 'Party food and oven snacks' }

function applianceOptions(appliances) {
  const specific = appliances.map((a) => [`id:${a.id}`, `${a.name} only`])
  return [...KINDS, ...specific]
}

function StepRow({ step, edit, remove, skills, appliances, chefs }) {
  const set = (field) => (value) => edit(step.id, { [field]: value })
  const applianceValue = step.pinned_appliance ? `id:${step.pinned_appliance}` : (step.appliance_kind || '')
  function setAppliance(value) {
    if (value && value.startsWith('id:')) edit(step.id, { pinned_appliance: Number(value.slice(3)) })
    else edit(step.id, { appliance_kind: value || '', pinned_appliance: null })
  }
  return (
    <tr className={step.done_at ? 'done' : ''}>
      <td><Field value={step.name} onSave={set('name')} label="Step name" data-bare /></td>
      <td className="num"><Field type="number" min="1" value={step.duration} onSave={set('duration')} label="Minutes" data-bare /></td>
      <td>
        <Select value={step.hands_on} onSave={set('hands_on')} label="Hands-on"
          options={[['all', 'Whole time'], ['ends', 'Start and end']]} />
        {step.hands_on === 'ends' && (
          <span className="ends">
            <Field type="number" min="0" value={step.attend_start} onSave={set('attend_start')} label="Minutes at the start" data-bare />
            <Field type="number" min="0" value={step.attend_end} onSave={set('attend_end')} label="Minutes at the end" data-bare />
          </span>
        )}
      </td>
      <td><Select value={step.skill || ''} onSave={set('skill')} label="Skill"
        options={[['', 'Anyone'], ...skills.map((s) => [s.key, s.name])]} /></td>
      <td><Select value={applianceValue} onSave={setAppliance} label="Appliance" options={applianceOptions(appliances)} /></td>
      <td className="num">
        {step.appliance_kind === 'oven' && (
          <span className="temps">
            <Field type="number" value={step.temp_min} onSave={set('temp_min')} label="Lowest oven temperature" data-bare />–
            <Field type="number" value={step.temp_max} onSave={set('temp_max')} label="Highest oven temperature" data-bare />
          </span>
        )}
      </td>
      <td className="num"><Field type="number" min="0" value={step.hold_after} onSave={set('hold_after')} label="Can wait (minutes)" data-bare /></td>
      <td><Select value={step.pinned_chef ? String(step.pinned_chef) : ''} onSave={(v) => edit(step.id, { pinned_chef: v ? Number(v) : null })}
        label="Who does it" options={[['', 'Whoever is free'], ...chefs.map((c) => [String(c.id), c.name])]} /></td>
      <td>
        <Field type="datetime-local" value={step.pinned_start ? toLocalInput(step.pinned_start) : ''}
          onSave={(v) => edit(step.id, { pinned_start: v || null })} label="Fixed start time" data-bare />
      </td>
      <td><button className="icon" title="Remove step" aria-label={`Remove ${step.name}`} onClick={() => remove(step.id)}>×</button></td>
    </tr>
  )
}

function DishCard({ dish, actions, skills, appliances, chefs }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="dish-card">
      <div className="dish-head">
        <button className="link" onClick={() => setOpen(!open)} aria-expanded={open}>{open ? '▾' : '▸'} {dish.name}</button>
        <label className="qty">
          <Field type="number" min="1" step="any" value={dish.quantity} onSave={(q) => actions.dish(dish.id, { quantity: q })} label={`Quantity of ${dish.name}`} data-bare />
          <span>{dish.unit === 'each' ? 'items' : dish.unit}</span>
        </label>
        {dish.pieces > 1 && <span className="muted">in {dish.pieces} pieces</span>}
        <button className="icon" title="Remove dish" aria-label={`Remove ${dish.name}`} onClick={() => actions.removeDish(dish.id)}>×</button>
      </div>
      {open && (
        <div className="steps-wrap">
          <table className="steps">
            <thead>
              <tr><th>Step</th><th>Minutes</th><th>Hands-on</th><th>Skill</th><th>Appliance</th><th>Oven °C (fan)</th><th>Can wait</th><th>Who</th><th>Fixed start</th><th /></tr>
            </thead>
            <tbody>
              {dish.steps.map((s) => <StepRow key={s.id} step={s} edit={actions.step} remove={actions.removeStep} skills={skills} appliances={appliances} chefs={chefs} />)}
            </tbody>
          </table>
          <button className="link" onClick={() => actions.addStep(dish.id, { name: 'New step', duration: 10 })}>+ Add a step</button>
        </div>
      )}
    </div>
  )
}

export default function MealEditor({ meal, actions }) {
  const { skills, household } = useHousehold()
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

  return (
    <div className="editor">
      <section className="meal-fields">
        <Field label="Name" value={meal.name} onSave={(v) => actions.meal({ name: v })} />
        <Field label="Serve at" type="datetime-local" value={toLocalInput(meal.serve_at)} onSave={(v) => actions.meal({ serve_at: v })} />
        <Field label="People" type="number" min="1" max="50" value={meal.guests} onSave={(v) => actions.meal({ guests: v })} />
      </section>
      <WhoIsCooking meal={meal} actions={actions} />
      <section>
        <h3>Dishes</h3>
        {templates.length > 0 && (
          <div className="templates">
            <span className="muted">Start from:</span>
            {templates.map((t) => (
              <button key={t.id} title={t.description} onClick={() => actions.applyTemplate(t.id)}>{t.name}</button>
            ))}
          </div>
        )}
        {meal.dishes.map((d) => <DishCard key={d.id} dish={d} actions={actions} skills={skills} appliances={appliances} chefs={chefs} />)}
        <form className="add-dish" onSubmit={(e) => { e.preventDefault(); if (choice) actions.addDish(Number(choice)); setChoice('') }}>
          <select value={choice} onChange={(e) => setChoice(e.target.value)} aria-label="Dish to add">
            <option value="">Add a dish…</option>
            {Object.entries(groups).map(([cat, list]) => (
              <optgroup key={cat} label={CATEGORY[cat] || cat}>
                {list.map((d) => <option key={d.id} value={d.id}>{d.name}{d.standard ? '' : ' (yours)'}</option>)}
              </optgroup>
            ))}
          </select>
          <button type="submit" disabled={!choice}>Add</button>
        </form>
      </section>
    </div>
  )
}

