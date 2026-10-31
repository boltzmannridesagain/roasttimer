import { useState } from 'react'
import { clockAt, duration, toLocalInput } from '../lib/time.js'

// The plan as a list in time order: what to do when. Each step can be moved to a time of your choosing
// (the plan then keeps it there), or let go again.

// Steps and oven reminders ("turn the oven up to 220°C") merged in time order.
export function timelineItems(plan) {
  const items = plan.tasks.map((t) => ({ type: 'task', at: t.start, task: t }))
  for (const [i, r] of (plan.reminders || []).entries()) items.push({ type: 'reminder', at: r.at, text: r.text, key: `r${i}` })
  return items.sort((a, b) => a.at - b.at || (a.type === 'reminder' ? -1 : 1))
}

function MoveStep({ plan, task, actions }) {
  const [open, setOpen] = useState(false)
  const [value, setValue] = useState(clockAt(plan.serve_at, task.start))
  if (!actions) return null
  if (task.pinned) {
    return (
      <button className="link small" onClick={() => actions.step(Number(task.meal_step || task.step), { pinned_start: null })}
        title="Let the plan choose this step's time again">Unfix</button>
    )
  }
  if (!open) return <button className="link small" onClick={() => setOpen(true)}>Move</button>
  const day = toLocalInput(plan.serve_at).slice(0, 10)
  return (
    <form className="move" onSubmit={(e) => { e.preventDefault(); setOpen(false); actions.step(Number(task.meal_step || task.step), { pinned_start: `${day}T${value}` }) }}>
      <input type="time" value={value} onChange={(e) => setValue(e.target.value)} aria-label={`New start time for ${task.name}`} />
      <button type="submit" className="small">Fix here</button>
      <button type="button" className="link small" onClick={() => setOpen(false)}>Cancel</button>
    </form>
  )
}

export default function Timeline({ plan, actions }) {
  if (!plan || !plan.tasks.length) return null
  return (
    <ol className="timeline">
      {timelineItems(plan).map((item) => item.type === 'reminder' ? (
        <li key={item.key} className="reminder">
          <time>{clockAt(plan.serve_at, item.at)}</time>
          <div>{item.text}</div>
        </li>
      ) : (
        <li key={item.task.step} className={[item.task.over ? 'over' : '', item.task.done ? 'done' : ''].join(' ')}>
          <time>{clockAt(plan.serve_at, item.task.start)}</time>
          <div>
            <strong>{item.task.name}</strong>
            <span className="muted"> · {item.task.dish_name} · {duration(item.task.duration)}</span>
            {item.task.unit_name && <span className="tag">{item.task.unit_name}{item.task.temp ? ` ${item.task.temp}°C` : ''}</span>}
            {item.task.segments.some((s) => s.chef_name) && (
              <span className="tag chef">{[...new Set(item.task.segments.map((s) => s.chef_name).filter(Boolean))].join(', ')}</span>
            )}
            {item.task.pinned && <span className="tag pin">fixed time</span>}
            {item.task.segments.some((s) => s.unskilled) && <span className="tag warn" title="Nobody cooking is ticked for this job">not ticked for this</span>}
            {item.task.over > 0 && <span className="tag warn">waits {item.task.over} min too long</span>}
            {' '}<MoveStep plan={plan} task={item.task} actions={actions} />
          </div>
        </li>
      ))}
      <li className="serve">
        <time>{plan.ready_at || clockAt(plan.serve_at, 0)}</time>
        <div><strong>Serve</strong></div>
      </li>
    </ol>
  )
}
