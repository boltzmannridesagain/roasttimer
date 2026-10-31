import { clockAt } from '../lib/time.js'

const PART = { start: 'start', finish: 'finish', check: 'check' }

// Each chef's own list: what they do and when.
export default function ChefLists({ plan }) {
  if (!plan || !plan.chefs || !plan.chefs.length) return null
  return (
    <div className="chef-lists">
      {plan.chefs.map((chef) => (
        <section key={chef.id} className="card">
          <h3>{chef.name} <span className="muted">· {chef.minutes} min hands-on</span></h3>
          {chef.items.length === 0 ? <p className="muted">Nothing to do.</p> : (
            <ol className="timeline compact">
              {chef.items.map((item, i) => (
                <li key={i}>
                  <time>{clockAt(plan.serve_at, item.start)}</time>
                  <div>{item.name}{PART[item.part] ? <span className="muted"> ({PART[item.part]})</span> : null}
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
