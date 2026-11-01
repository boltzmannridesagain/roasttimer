import { useEffect, useState } from 'react'
import { get } from '../lib/api.js'

// What to search for at a supermarket: the name without notes in brackets ("Baked beans (415 g tins)" -> "Baked beans").
export function searchTerm(name) {
  return name.replace(/\s*\([^)]*\)/g, '').trim()
}

// Sainsbury's own list search: one results page with a tab for each item, where the shopper taps Add. The same
// list rides along after "#roasttimer=", so the Roast Timer extension (a test), if installed, adds them by itself.
export function sainsburysLink(meal, items) {
  const list = items.map((i) => ({ name: i.name, shown: i.shown, search: searchTerm(i.name), amount: i.amount, unit: i.unit }))
  const first = list.length ? list[0].search : ''
  const all = list.map((i) => i.search.replace(/,/g, ' ')).join(',')
  return `https://www.sainsburys.co.uk/groceries/search?searchTerm=${encodeURIComponent(first)}&searchList=${encodeURIComponent(all)}`
    + `#roasttimer=${encodeURIComponent(JSON.stringify({ meal: meal.name, items: list,
      check: meal.share_token ? { url: `${window.location.origin}/api/basket-check`, token: meal.share_token } : undefined }))}`
}

// The meal's shopping list, from each dish's ingredients at its quantity.
const SAINSBURYS_LOGO = 'https://upload.wikimedia.org/wikipedia/commons/d/d7/Sainsbury%27s_Logo.svg'

// The meal's shopping list, from each dish's ingredients at its quantity plus anything added for this meal. Each
// item can be left out of the basket (cupboard staples start left out); "Build my basket" takes the rest to Sainsbury's.
export default function Shopping({ meal }) {
  const [items, setItems] = useState(null)
  const [error, setError] = useState(null)
  const [leftOut, setLeftOut] = useState(null)
  useEffect(() => {
    get(`meals/${meal.id}/shopping`).then((list) => {
      setItems(list)
      setLeftOut(new Set(list.filter((i) => i.staple).map(key)))
    }).catch((e) => setError(e.message))
  }, [meal.id, meal.updated_at])
  if (error) return <p className="error">{error}</p>
  if (!items || !leftOut) return <p className="muted">Loading…</p>
  if (!items.length) return <p className="muted">Add some dishes to see what to buy.</p>
  const toggle = (i) => {
    const next = new Set(leftOut)
    if (next.has(key(i))) next.delete(key(i)); else next.add(key(i))
    setLeftOut(next)
  }
  const buying = items.filter((i) => !leftOut.has(key(i)))
  const row = (i) => (
    <li key={key(i)} className={leftOut.has(key(i)) ? 'left-out' : undefined}>
      <label>
        <input type="checkbox" checked={!leftOut.has(key(i))} onChange={() => toggle(i)} aria-label={`Buy ${i.name}`} />
        {' '}<strong>{i.shown}</strong> {i.name}
        {i.extra && <span className="tag extra">your extra</span>}
      </label>
      <span className="muted"> · {i.dishes.join(', ')}</span>
    </li>
  )
  const staples = items.filter((i) => i.staple)
  return (
    <div className="shopping card">
      <h2 style={{ marginTop: 0 }}>Shopping list</h2>
      <p className="muted">For {meal.guests} people. Amounts are rounded up. Untick anything you already have.</p>
      <ul className="shopping-list">{items.filter((i) => !i.staple).map(row)}</ul>
      {staples.length > 0 && (
        <>
          <h3 className="staples-head">You probably have these</h3>
          <ul className="shopping-list">{staples.map(row)}</ul>
        </>
      )}
      <div className="basket-row">
        <a className="sainsburys-button" href={sainsburysLink(meal, buying)} target="_blank" rel="noreferrer"
          aria-disabled={!buying.length} onClick={(e) => { if (!buying.length) e.preventDefault() }}>
          <img src={SAINSBURYS_LOGO} alt="Sainsbury's" />
          <span>Build my basket <small>{buying.length} {buying.length === 1 ? 'item' : 'items'}</small></span>
        </a>
        <button type="button" onClick={() => window.print()}>Print</button>
      </div>
    </div>
  )
}

const key = (i) => `${i.name}|${i.unit}`
