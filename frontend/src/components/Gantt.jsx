import { clockAt, duration } from '../lib/time.js'
import { kindOfTask, serves, stepKinds } from '../lib/plan.js'
import { Oven } from './Icons.jsx'

// The plan as a chart, read left to right up to serving: a band per oven showing what to set it to, then one row
// per dish (or per cook, or per oven and hob ring). Colours say where a step happens; dots mark when someone's
// needed; the dashed line is serving. Tapping a bar selects that step.
export { stepKinds }

function tickStep(span) {
  if (span <= 120) return 15
  if (span <= 300) return 30
  return 60
}

function rowsBy(view, plan, kinds) {
  const rows = []
  const add = (key, label, item) => {
    let row = rows.find((r) => r.key === key)
    if (!row) rows.push(row = { key, label, items: [] })
    row.items.push(item)
  }
  for (const t of plan.tasks) {
    const kind = kindOfTask(t, kinds)
    if (view === 'cook') {
      for (const s of t.segments) if (s.chef) add(s.chef, s.chef_name, { task: t, kind, start: s.start, end: s.end, part: s.part })
    } else if (view === 'kitchen') {
      add(t.unit || `none-${kind}`, t.unit_name || (kind === 'rest' ? 'Resting' : 'At the counter'), { task: t, kind, start: t.start, end: t.end })
    } else {
      add(t.dish, t.dish_name, { task: t, kind, start: t.start, end: t.end })
    }
  }
  return rows
}

export default function Gantt({ meal, plan, selected, onSelect, view = 'dish', now = null }) {
  if (!plan || !plan.tasks.length) return null
  const kinds = stepKinds(meal)
  const lo = Math.min(...plan.tasks.map((t) => t.start), ...(plan.reminders || []).map((r) => r.at)) - 5
  const serve = plan.delay || 0
  const serveList = serves(plan)
  const hi = Math.max(serve, ...serveList.map((s) => s.at), ...plan.tasks.map((t) => t.end)) + 5
  const span = hi - lo
  const x = (m) => `${((m - lo) / span) * 100}%`
  const w = (a, b) => `${Math.max(0.6, ((b - a) / span) * 100)}%`
  const step = tickStep(span)
  const ticks = []
  const near = (m) => serveList.some((s) => Math.abs(s.at - m) < step * 0.6)  // Room for the course's label.
  for (let m = Math.ceil(lo / step) * step; m < hi - step / 3; m += step) if (!near(m)) ticks.push(m)
  const rows = rowsBy(view, plan, kinds)
  const groups = new Set(plan.tasks.map((t) => kindOfTask(t, kinds)))
  const ovens = [...new Set((plan.oven_settings || []).map((o) => o.unit))]

  return (
    <div className="gantt" role="figure" aria-label="Plan chart">
      <div className="gantt-row" style={{ borderBottom: 0, paddingBottom: 0 }}>
        <span />
        <div className="axis">
          {ticks.map((m) => <span key={m} style={{ left: x(m) }}>{clockAt(plan.serve_at, m)}</span>)}
          {serveList.map((s) => (
            <span key={s.at} className="serve" style={{ left: x(s.at) }}>{clockAt(plan.serve_at, s.at)} {s.text.replace(/^Serve the /, '').replace(/^Serve$/, 'serve')}</span>
          ))}
        </div>
      </div>
      {view === 'dish' && ovens.map((unit) => {
        const settings = plan.oven_settings.filter((o) => o.unit === unit)
        const on = (plan.reminders || []).find((r) => r.unit === unit && /^Turn on/.test(r.text))
        return (
          <div className="gantt-row oven-band" key={unit}>
            <span className="label"><Oven width="18" height="18" />{settings[0].unit_name}</span>
            <div className="track">
              {on && <span className="oven-seg heating" style={{ left: x(on.at), width: w(on.at, settings[0].start) }}>heating</span>}
              {settings.map((o, i) => (
                <span key={i} className={`oven-seg${o.temp >= 200 ? ' hot' : ''}`} style={{ left: x(o.start), width: w(o.start, o.end) }}>{o.temp ? `${o.temp}°` : ''}</span>
              ))}
            </div>
          </div>
        )
      })}
      <div style={{ position: 'relative' }}>
        <div className="gridlines" style={{ left: 194, right: 0 }} aria-hidden="true">
          {ticks.map((m) => <span key={m} style={{ left: x(m) }} />)}
          {serveList.map((s) => <span key={s.at} className="serve-line" style={{ left: x(s.at) }} />)}
          {now !== null && now > lo && now < hi && <span className="now-line" style={{ left: x(now) }} />}
        </div>
        {rows.map((row) => (
          <div className="gantt-row" key={row.key}>
            <span className="label">{row.label}</span>
            <div className="track">
              {row.items.map((item, i) => {
                const t = item.task
                const id = String(t.step)
                return (
                  <button type="button" key={`${id}-${i}`}
                    className={`gbar kind-${item.kind}${selected === id ? ' selected' : ''}${t.done ? ' done' : ''}`}
                    style={{ left: x(item.start), width: w(item.start, item.end) }}
                    title={`${t.name}: ${clockAt(plan.serve_at, item.start)}–${clockAt(plan.serve_at, item.end)} (${duration(item.end - item.start)})`}
                    aria-label={`${t.name}, ${clockAt(plan.serve_at, item.start)} to ${clockAt(plan.serve_at, item.end)}`}
                    onClick={() => onSelect && onSelect(id)}>
                    {(item.end - item.start) / span > 0.12 && <span className="name">{view === 'dish' ? t.name : `${t.dish_name}: ${t.name}`}</span>}
                  </button>
                )
              })}
              {view !== 'cook' && row.items.flatMap((item) => item.task.segments
                .filter((s) => s.part && s.part !== 'all')
                .map((s, k) => <span key={`${item.task.step}-h${k}`} className="hands" style={{ left: x(s.start) }} />))}
            </div>
          </div>
        ))}
      </div>
      <div className="legend">
        <span><i style={{ background: 'var(--oven)' }} />In the oven</span>
        {groups.has('heat') && <span><i style={{ background: 'var(--heat)' }} />Grill, air fryer or barbecue</span>}
        <span><i style={{ background: 'var(--hob)' }} />On the hob or in a cooker</span>
        {groups.has('microwave') && <span><i style={{ background: 'var(--microwave)' }} />Microwave</span>}
        <span><i style={{ background: 'var(--counter)' }} />At the counter</span>
        <span><i style={{ background: 'repeating-linear-gradient(45deg, var(--rest-a) 0 4px, var(--rest-b) 4px 8px)' }} />Resting</span>
        <span><i className="dot" />Someone's needed</span>
      </div>
    </div>
  )
}
