import { useState } from 'react'
import { del, patch, post } from '../lib/api.js'
import { useHousehold } from '../lib/household.jsx'
import { Field } from '../components/Field.jsx'

function ChefCard({ chef, skills, save, remove }) {
  function toggle(key) {
    const next = chef.skills.includes(key) ? chef.skills.filter((k) => k !== key) : [...chef.skills, key]
    save(chef.id, { skills: next })
  }
  return (
    <div className="card chef-card">
      <div className="appliance-head">
        <Field value={chef.name} onSave={(v) => save(chef.id, { name: v })} label="Chef's name" data-bare />
        <button className="icon" aria-label={`Remove ${chef.name}`} title="Remove" onClick={() => remove(chef.id)}>×</button>
      </div>
      <fieldset className="skills">
        <legend className="muted">Can and will do</legend>
        {skills.map((s) => (
          <label key={s.key} title={s.description}>
            <input type="checkbox" checked={chef.skills.includes(s.key)} onChange={() => toggle(s.key)} /> {s.name}
          </label>
        ))}
      </fieldset>
      <Field label="Notes" value={chef.notes} onSave={(v) => save(chef.id, { notes: v })} placeholder="e.g. hates peeling sprouts" />
    </div>
  )
}

export default function Chefs() {
  const { household, skills, reload } = useHousehold()
  const [name, setName] = useState('')
  const [error, setError] = useState(null)
  if (!household) return <div className="page"><p className="muted">Loading…</p></div>

  async function run(request) {
    setError(null)
    try {
      await request()
      await reload()
    } catch (e) {
      setError(e.message)
    }
  }
  const save = (id, data) => run(() => patch(`chefs/${id}`, data))
  const remove = (id) => run(() => del(`chefs/${id}`))

  return (
    <div className="page narrow">
      <h1>Chefs</h1>
      <p className="muted">Everyone who might cook, and what each of them can and will do. Each meal says who's cooking it and when they're free (in Edit meal).</p>
      {error && <p className="error" role="alert">{error}</p>}
      {household.chefs.map((c) => <ChefCard key={c.id} chef={c} skills={skills} save={save} remove={remove} />)}
      <form className="add-row" onSubmit={(e) => { e.preventDefault(); if (name.trim()) run(() => post('chefs', { name })).then(() => setName('')) }}>
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Name" aria-label="New chef's name" />
        <button type="submit" disabled={!name.trim()}>+ Add chef</button>
      </form>
    </div>
  )
}
