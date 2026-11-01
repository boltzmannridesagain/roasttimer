import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { del, get, patch, post } from '../lib/api.js'
import { useHousehold } from '../lib/household.jsx'
import { Field, Select } from '../components/Field.jsx'
import { COOKING_KINDS, kindName } from '../lib/kinds.js'

const KINDS = [['', 'No appliance'], ...COOKING_KINDS.map((k) => [k, kindName(k)])]
const SCALES = [['kg', 'per kg'], ['item', 'per item'], ['piece_kg', 'per kg of one piece']]
const UNITS = [['g', 'grams'], ['ml', 'ml'], ['each', 'items']]

function ReadOnlyStep({ step }) {
  const extra = step.duration_per ? ` + ${step.duration_per} min ${SCALES.find((s) => s[0] === step.duration_scale)[1]}` : ''
  return (
    <li>
      <strong>{step.name}</strong> <span className="muted">· {step.duration} min{extra}</span>
      {step.appliance_kind && <span className="tag">{step.appliance_kind}{step.temp_min ? ` ${step.temp_min}–${step.temp_max}°C` : ''}</span>}
      {step.hold_after > 0 && <span className="tag">can wait {step.hold_after} min</span>}
      {step.instructions && <div className="muted">{step.instructions}</div>}
    </li>
  )
}

function StepEditor({ step, save, remove, skills }) {
  const set = (field) => (value) => save(step.id, { [field]: value })
  return (
    <tr>
      <td><Field value={step.name} onSave={set('name')} label="Step name" data-bare /></td>
      <td className="num"><Field type="number" min="0" value={step.duration} onSave={set('duration')} label="Base minutes" data-bare /></td>
      <td className="num">
        <Field type="number" min="0" step="any" value={step.duration_per} onSave={set('duration_per')} label="Extra minutes" data-bare />
        <Select value={step.duration_scale} onSave={set('duration_scale')} label="Extra minutes per" options={SCALES} />
      </td>
      <td>
        <Select value={step.hands_on} onSave={set('hands_on')} label="Hands-on" options={[['all', 'Whole time'], ['ends', 'Start and end']]} />
        {step.hands_on === 'ends' && (
          <span className="ends">
            <Field type="number" min="0" value={step.attend_start} onSave={set('attend_start')} label="Minutes at the start" data-bare />
            <Field type="number" min="0" value={step.attend_end} onSave={set('attend_end')} label="Minutes at the end" data-bare />
          </span>
        )}
      </td>
      <td><Select value={step.skill || ''} onSave={set('skill')} label="Skill" options={[['', 'Anyone'], ...skills.map((s) => [s.key, s.name])]} /></td>
      <td><Select value={step.appliance_kind || ''} onSave={(v) => save(step.id, { appliance_kind: v || '' })} label="Appliance" options={KINDS} /></td>
      <td className="num">
        {step.appliance_kind === 'oven' && (
          <span className="temps">
            <Field type="number" value={step.temp_min} onSave={set('temp_min')} label="Lowest oven temperature" data-bare />–
            <Field type="number" value={step.temp_max} onSave={set('temp_max')} label="Highest oven temperature" data-bare />
          </span>
        )}
      </td>
      <td className="num"><Field type="number" min="0" value={step.hold_after} onSave={set('hold_after')} label="Can wait (minutes)" data-bare /></td>
      <td><button className="icon" aria-label={`Remove ${step.name}`} onClick={() => remove(step.id)}>×</button></td>
    </tr>
  )
}

function Ingredients({ dish, save }) {
  const [rows, setRows] = useState(dish.ingredients)
  useEffect(() => setRows(dish.ingredients), [dish.ingredients])
  const update = (i, field, value) => setRows(rows.map((r, k) => (k === i ? { ...r, [field]: value } : r)))
  const unitLabel = dish.unit === 'each' ? 'item' : dish.unit
  return (
    <section>
      <h3>Shopping list ingredients</h3>
      <p className="muted">Amounts are per {unitLabel} of the dish, so they scale with the quantity.</p>
      <table className="steps">
        <thead><tr><th>Ingredient</th><th>Amount per {unitLabel}</th><th>Unit</th><th /></tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              <td><input value={r.name} aria-label="Ingredient" onChange={(e) => update(i, 'name', e.target.value)} /></td>
              <td><input type="number" step="any" value={r.amount} aria-label="Amount" onChange={(e) => update(i, 'amount', e.target.value)} /></td>
              <td><input value={r.unit} aria-label="Unit" placeholder="g, ml or blank" onChange={(e) => update(i, 'unit', e.target.value)} /></td>
              <td><button className="icon" aria-label={`Remove ${r.name}`} onClick={() => setRows(rows.filter((_, k) => k !== i))}>×</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="add-row">
        <button className="link" onClick={() => setRows([...rows, { name: '', amount: 1, unit: dish.unit === 'each' ? '' : dish.unit, round_to: 1 }])}>+ Add an ingredient</button>
        <button onClick={() => save(rows.filter((r) => r.name.trim()))}>Save ingredients</button>
      </div>
    </section>
  )
}

