import { useCallback, useEffect, useState } from 'react'
import { NavLink, Route, Routes, useLocation, useNavigate, useParams } from 'react-router-dom'
import { del, get, patch, post } from '../lib/api.js'
import { clock, day } from '../lib/time.js'
import MealEditor from '../components/MealEditor.jsx'
import PlanOverview from '../components/PlanOverview.jsx'
import TimelineView from '../components/TimelineView.jsx'
import Shopping from '../components/Shopping.jsx'
import ChatPanel from '../components/ChatPanel.jsx'
import CookingDay from '../components/CookingDay.jsx'

// Runs an edit, then rebuilds the plan, so the plan always matches what's on screen.
export function useMeal(mealId) {
  const [meal, setMeal] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const replan = useCallback(async () => {
    setMeal(await post(`meals/${mealId}/plan`))
  }, [mealId])

  useEffect(() => {
    get(`meals/${mealId}`).then((m) => {
      setMeal(m)
      if (m.plan_stale && m.dishes.length) replan().catch((e) => setError(e.message))
    }).catch((e) => setError(e.message))
  }, [mealId, replan])

  const run = useCallback(async (request) => {
    setBusy(true)
    setError(null)
    try {
      const updated = await request()
      setMeal(updated)
      if (updated && updated.plan_stale) setMeal(await post(`meals/${mealId}/plan`))
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }, [mealId])

  const actions = {
    meal: (data) => run(() => patch(`meals/${mealId}`, data)),
    addDish: (dish, quantity) => run(() => post(`meals/${mealId}/dishes`, { dish, quantity })),
    dish: (id, data) => run(() => patch(`meal-dishes/${id}`, data)),
    removeDish: (id) => run(() => del(`meal-dishes/${id}`)),
    addStep: (dishId, data) => run(() => post(`meal-dishes/${dishId}/steps`, data)),
    step: (id, data) => run(() => patch(`meal-steps/${id}`, data)),
    removeStep: (id) => run(() => del(`meal-steps/${id}`)),
    replan: () => run(() => post(`meals/${mealId}/plan`)),
    cooking: (action) => run(() => post(`meals/${mealId}/cooking`, { action })),
    progress: (step, state) => run(() => post(`meal-steps/${step}/progress`, { state })),
    applyTemplate: (template) => run(() => post(`meals/${mealId}/template`, { template })),
    setChef: (chef, windows) => run(() => post(`meals/${mealId}/chefs`, { chef, windows })),
    removeChef: (chef) => run(() => del(`meals/${mealId}/chefs/${chef}`)),
    newLink: (chef) => run(() => post(`meals/${mealId}/chefs/${chef}/link`)),
    addCourse: (data) => run(() => post(`meals/${mealId}/courses`, data)),
    addExtra: (dishId, data) => run(() => post(`meal-dishes/${dishId}/extras`, data)),
    removeExtra: (id) => run(() => del(`extras/${id}`)),
    makeAhead: (dishIds) => run(async () => {
      let updated = null
      for (const id of dishIds) updated = await patch(`meal-dishes/${id}`, { made_ahead: true })
      return updated
    }),
    course: (id, data) => run(() => patch(`courses/${id}`, data)),
    removeCourse: (id) => run(() => del(`courses/${id}`)),
    set: setMeal,
  }
  return { meal, error, busy, actions, setError }
}

export default function MealPage() {
  const { mealId } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  // A question typed on the home page is sent once. It's then cleared from the browser's history entry,
  // or reloading the page would send it again.
  const [firstMessage] = useState(() => (location.state && location.state.ask) || null)
  useEffect(() => {
    if (location.state && location.state.ask) navigate(location.pathname, { replace: true, state: null })
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const { meal, error, busy, actions } = useMeal(mealId)
  if (!meal) return <div className="page">{error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>}</div>
  return (
    <div className="page meal-layout">
      <div className="meal-page">
      <div className="meal-head">
        <div>
          <h1>{meal.name}</h1>
          <p className="muted">{day(meal.serve_at)} · on the table at {clock(new Date(meal.serve_at))} · {meal.guests} people</p>
        </div>
        <nav className="tabs" aria-label="This meal">
          <NavLink to="" end>Plan</NavLink>
          <NavLink to="timeline">Timeline</NavLink>
          <NavLink to="edit">Edit meal</NavLink>
          <NavLink to="shopping">Shopping</NavLink>
          <NavLink to="cook">Cook</NavLink>
        </nav>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {busy && <p className="busy" aria-live="polite">Updating the plan…</p>}
      <Routes>
        <Route index element={<PlanOverview meal={meal} actions={actions} />} />
        <Route path="timeline" element={<TimelineView meal={meal} actions={actions} />} />
        <Route path="edit" element={<MealEditor meal={meal} actions={actions} />} />
        <Route path="shopping" element={<Shopping meal={meal} />} />
        <Route path="cook" element={<CookingDay meal={meal} actions={actions} />} />
      </Routes>
      </div>
      <ChatPanel meal={meal} onMeal={actions.set} firstMessage={firstMessage} />
    </div>
  )
}
