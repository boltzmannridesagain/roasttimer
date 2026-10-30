import Gantt from './Gantt.jsx'
import Timeline from './Timeline.jsx'
import ChefLists from './ChefLists.jsx'
import { clockAt, duration } from '../lib/time.js'

const HEADLINE = {
  impossible: "This plan can't be done as it stands.",
  late: "This plan can't be ready on time. Here's the nearest one.",
  stretched: "This plan works, but some food waits longer than it should (keep it warm).",
}

export function PlanSummary({ plan }) {
  if (!plan) return null
  return (
    <div className="plan-summary">
      {HEADLINE[plan.status] && <p className={`problem-head status-${plan.status}`}>{HEADLINE[plan.status]}</p>}
      {plan.status !== 'impossible' && (
        <p>
          Start at <strong>{clockAt(plan.serve_at, plan.start)}</strong> to serve at{' '}
          <strong>{plan.ready_at || clockAt(plan.serve_at, 0)}</strong> ({duration((plan.delay || 0) - plan.start)} in total).
        </p>
      )}
      {plan.problems.map((p, i) => (
        <div key={i} className={`problem kind-${p.kind}`}>
          <p>{p.message}</p>
          {p.suggestion && <p className="muted">{p.suggestion}</p>}
        </div>
      ))}
      {plan.explanation && plan.explanation.length > 0 && (
        <ul className="explanation">{plan.explanation.map((e, i) => <li key={i}>{e.text || e}</li>)}</ul>
      )}
    </div>
  )
}

export default function PlanView({ meal, actions }) {
  const plan = meal.plan
  if (!meal.dishes.length) return <p className="muted">Add some dishes to see a plan.</p>
  if (!plan) return <p className="muted">Working out the plan…</p>
  return (
    <div className="plan">
      <PlanSummary plan={plan} />
      <div className="gantt-wrap"><Gantt meal={meal} plan={plan} /></div>
      <div className="plan-columns">
        <div>
          <h3>Step by step</h3>
          <Timeline plan={plan} actions={actions} />
        </div>
        <div>
          <h3>Who does what</h3>
          <ChefLists plan={plan} />
        </div>
      </div>
    </div>
  )
}
