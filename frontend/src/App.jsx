import { NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { HouseholdProvider, useHousehold } from './lib/household.jsx'
import Meals from './pages/Meals.jsx'
import MealPage from './pages/MealPage.jsx'
import Kitchen from './pages/Kitchen.jsx'
import Chefs from './pages/Chefs.jsx'
import Recipes from './pages/Recipes.jsx'
import DishPage from './pages/DishPage.jsx'
import CookPage from './pages/CookPage.jsx'
import AccountPage from './pages/AccountPage.jsx'
import Logo from './components/Logo.jsx'
import ThemeSwitch from './components/ThemeSwitch.jsx'

function Account() {
  const { household } = useHousehold()
  if (!household) return null
  if (household.user) {
    const csrf = document.cookie.match(/csrftoken=([^;]+)/)
    return (
      <form method="post" action="/accounts/logout/" className="account">
        <input type="hidden" name="csrfmiddlewaretoken" value={csrf ? csrf[1] : ''} />
        <NavLink to="/account" className="account-link">
          <span className="avatar" aria-hidden="true">{(household.user.name || household.user.email || '?').slice(0, 1).toUpperCase()}</span>
          <span>{household.user.name || household.user.email}</span>
        </NavLink>
        <button type="submit" className="link">Log out</button>
      </form>
    )
  }
  return (
    <div className="account">
      <span className="muted">Guest</span>
      <a href="/accounts/login/">Log in</a>
      <a href="/accounts/signup/">Sign up</a>
    </div>
  )
}

export default function App() {
  // A cook's shared page is for someone who was only sent a link: no menu or account, just the brand and the switch.
  const shared = useLocation().pathname.startsWith('/cook/')
  return (
    <HouseholdProvider skip={shared}>
      <header className="topbar">
        <div className="topbar-inner">
          <NavLink to="/" className="brand"><Logo /> Roast Timer</NavLink>
          {shared ? <span style={{ flex: 1 }} /> : <nav aria-label="Main">
            <NavLink to="/" end>My meals</NavLink>
            <NavLink to="/kitchen">My kitchen</NavLink>
            <NavLink to="/chefs">Who cooks</NavLink>
            <NavLink to="/recipes">Recipes</NavLink>
          </nav>}
          <ThemeSwitch />
          {!shared && <Account />}
        </div>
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
          <Route path="/account" element={<AccountPage />} />
          <Route path="*" element={<p className="page">Page not found.</p>} />
        </Routes>
      </main>
    </HouseholdProvider>
  )
}
