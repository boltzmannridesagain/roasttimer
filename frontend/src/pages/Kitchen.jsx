import { useState } from 'react'
import { del, patch, post } from '../lib/api.js'
import { useHousehold } from '../lib/household.jsx'
import { Field } from '../components/Field.jsx'
import { KINDS, kindGroup, kindName } from '../lib/kinds.js'

const ADD_FIRST = ['oven', 'hob', 'grill', 'microwave', 'air_fryer']

function ApplianceRow({ appliance, save, remove }) {
  const set = (field) => (value) => save(appliance.id, { [field]: value })
  const holds = (KINDS[appliance.kind] || {}).holds
  return (
    <div className="appliance card">
      <div className="appliance-head">
        <span className="kind-dot" data-kind={kindGroup(appliance.kind)} aria-hidden="true" />
        <Field value={appliance.name} onSave={set('name')} label={`${kindName(appliance.kind)} name`} data-bare />
        <span className="muted">{kindName(appliance.kind)}</span>
        <button className="icon" aria-label={`Remove ${appliance.name}`} title="Remove" onClick={() => remove(appliance.id)}>×</button>
      </div>
      <div className="appliance-fields">
        {appliance.kind === 'hob' ? (
          <Field type="number" min="1" max="12" label="Rings" value={appliance.count} onSave={set('count')} />
        ) : (
          <Field type="number" min="1" max="6" label="How many" value={appliance.count} onSave={set('count')} />
        )}
        {holds && appliance.kind !== 'oven' && (
          <Field type="number" min="1" max="20" label={`How many ${holds} at once`} value={appliance.capacity} onSave={set('capacity')} />
        )}
        {appliance.kind === 'air_fryer' && (
          <Field type="number" min="100" max="250" label="Hottest it goes (°C)" value={appliance.max_temp} onSave={set('max_temp')} />
        )}
        {appliance.kind === 'oven' && (
          <>
            <Field type="number" min="1" max="10" label="Shelves (trays at once)" value={appliance.capacity} onSave={set('capacity')} />
            <label className="field">Type
              <select value={appliance.is_fan ? 'fan' : 'conventional'} onChange={(e) => save(appliance.id, { is_fan: e.target.value === 'fan' })}>
                <option value="fan">Fan oven</option>
                <option value="conventional">Conventional</option>
              </select>
            </label>
            <Field type="number" min="100" max="350" label="Hottest it goes (°C)" value={appliance.max_temp} onSave={set('max_temp')} />
          </>
        )}
      </div>
    </div>
  )
}

export default function Kitchen() {
  const { household, reload } = useHousehold()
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
  const save = (id, data) => run(() => patch(`appliances/${id}`, data))
  const remove = (id) => run(() => del(`appliances/${id}`))
  const add = (kind) => run(() => post('appliances', { kind }))

  return (
    <div className="page narrow">
      <h1>My kitchen</h1>
      <p className="lede">What you cook with. Plans never ask for more than this: one pan per hob ring, only as many trays as each oven has shelves (or baskets in an air fryer), and dishes only share an oven when they like the same temperature.</p>
      {error && <p className="error" role="alert">{error}</p>}
      {household.appliances.map((a) => <ApplianceRow key={a.id} appliance={a} save={save} remove={remove} />)}
      <div className="add-row">
        <span className="muted">Add:</span>
        {ADD_FIRST.map((kind) => <button key={kind} onClick={() => add(kind)}>+ {kindName(kind)}</button>)}
        <select value="" aria-label="Add something else" onChange={(e) => e.target.value && add(e.target.value)}>
          <option value="">+ Something else…</option>
          {Object.keys(KINDS).filter((k) => !ADD_FIRST.includes(k)).map((k) => <option key={k} value={k}>{kindName(k)}</option>)}
        </select>
      </div>
      <p className="muted small">Cooked food can wait longer before serving in a warming drawer or hot cupboard, or in an oven turned down low when it's free; plans do this when it helps. Hot food is never planned to sit out for more than two hours.</p>
    </div>
  )
}
