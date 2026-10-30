import { useEffect, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { get } from '../lib/api.js'
import { clock, clockAt } from '../lib/time.js'
import { minutesNow, useNow } from '../lib/live.js'
import ChefNowNext from '../components/ChefNowNext.jsx'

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
  return (
    <div className="page narrow cook-page">
      <div className="cooking-head">
        <div className="clock">{clock(new Date(now))}</div>
        <div>
          <h1>{data.name}</h1>
          <p className="muted">Serve at {plan.ready_at || clockAt(plan.serve_at, 0)} · {data.guests} people</p>
        </div>
      </div>
      <label className="field">Who are you?
        <select value={chef || ''} onChange={(e) => setParams(e.target.value ? { chef: e.target.value } : {})}>
          <option value="">Everyone</option>
          {(plan.chefs || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
      </label>
      {(plan.chefs || []).filter((c) => !chef || String(c.id) === chef).map((c) => (
        <ChefNowNext key={c.id} plan={plan} chefId={c.id} nowMin={nowMin} />
      ))}
    </div>
  )
}
