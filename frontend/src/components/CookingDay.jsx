import { useEffect, useRef, useState } from 'react'
import { post } from '../lib/api.js'
import { clock, clockAt } from '../lib/time.js'
import { beep, minutesNow, until, useNow } from '../lib/live.js'
import ChefNowNext from './ChefNowNext.jsx'
import { stepKinds, kindOfTask } from '../lib/plan.js'
import { PlanSummary } from './PlanView.jsx'
import CookLinks from './CookLinks.jsx'
import StepChecklist from './StepChecklist.jsx'

// What's cooking right now, with how far along each thing is.
function CookingNow({ meal, plan, nowMin }) {
  const kinds = stepKinds(meal)
  const running = plan.tasks.filter((t) => !t.done && t.start <= nowMin && nowMin < t.end)
  if (!running.length) return null
  return (
    <section className="card chef-live">
      <span className="label">Cooking now</span>
      {running.map((t) => {
        const share = Math.min(100, Math.max(0, ((nowMin - t.start) / (t.end - t.start)) * 100))
        const kind = kindOfTask(t, kinds)
        return (
          <div className="now" key={t.step}>
            <div className="phase-head"><strong>{t.name}</strong><span className="muted">done at {clockAt(plan.serve_at, t.end)}</span></div>
            <div className={`progress${kind === 'hob' ? ' hob' : ''}`}><i style={{ width: `${share}%` }} /></div>
          </div>
        )
      })}
    </section>
  )
}

// The cook who ticked a step from their own link (none when the host ticked it here).
export function whoTicked(meal) {
  const byStep = {}
  for (const d of meal.dishes || []) for (const st of d.steps || []) if (st.ticked_by) byStep[String(st.id)] = st.ticked_by
  const names = Object.fromEntries((meal.chefs || []).map((c) => [String(c.chef), c.name]))
  return (stepId) => names[String(byStep[stepId])] || null
}

// How to do each step, from the meal's own steps (the cooks' pages also get each dish's safety check).
function stepNotes(meal) {
  const out = {}
  for (const d of meal.dishes || []) for (const st of d.steps || []) if (st.instructions) out[String(st.id)] = { how: st.instructions }
  return out
}

// What the cooks have done from their phones, newest first (docs/COOKS_PLAN.md, part 2).
function FromTheCooks({ events }) {
  if (!events || !events.length) return null
  return (
    <section className="card from-cooks">
      <span className="label">From the cooks' phones</span>
      <ul>{events.map((e, i) => <li key={i}><time>{e.at}</time> {e.text}</li>)}</ul>
    </section>
  )
}

// Cooking day: a big clock, whose jobs to show, what's cooking, the next job with Done, oven reminders, and
// "running late". The full checklist and the cooks' links are folded away underneath.
export default function CookingDay({ meal, actions }) {
  const now = useNow(15000)
  const [sound, setSound] = useState(false)
  const [who, setWho] = useState(null)
  const plan = meal.plan
  const nowMin = plan ? minutesNow(plan.serve_at, now) : 0
  const lastBeep = useRef(nowMin)

  useEffect(() => {
    if (!sound || !plan) return
    const due = plan.tasks.some((t) => !t.done && t.start > lastBeep.current && t.start <= nowMin)
    lastBeep.current = nowMin
    if (due) beep()
  }, [nowMin, sound, plan])

  if (!meal.dishes.length) return <p className="muted">Add some dishes first.</p>
  if (!meal.started_at) {
    return (
      <section className="card cooking-start">
        <h2 style={{ margin: 0 }}>Ready to cook?</h2>
        <p className="lede">Cooking mode shows each person what to do now and next, with a big clock, and lets you tick
          jobs off. If you fall behind, it replans from the current time.</p>
        <button className="primary big" onClick={() => actions.cooking('start')}>Start cooking</button>
        {plan && plan.chefs && plan.chefs.length > 0 && (
          <>
            <h3 style={{ margin: '8px 0 0' }}>Send each cook their jobs</h3>
            <CookLinks meal={meal} chefs={plan.chefs} actions={actions} />
          </>
        )}
      </section>
    )
  }
  if (!plan) return <p className="muted">Working out the plan…</p>
  const reminders = (plan.reminders || []).filter((r) => r.at >= nowMin - 1).slice(0, 2)
  const chefs = plan.chefs || []
  const shown = who === 'all' ? chefs : chefs.filter((c) => String(c.id) === String(who ?? (chefs[0] && chefs[0].id)))

  return (
    <div className="cooking">
      <section className="cook-bar">
        <div className="row">
          <div className="clock" aria-label="Time now">{clock(new Date(now))}</div>
          <div className="to-go">On the table at <strong>{plan.ready_at || clockAt(plan.serve_at, 0)}</strong><br />{until(-nowMin + (plan.delay || 0))} to go</div>
        </div>
        {chefs.length > 1 && (
          <div className="who-tabs" role="group" aria-label="Whose jobs">
            {chefs.map((c, i) => (
              <button key={c.id} type="button" aria-pressed={who === null ? i === 0 : String(who) === String(c.id)} onClick={() => setWho(c.id)}>{c.name}</button>
            ))}
            <button type="button" aria-pressed={who === 'all'} onClick={() => setWho('all')}>Everyone</button>
          </div>
        )}
      </section>
      {plan.status !== 'planned' && <PlanSummary plan={plan} />}
      {reminders.length > 0 && (
        <ul className="oven-next">
          {reminders.map((r, i) => <li key={i}><strong>{clockAt(plan.serve_at, r.at)}</strong> {r.text} <span className="muted">({until(r.at - nowMin)})</span></li>)}
        </ul>
      )}
      <div className="cook-grid">
        {shown.map((c) => <ChefNowNext key={c.id} plan={plan} chefId={c.id} nowMin={nowMin} notes={stepNotes(meal)}
          onDone={(step) => actions.progress(step, 'done')} />)}
        <CookingNow meal={meal} plan={plan} nowMin={nowMin} />
        <FromTheCooks events={meal.cook_events} />
      </div>
      <div className="row-buttons">
        <button className="primary big" onClick={() => actions.cooking('replan')}>Running late? Replan from now</button>
        <label className="small"><input type="checkbox" checked={sound} onChange={(e) => setSound(e.target.checked)} /> Beep for each step</label>
        <button className="link small" onClick={() => actions.cooking('stop')}>Stop cooking</button>
      </div>
      <details className="more">
        <summary>Every step</summary>
        <StepChecklist plan={plan} nowMin={nowMin} progress={actions.progress} whoTicked={whoTicked(meal)} />
      </details>
      <details className="more">
        <summary>Links for each cook</summary>
        <CookLinks meal={meal} chefs={chefs} actions={actions} />
      </details>
    </div>
  )
}
