import { useEffect, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { get, post } from '../lib/api.js'
import { clock, clockAt } from '../lib/time.js'
import { minutesNow, unlockSound, useNow } from '../lib/live.js'
import { useCookAlerts, useWakeLock } from '../lib/alerts.js'
import ChefNowNext from '../components/ChefNowNext.jsx'
import ChefLists from '../components/ChefLists.jsx'
import StepChecklist from '../components/StepChecklist.jsx'

// A big-type view of everyone's now and next for a tablet or a TV on the counter (docs/COOKS_PLAN.md, "later"):
// the clock, each cook's card, the oven reminders, and alerts for everyone's jobs.
function KitchenScreen({ data, now, onLeave }) {
  const [alertsOn, setAlertsOn] = useState(false)
  const plan = data.plan
  const nowMin = minutesNow(plan.serve_at, now)
  const alert = useCookAlerts(plan, '*', nowMin, alertsOn)
  const canWake = useWakeLock(alertsOn)
  const reminders = (plan.reminders || []).filter((r) => r.at >= nowMin - 1).slice(0, 3)
  return (
    <div className="page kitchen-screen cooking">
      <section className="cook-bar">
        <div className="row">
          <div className="clock" aria-label="Time now">{clock(new Date(now))}</div>
          <div className="to-go"><strong>{data.name}</strong><br />On the table at {plan.ready_at || clockAt(plan.serve_at, 0)}</div>
        </div>
      </section>
      {alert && <strong className="kitchen-alert" role="status">{alert}</strong>}
      {reminders.length > 0 && (
        <ul className="oven-next">
          {reminders.map((r, i) => <li key={i}><strong>{clockAt(plan.serve_at, r.at)}</strong> {r.text}</li>)}
        </ul>
      )}
      <div className="cook-grid">
        {(plan.chefs || []).map((c) => <ChefNowNext key={c.id} plan={plan} chefId={c.id} nowMin={nowMin} notes={data.notes} />)}
      </div>
      <div className="row-buttons">
        {alertsOn ? (
          <span className="small">Alerts on for everyone's jobs.{canWake ? ' The screen stays on.' : ''}
            {' '}<button type="button" className="link small" onClick={() => setAlertsOn(false)}>Turn off</button></span>
        ) : (
          <button type="button" className="dark" onClick={() => { unlockSound(); setAlertsOn(true) }}>Turn on alerts</button>
        )}
        <button type="button" className="link small" onClick={onLeave}>Leave the kitchen screen</button>
      </div>
    </div>
  )
}

// Part 6, helpers become hosts: after the meal, an invitation to plan one of their own, starting from this menu.
function OwnMeal({ token, name }) {
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState(null)
  const copy = () => {
    setBusy(true)
    post(`cook/${token}/own-meal`).then((r) => { window.location.assign(`/meals/${r.meal}`) })
      .catch((e) => { setProblem(e.message); setBusy(false) })
  }
  return (
    <section className="card own-meal">
      <h3 style={{ margin: 0 }}>{name ? `Thanks for cooking, ${name}!` : 'Thanks for cooking!'}</h3>
      <p className="muted">Roast Timer can plan your next big meal like this one: what to cook, who does what, and when.
        It's free, with no sign-up needed.</p>
      <div className="row-buttons">
        <button type="button" className="primary" onClick={copy} disabled={busy}>Cook this menu yourself</button>
        <a href="/">Plan your own meal</a>
      </div>
      {problem && <p className="error">{problem}</p>}
    </section>
  )
}

// "I'm free now" and "I'm popping out" (docs/COOKS_PLAN.md, part 4): jobs coming up that someone else has and this
// cook could take, and not being given jobs while they're out.
function HelpOut({ data, plan, act }) {
  const [until, setUntil] = useState('')
  const offers = data.offers || []
  return (
    <section className="card help-out">
      <h3 style={{ margin: 0 }}>Free now?</h3>
      {offers.length ? (
        <ul className="offers">
          {offers.map((o) => (
            <li key={o.step}>
              <span><strong>{o.name}</strong> <span className="muted small">· {o.dish_name} · {o.who}'s, at {clockAt(plan.serve_at, o.start)}</span></span>
              <button type="button" className="small" onClick={() => act({ action: 'take', step: o.step })}>Take it</button>
            </li>
          ))}
        </ul>
      ) : <p className="muted small">Nobody has a job coming up that you could take. Enjoy the break.</p>}
      <h3 style={{ margin: '6px 0 0' }}>Popping out?</h3>
      {data.away ? (
        <div className="row-buttons">
          <span>You're out until <strong>{clock(new Date(data.away.to))}</strong>, so no jobs till then.</span>
          <button type="button" className="small" onClick={() => act({ action: 'back' })}>I'm back</button>
        </div>
      ) : (
        <form className="row-buttons" onSubmit={(e) => { e.preventDefault(); if (until) act({ action: 'away', until }) }}>
          <label className="small">Back at <input type="time" value={until} onChange={(e) => setUntil(e.target.value)} aria-label="Back at" /></label>
          <button type="submit" className="small" disabled={!until}>Pop out</button>
        </form>
      )}
    </section>
  )
}

// What someone sees from a link they were sent (docs/COOKS_PLAN.md). The meal's link shows everyone's jobs,
// view-only; a cook's own link opens on their jobs. No login, and it refreshes itself.
export default function CookPage() {
  const { token } = useParams()
  const [params, setParams] = useSearchParams()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [actError, setActError] = useState(null)
  const [alertsOn, setAlertsOn] = useState(false)
  const now = useNow(5000)
  const started = Boolean(data && data.started_at)
  // Alerts are for this link's own cook, and the screen is kept on while they're on and cooking has started.
  const live = data && !data.expired && data.plan ? data.plan : null
  const alert = useCookAlerts(live, data && data.me ? data.me.id : null, live ? minutesNow(live.serve_at, now) : 0, alertsOn)
  const canWake = useWakeLock(alertsOn && started)

  // Every 10 seconds while cooking, so cooks see each other's ticks; every 30 before.
  useEffect(() => {
    const load = () => get(`cook/${token}`).then(setData).catch((e) => setError(e.message))
    load()
    const id = setInterval(load, started ? 10000 : 30000)
    return () => clearInterval(id)
  }, [token, started])

  // Something this cook does from their own link; the answer is the page's fresh data.
  const act = (body) => {
    setActError(null)
    return post(`cook/${token}/act`, body).then(setData).catch((e) => setActError(e.message))
  }

  if (error) return <div className="page narrow"><p className="error">{error}</p></div>
  if (data && data.expired) {
    return (
      <div className="page narrow cook-page">
        <section className="card">
          <h2 style={{ marginTop: 0 }}>{data.name} is over</h2>
          <p className="muted">This link has stopped working.</p>
        </section>
        <OwnMeal token={token} name={data.me && data.me.name} />
      </div>
    )
  }
  if (!data || !data.plan) return <div className="page narrow"><p className="muted">Loading…</p></div>
  if (params.get('screen') === 'kitchen') {
    return <KitchenScreen data={data} now={now} onLeave={() => setParams({})} />
  }
  const plan = data.plan
  const me = data.me
  // Whose jobs to show: the one picked, else this link's own cook, else everyone.
  const picked = params.get('chef')
  const chef = picked === 'all' ? null : picked || (me ? me.id : null)
  // Someone else's jobs, from a cook's own link. (The meal's link opened on one cook, ?chef=, reads as theirs.)
  const theirs = Boolean(me && chef && chef !== me.id)
  const mine = me && data.can_tick ? new Set(data.my_steps || []) : null
  const tick = (step, state) => act({ action: 'progress', step, state })
  const nowMin = minutesNow(plan.serve_at, now)
  const chefs = plan.chefs || []
  return (
    <div className="page narrow cook-page cooking">
      <section className="cook-bar">
        <div className="row">
          <div className="clock" aria-label="Time now">{clock(new Date(now))}</div>
          <div className="to-go"><strong>{data.name}</strong><br />On the table at {plan.ready_at || clockAt(plan.serve_at, 0)} · {data.guests} people</div>
        </div>
        <div className="who-tabs" role="group" aria-label="Whose jobs">
          {chefs.map((c) => (
            <button key={c.id} type="button" aria-pressed={chef === String(c.id)}
              onClick={() => setParams(me && String(c.id) === me.id ? {} : { chef: String(c.id) })}>
              {me && String(c.id) === me.id ? `${c.name} (me)` : c.name}
            </button>
          ))}
          <button type="button" aria-pressed={!chef} onClick={() => setParams(me ? { chef: 'all' } : {})}>Everyone</button>
        </div>
      </section>
      {chefs.filter((c) => !chef || String(c.id) === chef).map((c) => (
        <ChefNowNext key={c.id} plan={plan} chefId={c.id} nowMin={nowMin} notes={data.notes}
          onDone={mine && String(c.id) === me.id ? (step) => tick(step, 'done') : undefined} />
      ))}
      {actError && <p className="error" role="alert">{actError}</p>}
      {me && chef === me.id && (
        <section className={`card alerts${alert ? ' ringing' : ''}`}>
          {alert && <strong className="big" role="status">{alert}</strong>}
          {alertsOn ? (
            <div className="row-buttons">
              <span className="small">Alerts on: a beep and a buzz a minute before each of your jobs, and when it's due.
                {canWake ? ' The screen stays on while you cook.' : " This phone can't be kept awake, so keep the page on screen."}</span>
              <button type="button" className="link small" onClick={() => setAlertsOn(false)}>Turn off</button>
            </div>
          ) : (
            <button type="button" className="dark big" onClick={() => {
              unlockSound()
              if (navigator.vibrate) navigator.vibrate(50)
              setAlertsOn(true)
            }}>Turn on alerts</button>
          )}
        </section>
      )}
      {me && !data.can_tick && chef === me.id && (
        <p className="muted small">Once cooking starts, you can tick your jobs off here.</p>
      )}
      {mine && chef === me.id && (
        <section className="card my-ticks">
          <h3 style={{ margin: 0 }}>Tick off my jobs</h3>
          <StepChecklist plan={plan} nowMin={nowMin} only={mine} progress={tick} onPass={(step, name) => {
            if (window.confirm(`Pass "${name}" to someone else? It won't come back to you.`)) act({ action: 'cant', step })
          }} />
          <button type="button" className="primary big" onClick={() => {
            if (window.confirm('Work the plan out again from now, for everyone?')) act({ action: 'late' })
          }}>Running behind? Replan from now</button>
        </section>
      )}
      {mine && chef === me.id && <HelpOut data={data} plan={plan} act={act} />}
      {nowMin >= (plan.delay || 0) && <OwnMeal token={token} name={me && me.name} />}
      {mine && chef === me.id ? (
        <details className="more my-day-folded">
          <summary>My whole day, minute by minute</summary>
          <ChefLists plan={plan} only={chef} nowMin={nowMin} title="Your jobs" />
        </details>
      ) : (
        <section className="my-day">
          <h2>{chef ? (theirs ? 'All their jobs today' : 'All my jobs today') : "Everyone's jobs today"}</h2>
          {!chef && <p className="small"><button type="button" className="link" onClick={() => setParams({ screen: 'kitchen' })}>
            Show as a kitchen screen</button> <span className="muted">for a tablet or TV on the counter</span></p>}
          {plan.day_before && plan.day_before.length > 0 && (
            <p className="muted small">Done ahead: {plan.day_before.map((d) => d.dish_name).join(', ')}.</p>
          )}
          <ChefLists plan={plan} only={chef} nowMin={nowMin} title={chef && !theirs ? 'Your jobs' : null} />
        </section>
      )}
    </div>
  )
}
