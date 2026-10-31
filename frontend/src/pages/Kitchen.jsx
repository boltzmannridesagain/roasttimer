import { useState } from 'react'
import { del, patch, post } from '../lib/api.js'
import { useHousehold } from '../lib/household.jsx'
import { Field } from '../components/Field.jsx'

const KIND_LABEL = { oven: 'Oven', hob: 'Hob', microwave: 'Microwave', other: 'Other' }

function ApplianceRow({ appliance, save, remove }) {
  const set = (field) => (value) => save(appliance.id, { [field]: value })
  return (
    <div className="appliance card">
      <div className="appliance-head">
        <span className="kind-dot" data-kind={appliance.kind} aria-hidden="true" />
        <Field value={appliance.name} onSave={set('name')} label={`${KIND_LABEL[appliance.kind]} name`} data-bare />
        <span className="muted">{KIND_LABEL[appliance.kind]}</span>
        <button className="icon" aria-label={`Remove ${appliance.name}`} title="Remove" onClick={() => remove(appliance.id)}>×</button>
      </div>
      <div className="appliance-fields">
        {appliance.kind === 'hob' ? (
          <Field type="number" min="1" max="12" label="Rings" value={appliance.count} onSave={set('count')} />
        ) : (
          <Field type="number" min="1" max="6" label="How many" value={appliance.count} onSave={set('count')} />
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
      <p className="lede">What you cook with. Plans never ask for more than this: one pan per hob ring, only as many trays as each oven has shelves, and dishes only share an oven when they like the same temperature.</p>
      {error && <p className="error" role="alert">{error}</p>}
      {household.appliances.map((a) => <ApplianceRow key={a.id} appliance={a} save={save} remove={remove} />)}
      <div className="add-row">
        <span className="muted">Add:</span>
        {Object.entries(KIND_LABEL).map(([kind, label]) => (
          <button key={kind} onClick={() => add(kind)}>+ {label}</button>
        ))}
      </div>
    </div>
  )
}
