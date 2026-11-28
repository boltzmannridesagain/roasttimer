import { clockAt } from '../lib/time.js'
import { HEADS_UP, chefStatus, until } from '../lib/live.js'

const PART = { start: 'start', finish: 'finish', check: 'check' }
const mealStep = (id) => String(id).split('~')[0] // A batch's id is "<step>~<n>".
const label = (i) => `${i.name}${PART[i.part] ? ` (${PART[i.part]})` : ''}`

// One cook's card on cooking day: what they're doing now, the next job in a big card (highlighted from a few
// minutes before, with Done when the person can tick it off), then what comes after.
// How to do a job, and the dish's safety check when it's the dish's last cooking step (docs/COOKS_PLAN.md, part 5).
function Note({ notes, step }) {
  const n = notes && notes[mealStep(step)]
  if (!n) return null
  return (
    <>
      {n.how && <span className="how">{n.how}</span>}
      {n.check && <span className="check">Check: {n.check}</span>}
    </>
  )
}

export default function ChefNowNext({ plan, chefId, nowMin, onDone, notes = null }) {
  const s = chefStatus(plan, chefId, nowMin)
  if (!s) return null
  const soon = s.next && s.next.start - nowMin <= HEADS_UP
  return (
    <section className="card chef-live">
      <h3>{s.name}</h3>
      {s.now.length > 0 && (
        <div className="now">
          <span className="label">Doing now</span>
          {s.now.map((i, k) => (
            <div key={k} className="now-job"><span><strong>{label(i)}</strong> <span className="muted">· {i.dish_name} · until {clockAt(plan.serve_at, i.end)}</span>
              <Note notes={notes} step={i.step} /></span>
              {onDone && <button type="button" className="small" aria-label={`Done: ${i.name}`} onClick={() => onDone(mealStep(i.step))}>Done</button>}
            </div>
          ))}
        </div>
      )}
      {s.next ? (
        <div className={`next${soon ? ' soon' : ''}`}>
          <span className="label">Next {until(s.next.start - nowMin)}</span>
          <strong className="big">{clockAt(plan.serve_at, s.next.start)} {label(s.next)}</strong>
          <span className="muted">{s.next.dish_name}</span>
          <Note notes={notes} step={s.next.step} />
          {onDone && <button type="button" className="dark big" onClick={() => onDone(mealStep(s.next.step))}>Done</button>}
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
