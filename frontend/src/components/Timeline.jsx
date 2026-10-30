import { clockAt, duration } from '../lib/time.js'

// The plan as a list in time order: what to do when.
export default function Timeline({ plan }) {
  if (!plan || !plan.tasks.length) return null
  return (
    <ol className="timeline">
      {plan.tasks.map((t) => (
        <li key={t.step}>
          <time>{clockAt(plan.serve_at, t.start)}</time>
          <div>
            <strong>{t.name}</strong>
            <span className="muted"> · {t.dish_name} · {duration(t.duration)}</span>
            {t.unit_name && <span className="tag">{t.unit_name}{t.temp ? ` ${t.temp}°C` : ''}</span>}
            {t.segments.some((s) => s.chef_name) && (
              <span className="tag chef">{[...new Set(t.segments.map((s) => s.chef_name).filter(Boolean))].join(', ')}</span>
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
