import { clockAt, duration } from '../lib/time.js'

// The plan's status, problems and explanations in full, for the timeline and cooking pages.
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
