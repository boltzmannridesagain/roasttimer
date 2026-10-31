import { useEffect, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { get } from '../lib/api.js'
import { clock, clockAt } from '../lib/time.js'
import { minutesNow, useNow } from '../lib/live.js'
import ChefNowNext from '../components/ChefNowNext.jsx'
import ChefLists from '../components/ChefLists.jsx'

// What a cook sees from their shared link: read-only, no login, refreshes itself.
export default function CookPage() {
  const { token } = useParams()
  const [params, setParams] = useSearchParams()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const now = useNow(15000)

  useEffect(() => {
    const load = () => get(`cook/${token}`).then(setData).catch((e) => setError(e.message))
    load()
    const id = setInterval(load, 30000)
    return () => clearInterval(id)
  }, [token])

  if (error) return <div className="page narrow"><p className="error">{error}</p></div>
  if (!data || !data.plan) return <div className="page narrow"><p className="muted">Loading…</p></div>
  const plan = data.plan
  const chef = params.get('chef')
  const nowMin = minutesNow(plan.serve_at, now)
  const chefs = plan.chefs || []
  return (
    <div className="page narrow cook-page cooking">
      <section className="cook-bar">
        <div className="row">
          <div className="clock" aria-label="Time now">{clock(new Date(now))}</div>
          <div className="to-go"><strong>{data.name}</strong><br />On the table at {plan.ready_at || clockAt(plan.serve_at, 0)} · {data.guests} people</div>
        </div>
        <div className="who-tabs" role="group" aria-label="Who are you?">
          {chefs.map((c) => (
            <button key={c.id} type="button" aria-pressed={chef === String(c.id)} onClick={() => setParams({ chef: String(c.id) })}>{c.name}</button>
          ))}
          <button type="button" aria-pressed={!chef} onClick={() => setParams({})}>Everyone</button>
        </div>
      </section>
      {chefs.filter((c) => !chef || String(c.id) === chef).map((c) => (
        <ChefNowNext key={c.id} plan={plan} chefId={c.id} nowMin={nowMin} />
      ))}
      <section className="my-day">
        <h2>{chef ? 'All my jobs today' : "Everyone's jobs today"}</h2>
        {plan.day_before && plan.day_before.length > 0 && (
          <p className="muted small">Done ahead: {plan.day_before.map((d) => d.dish_name).join(', ')}.</p>
        )}
        <ChefLists plan={plan} only={chef} nowMin={nowMin} title={chef ? 'Your jobs' : null} />
      </section>
    </div>
  )
}