// How to tell it's safely cooked, and where the times come from. Dishes without sources say so plainly.
export function SafetyAndSources({ dish }) {
  const sources = dish.sources || []
  return (
    <section className="dish-sources">
      {dish.safety && (
        <p className="safety"><strong>Is it cooked?</strong> {dish.safety}</p>
      )}
      <h3>Where the times come from</h3>
      {sources.length ? (
        <ul>
          {sources.map((s) => (
            <li key={s.url}>
              <a href={s.url} target="_blank" rel="noreferrer">{s.name}</a>
              {s.note && <span className="muted small"> · {s.note}</span>}
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted small">{dish.added_by_chat
          ? 'Estimated by the chat from typical cooking times: check the packet or recipe.'
          : 'Typical home-cooking or packet times, not from a published guide. Check the packet where there is one.'}</p>
      )}
    </section>
  )
}

export default function DishPage() {
  const { dishId } = useParams()
  const { skills, categories } = useHousehold()
  const [dish, setDish] = useState(null)
  const [error, setError] = useState(null)
  const navigate = useNavigate()
  useEffect(() => { get(`dishes/${dishId}`).then(setDish).catch((e) => setError(e.message)) }, [dishId])
  if (!dish) return <div className="page">{error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>}</div>

  async function run(request) {
    setError(null)
    try {
      const updated = await request()
      if (updated) setDish(updated)
    } catch (e) {
      setError(e.message)
    }
  }
  const saveDish = (data) => run(() => patch(`dishes/${dish.id}`, data))
  const saveStep = (id, data) => run(() => patch(`dish-steps/${id}`, data))
  const removeStep = (id) => run(() => del(`dish-steps/${id}`))
  async function copy() {
    try {
      const mine = await post(`dishes/${dish.id}/copy`)
      navigate(`/recipes/${mine.id}`)
    } catch (e) {
      setError(e.message)
    }
  }
  async function remove() {
    if (!window.confirm(`Delete ${dish.name}? Meals that use it keep their copy.`)) return
    await del(`dishes/${dish.id}`)
    navigate('/recipes')
  }

  return (
    <div className="page">
      <p><Link to="/recipes">← Recipes</Link></p>
      {error && <p className="error" role="alert">{error}</p>}
      {dish.standard ? (
        <>
          <div className="meal-head">
            <div>
              <h1>{dish.name}</h1>
              <p className="muted">{dish.description}</p>
            </div>
            <button className="primary" onClick={copy}>Make my own version</button>
          </div>
          <p>{dish.per_person} {dish.unit === 'each' ? '' : dish.unit} per person{dish.max_piece ? `; pieces up to ${dish.max_piece / 1000} kg` : ''}. {dish.tips}</p>
          <h3>Steps</h3>
          <ol className="dish-steps">{dish.steps.map((s) => <ReadOnlyStep key={s.id} step={s} />)}</ol>
          <h3>For the shopping list</h3>
          <ul>{dish.ingredients.map((i) => <li key={i.id}>{i.name}</li>)}</ul>
          <SafetyAndSources dish={dish} />
        </>
      ) : (
        <>
          <div className="meal-head">
            <h1>{dish.name}</h1>
            <button onClick={remove}>Delete dish</button>
          </div>
          {dish.added_by_chat && <p className="problem kind-wait">The chat added this dish, so its times are estimates. Check them against the packet or recipe and correct anything below.</p>}
          <section className="meal-fields">
            <Field label="Name" value={dish.name} onSave={(v) => saveDish({ name: v })} />
            <label className="field">Category
              <select value={dish.category} onChange={(e) => saveDish({ category: e.target.value })}>
                {categories.map((c) => <option key={c.key} value={c.key}>{c.name}</option>)}
              </select>
            </label>
            <label className="field">Measured in
              <select value={dish.unit} onChange={(e) => saveDish({ unit: e.target.value })}>
                {UNITS.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </label>
            <Field label="Per person" type="number" step="any" value={dish.per_person} onSave={(v) => saveDish({ per_person: v })} />
            <Field label="Round up to" type="number" step="any" value={dish.round_to} onSave={(v) => saveDish({ round_to: v })} />
            {dish.unit === 'g' && <Field label="Biggest piece (g)" type="number" value={dish.max_piece} onSave={(v) => saveDish({ max_piece: v })} />}
          </section>
          <Field label="Description" value={dish.description} onSave={(v) => saveDish({ description: v })} />
          <h3>Steps</h3>
          <div className="steps-wrap">
            <table className="steps">
              <thead><tr><th>Step</th><th>Minutes</th><th>Plus</th><th>Hands-on</th><th>Skill</th><th>Appliance</th><th>Oven °C (fan)</th><th>Can wait</th><th /></tr></thead>
              <tbody>{dish.steps.map((s) => <StepEditor key={s.id} step={s} save={saveStep} remove={removeStep} skills={skills} />)}</tbody>
            </table>
          </div>
          <button className="link" onClick={() => run(() => post(`dishes/${dish.id}/steps`, { name: 'New step', duration: 10 }))}>+ Add a step</button>
          <Ingredients dish={dish} save={(ingredients) => saveDish({ ingredients })} />
        </>
      )}
      {!dish.standard && <SafetyAndSources dish={dish} />}
    </div>
  )
}
