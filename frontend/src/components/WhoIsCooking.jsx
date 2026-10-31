import { useHousehold } from '../lib/household.jsx'
import { toLocalInput } from '../lib/time.js'

// Which of the household's chefs are cooking this meal, and when each is free.
const hhmm = (iso) => (iso ? toLocalInput(iso).slice(11) : '')

function Windows({ entry, save }) {
  const windows = entry.windows.length ? entry.windows : []
  const update = (i, field, value) => {
    const next = windows.map((w, k) => (k === i ? { from: hhmm(w.from) || null, to: hhmm(w.to) || null, [field]: value || null } : { from: hhmm(w.from) || null, to: hhmm(w.to) || null }))
    save(next)
  }
  return (
    <div className="windows">
      {windows.length === 0 && <span className="muted">Free the whole time</span>}
      {windows.map((w, i) => (
        <span key={i} className="window">
          from <input type="time" value={hhmm(w.from)} aria-label={`${entry.name} free from`} onChange={(e) => update(i, 'from', e.target.value)} />
          to <input type="time" value={hhmm(w.to)} aria-label={`${entry.name} free until`} onChange={(e) => update(i, 'to', e.target.value)} />
          <button className="icon" aria-label="Remove this free time" onClick={() => save(windows.filter((_, k) => k !== i).map((x) => ({ from: hhmm(x.from) || null, to: hhmm(x.to) || null })))}>×</button>
        </span>
      ))}
      <button className="link" onClick={() => save([...windows.map((x) => ({ from: hhmm(x.from) || null, to: hhmm(x.to) || null })), { from: '17:00', to: null }])}>+ Only free at certain times</button>
    </div>
  )
}

export default function WhoIsCooking({ meal, actions }) {
  const { household } = useHousehold()
  if (!household) return null
  const cooking = Object.fromEntries(meal.chefs.map((c) => [c.chef, c]))
  return (
    <section>
      <h3 style={{ marginTop: 0 }}>Who's cooking</h3>
      {household.chefs.map((chef) => {
        const entry = cooking[chef.id]
        return (
          <div key={chef.id} className="cook-row">
            <label>
              <input type="checkbox" checked={!!entry}
                onChange={(e) => (e.target.checked ? actions.setChef(chef.id, []) : actions.removeChef(chef.id))} />
              {' '}{chef.name}
            </label>
            {entry && <Windows entry={entry} save={(windows) => actions.setChef(chef.id, windows)} />}
          </div>
        )
      })}
      {household.chefs.length === 0 && <p className="muted">Nobody yet: add people in Who cooks.</p>}
    </section>
  )
}
