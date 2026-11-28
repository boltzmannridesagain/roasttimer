import { clockAt } from '../lib/time.js'

// The meal step a plan task came from (a batch's id is "<step>~<n>").
export const taskStep = (t) => String(t.meal_step || t.step).split('~')[0]

// Every step in time order, with Start, Done and Undo. `only` limits it to some meal steps (a cook's own jobs on
// their phone); `whoTicked(stepId)` names the cook who ticked a step from their own link, for the host.
// `onPass(stepId)`, on a cook's phone, adds "Can't do it" to jobs not yet done (docs/COOKS_PLAN.md, part 4).
export default function StepChecklist({ plan, nowMin, progress, only = null, whoTicked = null, onPass = null }) {
  const tasks = plan.tasks.filter((t) => !only || only.has(taskStep(t)))
  if (!tasks.length) return <p className="muted">No jobs.</p>
  return (
    <ol className="checklist">
      {tasks.map((t) => {
        const overdue = !t.done && !t.under_way && t.start < nowMin - 2
        const who = whoTicked && whoTicked(taskStep(t))
        return (
          <li key={t.step} className={[t.done ? 'done' : '', t.under_way ? 'under-way' : '', overdue ? 'overdue' : ''].join(' ')}>
            <time>{clockAt(plan.serve_at, t.start)}</time>
            <div className="what"><strong>{t.name}</strong> <span className="muted">· {t.dish_name}</span>
              {t.under_way && <span className="tag">under way</span>}
              {overdue && <span className="tag warn">should have started</span>}
              {who && <span className="muted small"> · ticked by {who}</span>}
            </div>
            <div className="buttons">
              {t.done ? (
                <button className="link small" onClick={() => progress(taskStep(t), 'not_started')}>Undo</button>
              ) : (
                <>
                  {!t.under_way && <button className="small" onClick={() => progress(taskStep(t), 'started')}>Start</button>}
                  <button className="small primary" onClick={() => progress(taskStep(t), 'done')}>Done</button>
                  {onPass && <button className="link small" onClick={() => onPass(taskStep(t), t.name)}>Can't do it</button>}
                </>
              )}
            </div>
          </li>
        )
      })}
    </ol>
  )
}
