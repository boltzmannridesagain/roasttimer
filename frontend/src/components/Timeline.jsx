import { clockAt, duration } from '../lib/time.js'

// The plan as a list in time order: what to do when.
// Steps and oven reminders ("turn the oven up to 220°C") merged in time order.
export function timelineItems(plan) {
  const items = plan.tasks.map((t) => ({ type: 'task', at: t.start, task: t }))
  for (const [i, r] of (plan.reminders || []).entries()) items.push({ type: 'reminder', at: r.at, text: r.text, key: `r${i}` })
  return items.sort((a, b) => a.at - b.at || (a.type === 'reminder' ? -1 : 1))
}

export default function Timeline({ plan }) {
  if (!plan || !plan.tasks.length) return null
  return (
    <ol className="timeline">
      {timelineItems(plan).map((item) => item.type === 'reminder' ? (
        <li key={item.key} className="reminder">
          <time>{clockAt(plan.serve_at, item.at)}</time>
          <div>{item.text}</div>
        </li>
      ) : (
        <li key={item.task.step}>
          <time>{clockAt(plan.serve_at, item.task.start)}</time>
          <div>
            <strong>{item.task.name}</strong>
            <span className="muted"> · {item.task.dish_name} · {duration(item.task.duration)}</span>
            {item.task.unit_name && <span className="tag">{item.task.unit_name}{item.task.temp ? ` ${item.task.temp}°C` : ''}</span>}
            {item.task.segments.some((s) => s.chef_name) && (
              <span className="tag chef">{[...new Set(item.task.segments.map((s) => s.chef_name).filter(Boolean))].join(', ')}</span>
            )}
          </div>
        </li>
      ))}
      <li className="serve">
        <time>{clockAt(plan.serve_at, 0)}</time>
        <div><strong>Serve</strong></div>
      </li>
    </ol>
  )
}
