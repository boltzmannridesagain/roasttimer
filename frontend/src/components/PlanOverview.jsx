import { useState } from 'react'
import { Link } from 'react-router-dom'
import { clock, clockAt, day, duration, quantity } from '../lib/time.js'
import { statusOf } from '../lib/status.js'
import { bigMoments, effortLine, lastServe, phases, stepKinds } from '../lib/plan.js'
import { Alert, Bulb, Check, Cup, Knife, Oven, Pan, Plate } from './Icons.jsx'
import CookLinks from './CookLinks.jsx'

const MOMENT_ICON = { oven: Oven, heat: Oven, hob: Pan, counter: Knife, serve: Plate, rest: Knife, microwave: Oven, other: Pan }
const MOMENT_DOT = { oven: 'oven', heat: 'oven', microwave: 'oven', hob: 'hob', other: 'hob', counter: 'counter', rest: 'counter', serve: 'serve' }
const PART = { start: 'start', finish: 'finish', check: 'check' }

function courseName(meal, dish) {
  const course = (meal.courses || []).find((c) => c.id === dish.course)
  return course ? course.name.toLowerCase() : ''
}
const HEADLINE = {
  impossible: "This plan can't be done as it stands.",
  late: "This can't all be ready on time. Here's the nearest plan.",
  stretched: 'This works, but some food is ready early and needs keeping warm.',
}

