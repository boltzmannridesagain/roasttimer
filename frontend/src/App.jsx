import { NavLink, Route, Routes } from 'react-router-dom'
import { HouseholdProvider, useHousehold } from './lib/household.jsx'
import Meals from './pages/Meals.jsx'
import MealPage from './pages/MealPage.jsx'
import Kitchen from './pages/Kitchen.jsx'
import Chefs from './pages/Chefs.jsx'
import Recipes from './pages/Recipes.jsx'
import DishPage from './pages/DishPage.jsx'
import CookPage from './pages/CookPage.jsx'

function Account() {
  const { household } = useHousehold()
  if (!household) return null
  if (household.user) {
    const csrf = document.cookie.match(/csrftoken=([^;]+)/)
    return (
      <form method="post" action="/logout/" className="account">
        <input type="hidden" name="csrfmiddlewaretoken" value={csrf ? csrf[1] : ''} />
        <span>{household.user.name || household.user.username}</span>
        <button type="submit" className="link">Log out</button>
      </form>
    )
  }
  return (
    <div className="account">
      <span className="muted">Guest</span>
      <a href="/login/">Log in</a>
      <a href="/signup/">Sign up</a>
    </div>
  )
}

export default function App() {
  return (
    <HouseholdProvider>
      <header className="topbar">
        <NavLink to="/" className="brand">Roast Timer</NavLink>
        <nav>
          <NavLink to="/" end>Meals</NavLink>
          <NavLink to="/kitchen">Kitchen</NavLink>
          <NavLink to="/chefs">Chefs</NavLink>
          <NavLink to="/recipes">Recipes</NavLink>
        </nav>
        <Account />
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Meals />} />
          <Route path="/meals/:mealId/*" element={<MealPage />} />
          <Route path="/kitchen" element={<Kitchen />} />
          <Route path="/chefs" element={<Chefs />} />
          <Route path="/recipes" element={<Recipes />} />
          <Route path="/recipes/:dishId" element={<DishPage />} />
          <Route path="/cook/:token" element={<CookPage />} />
          <Route path="*" element={<p className="page">Page not found.</p>} />
        </Routes>
      </main>
    </HouseholdProvider>
  )
}
