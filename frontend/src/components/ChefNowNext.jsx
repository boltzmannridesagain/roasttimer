import { clockAt } from '../lib/time.js'
import { HEADS_UP, chefStatus, until } from '../lib/live.js'

const PART = { start: 'start', finish: 'finish', check: 'check' }
const label = (i) => `${i.name}${PART[i.part] ? ` (${PART[i.part]})` : ''}`

// One cook's card on cooking day: what they're doing now, the next job in a big card (highlighted from a few
// minutes before, with Done when the person can tick it off), then what comes after.
export default function ChefNowNext({ plan, chefId, nowMin, onDone }) {
  const s = chefStatus(plan, chefId, nowMin)
  if (!s) return null
  const soon = s.next && s.next.start - nowMin <= HEADS_UP
  return (
    <section className="card chef-live">
      <h3>{s.name}</h3>
      {s.now.length > 0 && (
        <div className="now">
          <span className="label">Doing now</span>
          {s.now.map((i, k) => <div key={k}><strong>{label(i)}</strong> <span className="muted">· {i.dish_name} · until {clockAt(plan.serve_at, i.end)}</span></div>)}
        </div>
      )}
      {s.next ? (
        <div className={`next${soon ? ' soon' : ''}`}>
          <span className="label">Next {until(s.next.start - nowMin)}</span>
          <strong className="big">{clockAt(plan.serve_at, s.next.start)} {label(s.next)}</strong>
          <span className="muted">{s.next.dish_name}</span>
          {onDone && <button type="button" className="dark big" onClick={() => onDone(s.next.step)}>Done</button>}
        </div>
      ) : s.now.length === 0 && <p className="muted">Nothing more to do.</p>}
      {s.later.length > 0 && (
        <div>
          <span className="label">After that</span>
          <ol className="timeline compact">
            {s.later.map((i, k) => <li key={k}><time>{clockAt(plan.serve_at, i.start)}</time><div>{label(i)}</div></li>)}
          </ol>
        </div>
      )}
    </section>
  )
}
