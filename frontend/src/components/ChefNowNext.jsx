import { clockAt } from '../lib/time.js'
import { HEADS_UP, chefStatus, until } from '../lib/live.js'

const PART = { start: 'start', finish: 'finish', check: 'check' }
const label = (i) => `${i.name}${PART[i.part] ? ` (${PART[i.part]})` : ''}`

// One chef's card on cooking day: doing now, up next (highlighted shortly before), then later.
export default function ChefNowNext({ plan, chefId, nowMin }) {
  const s = chefStatus(plan, chefId, nowMin)
  if (!s) return null
  const soon = s.next && s.next.start - nowMin <= HEADS_UP
  return (
    <section className="card chef-live">
      <h3>{s.name}</h3>
      {s.now.length > 0 && (
        <div className="now">
          <span className="label">Now</span>
          {s.now.map((i, k) => <div key={k}><strong>{label(i)}</strong> <span className="muted">· {i.dish_name} · until {clockAt(plan.serve_at, i.end)}</span></div>)}
        </div>
      )}
      {s.next ? (
        <div className={`next${soon ? ' soon' : ''}`}>
          <span className="label">Next {until(s.next.start - nowMin)}</span>
          <div><strong>{clockAt(plan.serve_at, s.next.start)} {label(s.next)}</strong> <span className="muted">· {s.next.dish_name}</span></div>
        </div>
      ) : s.now.length === 0 && <p className="muted">Nothing more to do.</p>}
      {s.later.length > 0 && (
        <ol className="timeline compact">
          {s.later.map((i, k) => <li key={k}><time>{clockAt(plan.serve_at, i.start)}</time><div>{label(i)}</div></li>)}
        </ol>
      )}
    </section>
  )
}
