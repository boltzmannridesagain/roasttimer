import { clockAt, duration } from '../lib/time.js'

// The plan as a chart: one row per dish, one bar per step, darker where a chef is needed,
// and a line at serving time. Colours follow the appliance the step uses.
const ROW = 34
const LABEL = 170
const WIDTH = 1000

function tickStep(span) {
  if (span <= 120) return 15
  if (span <= 300) return 30
  return 60
}

export function stepKinds(meal) {
  const kinds = {}
  for (const d of meal.dishes) for (const s of d.steps) kinds[String(s.id)] = s.appliance_kind || 'none'
  return kinds
}

export default function Gantt({ meal, plan, highlight }) {
  if (!plan || !plan.tasks.length) return null
  const kinds = stepKinds(meal)
  const rows = []
  const byDish = {}
  for (const t of plan.tasks) {
    if (!byDish[t.dish]) {
      byDish[t.dish] = []
      rows.push({ dish: t.dish, name: t.dish_name, tasks: byDish[t.dish] })
    }
    byDish[t.dish].push(t)
  }
  const lo = Math.min(...plan.tasks.map((t) => t.start)) - 5
  const hi = Math.max(5, ...plan.tasks.map((t) => t.end + 5))
  const span = hi - lo
  const x = (m) => LABEL + ((m - lo) / span) * (WIDTH - LABEL - 10)
  const step = tickStep(span)
  const ticks = []
  for (let m = Math.ceil(lo / step) * step; m <= hi; m += step) ticks.push(m)
  const height = rows.length * ROW + 30

  return (
    <svg className="gantt" viewBox={`0 0 ${WIDTH} ${height}`} role="img" aria-label="Plan chart">
      {ticks.map((m) => (
        <g key={m}>
          <line x1={x(m)} x2={x(m)} y1={20} y2={height} className="tick" />
          <text x={x(m)} y={14} className="tick-label" textAnchor="middle">{clockAt(plan.serve_at, m)}</text>
        </g>
      ))}
      <line x1={x(0)} x2={x(0)} y1={16} y2={height} className="serve-line" />
      {rows.map((row, i) => {
        const y = 24 + i * ROW
        return (
          <g key={row.dish}>
            <text x={8} y={y + ROW / 2 + 4} className="row-label">{row.name}</text>
            {row.tasks.map((t) => (
              <g key={t.step} className={highlight === t.step ? 'bar highlight' : 'bar'}>
                <title>{`${t.name}: ${clockAt(plan.serve_at, t.start)}–${clockAt(plan.serve_at, t.end)} (${duration(t.duration)})`}</title>
                <rect x={x(t.start)} y={y + 6} width={Math.max(2, x(t.end) - x(t.start))} height={ROW - 12} rx={4}
                  className={`kind-${kinds[t.step] || 'none'}`} />
                {t.segments.map((s, k) => (
                  <rect key={k} x={x(s.start)} y={y + 6} width={Math.max(2, x(s.end) - x(s.start))} height={ROW - 12} rx={4}
                    className="hands-on" />
                ))}
              </g>
            ))}
          </g>
        )
      })}
    </svg>
  )
}