function Hero({ meal, plan }) {
  const status = statusOf(plan.status)
  const ready = plan.ready_at || clockAt(plan.serve_at, 0)
  const moments = bigMoments(plan, stepKinds(meal))
  const courses = plan.courses || []
  return (
    <section className="card hero">
      <div className="hero-top">
        <div>
          <span className="eyebrow">{day(meal.serve_at)} · {meal.guests} people</span>
          <h2>{courses.length ? `First course at ${ready}` : `On the table at ${ready}`}</h2>
          {courses.length > 0 && (
            <p className="courses-line">{courses.map((c) => `${c.name} ${clockAt(plan.serve_at, c.at + (plan.delay || 0))}`).join(' · ')}</p>
          )}
          {plan.status !== 'impossible' && (
            <p className="lede">Start at <strong>{clockAt(plan.serve_at, plan.start)}</strong>. About {duration(lastServe(plan) - plan.start)}, {effortLine(plan)}.</p>
          )}
        </div>
        {status && <span className={`chip ${status.chip}`}>{plan.status === 'planned' && <Check width="16" height="16" />}{status.label}</span>}
      </div>
      {moments.length > 1 && (
        <div>
          <span className="eyebrow">The big moments</span>
          <div className="moments" style={{ marginTop: 10 }}>
            {moments.map((m, i) => {
              const Icon = MOMENT_ICON[m.kind] || Knife
              return (
                <div className="moment" key={i}>
                  <span className={`dot ${MOMENT_DOT[m.kind] || 'counter'}`}><Icon /></span>
                  <strong>{clockAt(plan.serve_at, m.at)}</strong>
                  <span>{m.text}</span>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </section>
  )
}

function Notes({ plan, actions }) {
  const decide = ['stretched', 'late', 'impossible'].includes(plan.status)
  const gentle = plan.problems.filter((p) => !decide || p.kind === 'skill')
  const serious = decide ? plan.problems.filter((p) => p.kind !== 'skill') : []
  const early = (plan.explanation || []).filter((e) => e.kind === 'early')
  return (
    <>
      {decide && (
        <section className="tip decide" role="status">
          <Alert />
          <div>
            <p><strong>{HEADLINE[plan.status]}</strong></p>
            {serious.map((p, i) => <p key={i}>{p.message}{p.suggestion && <span className="suggest"> {p.suggestion}</span>}</p>)}
            {(plan.suggestions || []).map((s, i) => (
              <p key={`s${i}`} className="fix">
                <strong>{s.text}</strong>{' '}
                {actions && actions.makeAhead && (
                  <button type="button" className="primary" onClick={() => actions.makeAhead(s.dishes)}>
                    Make {s.names.length > 1 ? 'them' : 'it'} ahead
                  </button>
                )}
              </p>
            ))}
            <p className="suggest">Ask your sous-chef to sort it, or change things in Edit meal.</p>
          </div>
        </section>
      )}
      {[...gentle.map((p) => p.message + (p.suggestion ? ` ${p.suggestion}` : '')), ...early.map((e) => e.text)].map((text, i) => (
        <section className="tip" key={i}><Bulb /><p><strong>Good to know:</strong> {text}</p></section>
      ))}
    </>
  )
}

function Phase({ phase, plan, youName }) {
  const [all, setAll] = useState(false)
  const shown = all ? phase.items : phase.items.slice(0, 6)
  return (
    <section className={`card phase${phase.busy ? ' busy' : ''}`}>
      <div className="phase-head">
        <h3>{phase.title}</h3>
        <span className="muted">
          {clockAt(plan.serve_at, phase.start)} – {clockAt(plan.serve_at, phase.end)}
          {phase.cooks.length > 0 && ` · ${phase.cooks.join(' and ')}`}{phase.busy && ' · the busy bit'}
        </span>
      </div>
      <div className="phase-steps">
        {shown.map((item, i) => [
          <time key={`t${i}`}>{clockAt(plan.serve_at, item.at)}</time>,
          <span key={`n${i}`} className={item.reminder ? 'reminder' : ''}>
            {item.name}{PART[item.part] && <span className="part"> ({PART[item.part]})</span>}
            {item.unskilled && <span className="tag warn">not ticked for this</span>}
          </span>,
          item.chef
            ? <span key={`c${i}`} className={`chip ${item.chef === youName ? 'you' : 'other'}`}>{item.chef}</span>
            : <span key={`c${i}`} />,
        ])}
      </div>
      {phase.items.length > 6 && (
        <button type="button" className="link" onClick={() => setAll(!all)}>{all ? 'Show fewer' : `Show all ${phase.items.length}`}</button>
      )}
      {phase.quietUntil !== undefined && (
        <div className="breather"><Cup /><span><strong>{clockAt(plan.serve_at, phase.end)} – {clockAt(plan.serve_at, phase.quietUntil)}:</strong> nothing to do. Time for a cup of tea.</span></div>
      )}
    </section>
  )
}

function DayBefore({ plan }) {
  const list = plan.day_before || []
  if (!list.length) return null
  return (
    <section className="card phase">
      <div className="phase-head">
        <h3>Done ahead</h3>
        <span className="muted">About {duration(list.reduce((a, d) => a + d.minutes, 0))} · <Link to="edit">change</Link></span>
      </div>
      <div className="phase-steps">
        {list.flatMap((d) => d.steps.map((s) => [
          <time key={`t${s.step}`}>{duration(s.duration)}</time>,
          <span key={`n${s.step}`}>{d.dish_name}: {s.name}</span>,
          <span key={`c${s.step}`} />,
        ]))}
      </div>
    </section>
  )
}

function SideCards({ meal, plan }) {
  return (
    <div className="side-cards">
      <section className="card">
        <div className="phase-head"><h3 style={{ margin: 0 }}>On the menu</h3><Link to="edit">Change</Link></div>
        <div className="menu-list" style={{ marginTop: 10 }}>
          {meal.dishes.map((d) => [<span key={`n${d.id}`}>{d.name}{courseName(meal, d) && <small className="muted"> · {courseName(meal, d)}</small>}</span>,
            <span key={`q${d.id}`}>{quantity(d.quantity, d.unit)}</span>])}
        </div>
        <p style={{ margin: '12px 0 0' }}><Link to="shopping">Shopping list</Link></p>
      </section>
      <section className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <h3 style={{ margin: 0 }}>Who's cooking</h3>
        {(plan.chefs || []).map((c, i) => {
          const entry = meal.chefs.find((m) => String(m.chef) === String(c.id))
          const from = entry && entry.windows.length && entry.windows[0].from ? clock(new Date(entry.windows[0].from)) : null
          return (
            <div className="person" key={c.id}>
              <span className={`avatar${i % 3 === 1 ? ' teal' : i % 3 === 2 ? ' sage' : ''}`} aria-hidden="true">{c.name.slice(0, 1)}</span>
              <div><strong>{c.name}</strong><small>{from ? `From ${from} · ` : ''}{c.minutes} minutes of jobs</small></div>
            </div>
          )
        })}
        <CookLinks meal={meal} chefs={plan.chefs || []} />
        <Link to="cook" className="button dark">Start cooking</Link>
      </section>
    </div>
  )
}

export default function PlanOverview({ meal, actions }) {
  const plan = meal.plan
  if (!meal.dishes.length) {
    return (
      <section className="card">
        <h2 style={{ marginTop: 0 }}>Nothing on the menu yet</h2>
        <p className="lede">Tell your sous-chef what you're cooking, or <Link to="edit">add dishes yourself</Link>.</p>
      </section>
    )
  }
  if (!plan) return <p className="muted">Working out the plan…</p>
  const youName = plan.chefs && plan.chefs[0] ? plan.chefs[0].name : null
  const list = phases(plan)
  return (
    <>
      <Hero meal={meal} plan={plan} />
      <Notes plan={plan} actions={actions} />
      <DayBefore plan={plan} />
      {list.length > 0 && (
        <section style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="phase-head"><h2 style={{ margin: 0 }}>What happens when</h2><Link to="timeline">See the full timeline</Link></div>
          {list.map((p, i) => <Phase key={i} phase={p} plan={plan} youName={youName} />)}
        </section>
      )}
      <SideCards meal={meal} plan={plan} />
      <Link to="timeline" className="card timeline-teaser">
        <div className="teaser-bars" aria-hidden="true">
          <span style={{ width: '60%', marginLeft: '20%', background: 'var(--oven)' }} />
          <span style={{ width: '30%', marginLeft: '40%', background: 'var(--hob)' }} />
          <span style={{ width: '25%', marginLeft: '70%', background: 'var(--oven)' }} />
          <span style={{ width: '12%', marginLeft: '5%', background: 'var(--counter)' }} />
        </div>
        <div style={{ flex: '1 1 260px' }}><h3 style={{ margin: 0 }}>Full timeline</h3><span className="muted">Every dish, every step and what the oven is doing, on one chart.</span></div>
        <strong style={{ color: 'var(--accent-text)' }}>Open</strong>
      </Link>
    </>
  )
}
