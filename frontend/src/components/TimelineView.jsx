import { useState } from 'react'
import { Link } from 'react-router-dom'
import Gantt from './Gantt.jsx'
import Timeline from './Timeline.jsx'
import ChefLists from './ChefLists.jsx'
import { PlanSummary } from './PlanView.jsx'
import { clockAt, toLocalInput } from '../lib/time.js'

// The full timeline: the chart (by dish, by cook, or by oven and hob), the selected step in plain words with ways
// to change it, then every step in order and each cook's own list.
function SelectedStep({ plan, taskId, actions, onClose }) {
  const task = plan.tasks.find((t) => String(t.step) === taskId)
  const [moving, setMoving] = useState(false)
  const [time, setTime] = useState(task ? clockAt(plan.serve_at, task.start) : '')
  if (!task) return null
  const who = [...new Set(task.segments.map((s) => s.chef_name).filter(Boolean))]
  const where = task.unit_name ? `${task.unit_name}${task.temp ? ` at ${task.temp}°C` : ''}` : null
  const needed = task.segments.length === 0 ? 'Nobody needs to be there.'
    : task.segments.every((s) => s.part === 'all') ? `${who.join(' and ') || 'Someone'} does it.`
      : `${who.join(' and ') || 'Someone'} starts it${task.segments.some((s) => s.part === 'finish') ? ' and finishes it' : ''}; nothing to do in between.`
  const day = toLocalInput(plan.serve_at).slice(0, 10)
  const id = Number(task.meal_step || task.step)
  return (
    <section className="card selected-step">
      <span className="eyebrow">Selected</span>
      <h3>{task.name} · {clockAt(plan.serve_at, task.start)} to {clockAt(plan.serve_at, task.end)}</h3>
      <span>{task.dish_name}{where ? `, ${where}` : ''}.</span>
      <span className="muted">{needed}{task.wait ? ` It's ready ${task.wait} minutes before the next step.` : ''}</span>
      <div className="row-buttons" style={{ paddingTop: 6 }}>
        {task.pinned ? (
          <button type="button" onClick={() => actions.step(id, { pinned_start: null })}>Let the plan choose its time</button>
        ) : moving ? (
          <form className="move" onSubmit={(e) => { e.preventDefault(); setMoving(false); actions.step(id, { pinned_start: `${day}T${time}` }) }}>
            <input type="time" value={time} onChange={(e) => setTime(e.target.value)} aria-label={`New start time for ${task.name}`} />
            <button type="submit" className="primary">Fix it here</button>
            <button type="button" className="link" onClick={() => setMoving(false)}>Cancel</button>
          </form>
        ) : (
          <button type="button" onClick={() => setMoving(true)}>Move this step</button>
        )}
        <Link to="../edit">Change who does it, or fine-tune</Link>
        <button type="button" className="link" onClick={onClose}>Close</button>
      </div>
    </section>
  )
}

export default function TimelineView({ meal, actions }) {
  const [view, setView] = useState('dish')
  const [selected, setSelected] = useState(null)
  const plan = meal.plan
  if (!meal.dishes.length) return <p className="muted">Add some dishes to see the timeline.</p>
  if (!plan) return <p className="muted">Working out the plan…</p>
  return (
    <>
      <div className="phase-head">
        <h2 style={{ margin: 0 }}>The full timeline</h2>
        <div className="view-toggle" role="group" aria-label="Show the timeline">
          {[['dish', 'By dish'], ['cook', 'By cook'], ['kitchen', 'By oven and hob']].map(([key, label]) => (
            <button key={key} type="button" aria-pressed={view === key} onClick={() => setView(key)}>{label}</button>
          ))}
        </div>
      </div>
      {plan.status !== 'planned' && <PlanSummary plan={plan} />}
      <section className="card gantt-card">
        <Gantt meal={meal} plan={plan} view={view} selected={selected} onSelect={setSelected} />
      </section>
      {selected && <SelectedStep key={selected} plan={plan} taskId={selected} actions={actions} onClose={() => setSelected(null)} />}
      <div className="timeline-columns">
        <section className="card"><h3 style={{ marginTop: 0 }}>Every step</h3><Timeline plan={plan} actions={actions} /></section>
        <section><h3 style={{ marginTop: 0 }}>Who does what</h3><ChefLists plan={plan} /></section>
      </div>
    </>
  )
}
