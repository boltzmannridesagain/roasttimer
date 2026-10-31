import { clockAt } from '../lib/time.js'

const PART = { start: 'start', finish: 'finish', check: 'check' }

// Each chef's own list: what they do and when. `only` shows one chef; with `nowMin`, jobs already over are greyed.
export default function ChefLists({ plan, only = null, nowMin = null, title = null }) {
  if (!plan || !plan.chefs || !plan.chefs.length) return null
  const chefs = plan.chefs.filter((c) => only === null || String(c.id) === String(only))
  return (
    <div className="chef-lists">
      {chefs.map((chef) => (
        <section key={chef.id} className="card">
          <h3>{title || chef.name} <span className="muted">· {chef.minutes} min hands-on</span></h3>
          {chef.items.length === 0 ? <p className="muted">Nothing to do.</p> : (
            <ol className="timeline compact">
              {chef.items.map((item, i) => (
                <li key={i} className={nowMin !== null && item.end <= nowMin ? 'past' : undefined}>
                  <time>{clockAt(plan.serve_at, item.start)}</time>
                  <div>{item.name}{PART[item.part] ? <span className="muted"> ({PART[item.part]})</span> : null}
                    <span className="muted small"> · {item.dish_name}</span>
                    {item.unskilled && <span className="tag warn">not ticked for this</span>}</div>
                </li>
              ))}
            </ol>
          )}
        </section>
      ))}
    </div>
  )
}
