import Gantt from './Gantt.jsx'
import Timeline from './Timeline.jsx'
import ChefLists from './ChefLists.jsx'
import { clockAt, duration } from '../lib/time.js'

export function PlanSummary({ plan }) {
  if (!plan) return null
  return (
    <div className="plan-summary">
      {plan.status === 'impossible' ? (
        <p className="problem-head">This plan can't be done as it stands.</p>
      ) : (
        <p>
          Start at <strong>{clockAt(plan.serve_at, plan.start)}</strong> to serve at{' '}
          <strong>{clockAt(plan.serve_at, 0)}</strong> ({duration(-plan.start)} in total).
        </p>
      )}
      {plan.problems.map((p, i) => (
        <div key={i} className="problem">
          <p>{p.message}</p>
          {p.suggestion && <p className="muted">{p.suggestion}</p>}
        </div>
      ))}
      {plan.explanation && plan.explanation.length > 0 && (
        <ul className="explanation">{plan.explanation.map((e, i) => <li key={i}>{e}</li>)}</ul>
      )}
    </div>
  )
}

export default function PlanView({ meal }) {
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
          <Timeline plan={plan} />
        </div>
        <div>
          <h3>Who does what</h3>
          <ChefLists plan={plan} />
        </div>
      </div>
    </div>
  )
}
