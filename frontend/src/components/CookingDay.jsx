import { useEffect, useRef, useState } from 'react'
import { post } from '../lib/api.js'
import { clock, clockAt } from '../lib/time.js'
import { beep, minutesNow, until, useNow } from '../lib/live.js'
import ChefNowNext from './ChefNowNext.jsx'
import { PlanSummary } from './PlanView.jsx'

function StepChecklist({ plan, nowMin, progress }) {
  return (
    <ol className="checklist">
      {plan.tasks.map((t) => {
        const overdue = !t.done && !t.under_way && t.start < nowMin - 2
        return (
          <li key={t.step} className={[t.done ? 'done' : '', t.under_way ? 'under-way' : '', overdue ? 'overdue' : ''].join(' ')}>
            <time>{clockAt(plan.serve_at, t.start)}</time>
            <div className="what"><strong>{t.name}</strong> <span className="muted">· {t.dish_name}</span>
              {t.under_way && <span className="tag">under way</span>}
              {overdue && <span className="tag warn">should have started</span>}
            </div>
            <div className="buttons">
              {t.done ? (
                <button className="link small" onClick={() => progress(t.meal_step || t.step, 'not_started')}>Undo</button>
              ) : (
                <>
                  {!t.under_way && <button className="small" onClick={() => progress(t.meal_step || t.step, 'started')}>Start</button>}
                  <button className="small primary" onClick={() => progress(t.meal_step || t.step, 'done')}>Done</button>
                </>
              )}
            </div>
          </li>
        )
      })}
    </ol>
  )
}

export default function CookingDay({ meal, actions }) {
  const now = useNow(15000)
  const [sound, setSound] = useState(false)
  const [copied, setCopied] = useState(null)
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
      <div className="card cooking-start">
        <h2>Ready to cook?</h2>
        <p>Cooking mode shows each person what to do now and next, with a clock, and lets you tick steps off.
          If you fall behind, it replans from the current time.</p>
        <button className="primary big" onClick={() => actions.cooking('start')}>Start cooking</button>
      </div>
    )
  }
  if (!plan) return <p className="muted">Working out the plan…</p>
  const reminders = (plan.reminders || []).filter((r) => r.at >= nowMin - 1).slice(0, 2)
  const link = (chefId) => `${window.location.origin}/cook/${meal.share_token}?chef=${chefId}`

  return (
    <div className="cooking">
      <div className="cooking-head">
        <div className="clock" aria-label="Time now">{clock(new Date(now))}</div>
        <div>
          <p>Serve at <strong>{plan.ready_at || clockAt(plan.serve_at, 0)}</strong> ({until(-nowMin + (plan.delay || 0))})</p>
          <div className="row-buttons">
            <button className="primary" onClick={() => actions.cooking('replan')}>Running late? Replan from now</button>
            <label className="small"><input type="checkbox" checked={sound} onChange={(e) => setSound(e.target.checked)} /> Beep for each step</label>
            <button className="link small" onClick={() => actions.cooking('stop')}>Stop cooking</button>
          </div>
        </div>
      </div>
      {plan.status !== 'planned' && <PlanSummary plan={plan} />}
      {reminders.length > 0 && (
        <ul className="oven-next">
          {reminders.map((r, i) => <li key={i}><strong>{clockAt(plan.serve_at, r.at)}</strong> {r.text} <span className="muted">({until(r.at - nowMin)})</span></li>)}
        </ul>
      )}
      <div className="chef-grid">
        {(plan.chefs || []).map((c) => <ChefNowNext key={c.id} plan={plan} chefId={c.id} nowMin={nowMin} />)}
      </div>
      <h3>Every step</h3>
      <StepChecklist plan={plan} nowMin={nowMin} progress={actions.progress} />
      <h3>Links for each cook</h3>
      <p className="muted">Send each person their own link: it shows just their jobs, updates itself, and needs no login.</p>
      <ul className="share-links">
        {(plan.chefs || []).map((c) => (
          <li key={c.id}>
            {c.name}: <code>{link(c.id)}</code>{' '}
            <button className="link small" onClick={() => { navigator.clipboard && navigator.clipboard.writeText(link(c.id)); setCopied(c.id) }}>
              {copied === c.id ? 'Copied' : 'Copy'}
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
