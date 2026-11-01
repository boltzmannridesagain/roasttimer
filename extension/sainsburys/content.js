// Roast Timer's "Send to Sainsbury's" (a test). Roast Timer opens Sainsbury's search with the shopping list in the
// address after "#roasttimer=". This script, running only on sainsburys.co.uk in the shopper's own browser, keeps
// that list and works through it: search for an item, press "Add" on the top result (skipping sponsored ones), wait,
// then the next item. Nothing leaves the browser, and Roast Timer never sees the shopper's login.
// It uses the site's own buttons, so it stops working if Sainsbury's changes its page; see ADD and SEARCH below.

const KEY = 'roasttimer'
const ADD = 'button[data-testid="gw-add-to-basket"]'
const SEARCH = (term) => `https://www.sainsburys.co.uk/groceries/search?searchTerm=${encodeURIComponent(term)}`
const TROLLEY = 'https://www.sainsburys.co.uk/gol-ui/trolley'
const WAIT_FOR_RESULTS = 15000
const PAUSE = () => 1500 + Math.random() * 1500 // Unhurried, like a person, and kind to their servers.

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const load = () => new Promise((r) => chrome.storage.local.get(KEY, (v) => r(v[KEY] || null)))
const save = (state) => new Promise((r) => chrome.storage.local.set({ [KEY]: state }, r))

// A new list arrives in the address. Take it before the page's own code tidies the address away.
const incoming = (() => {
  const m = location.hash.match(/#roasttimer=(.+)$/)
  if (!m) return null
  try {
    return JSON.parse(decodeURIComponent(m[1]))
  } catch (e) {
    return null
  }
})()

async function start() {
  if (incoming && Array.isArray(incoming.items)) {
    history.replaceState(null, '', location.pathname + location.search)
    await save({ meal: incoming.meal || 'Roast Timer', items: incoming.items, i: 0, done: [], running: true })
  }
  const state = await load()
  if (!state) return
  await whenReady()
  panel(state)
  if (state.running) run(state)
}

function whenReady() {
  return document.readyState === 'loading' ? new Promise((r) => document.addEventListener('DOMContentLoaded', r)) : Promise.resolve()
}

async function run(state) {
  while (state.running && state.i < state.items.length) {
    const item = state.items[state.i]
    const want = SEARCH(item.search)
    if (!(location.pathname === '/groceries/search' && new URLSearchParams(location.search).get('searchTerm') === item.search)) {
      state.tries = (state.tries || 0) + 1
      if (state.tries <= 2) {
        await save(state)
        location.href = want // The page reloads; this script carries on from the saved state.
        return
      }
      // The search didn't open where expected (the site may have changed): don't loop, move on.
      state.done.push({ ...item, status: 'not found' })
      state.i += 1
      state.tries = 0
      await save(state)
      continue
    }
    state.tries = 0
    const buttons = await waitFor(() => [...document.querySelectorAll(ADD)].filter((b) => b.offsetParent !== null), WAIT_FOR_RESULTS)
    let outcome
    if (!buttons.length) {
      outcome = { ...item, status: 'not found' }
    } else {
      const button = buttons.find((b) => !/^Add Featured/i.test(b.getAttribute('aria-label') || '')) || buttons[0]
      const product = (button.getAttribute('aria-label') || '').replace(/^Add (Featured, )?(Nectar Price, )?/i, '').replace(/ to basket$/i, '')
      button.click()
      await sleep(2500)
      if (needsLogin()) {
        state.running = false
        state.message = 'Log in to Sainsbury\'s in this tab, then press Resume.'
        await save(state)
        panel(state)
        return
      }
      outcome = { ...item, status: 'added', product }
    }
    state.done.push(outcome)
    state.i += 1
    await save(state)
    panel(state)
    await sleep(PAUSE())
  }
  if (state.i >= state.items.length) {
    state.running = false
    state.message = 'All done. Check the basket: amounts are one of each, so adjust anything you need more of.'
    await save(state)
    panel(state)
  }
}

function needsLogin() {
  if (/login|logon|signin/i.test(location.href)) return true
  const dialog = document.querySelector('[role="dialog"]')
  return !!(dialog && /log ?in|sign ?in/i.test(dialog.textContent || ''))
}

async function waitFor(find, ms) {
  const until = Date.now() + ms
  while (Date.now() < until) {
    const found = find()
    if (found.length) return found
    await sleep(300)
  }
  return []
}

// A small panel in the corner: what's happening, what's been added, Stop and Resume.
function panel(state) {
  let box = document.getElementById('roasttimer-panel')
  if (!box) {
    box = document.createElement('div')
    box.id = 'roasttimer-panel'
    box.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:2147483647;width:320px;max-height:60vh;overflow:auto;'
      + 'background:#fff;color:#263229;border:2px solid #C24A2F;border-radius:14px;padding:12px 14px;'
      + 'font:14px/1.4 system-ui,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.18)'
    document.body.appendChild(box)
  }
  box.replaceChildren()
  const title = document.createElement('strong')
  title.textContent = `Roast Timer · ${state.meal}`
  const status = document.createElement('div')
  const current = state.items[state.i]
  status.textContent = state.message || (state.running && current
    ? `Adding ${state.i + 1} of ${state.items.length}: ${current.name}…`
    : `Stopped at ${state.i} of ${state.items.length}.`)
  status.style.margin = '6px 0'
  const list = document.createElement('ol')
  list.style.cssText = 'margin:6px 0;padding-left:18px'
  for (const d of state.done) {
    const li = document.createElement('li')
    li.textContent = d.status === 'added' ? `${d.shown} ${d.name} → ${d.product}` : `${d.shown} ${d.name}: not found`
    if (d.status !== 'added') li.style.color = '#B3261E'
    list.appendChild(li)
  }
  const buttons = document.createElement('div')
  buttons.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap;margin-top:8px'
  const button = (text, onClick) => {
    const b = document.createElement('button')
    b.textContent = text
    b.style.cssText = 'border:1px solid #C24A2F;background:#fff;color:#C24A2F;border-radius:999px;padding:4px 12px;cursor:pointer;font:inherit'
    b.onclick = onClick
    buttons.appendChild(b)
  }
  if (state.running) {
    button('Stop', async () => { state.running = false; state.message = ''; await save(state); panel(state) })
  } else if (state.i < state.items.length) {
    button('Resume', async () => { state.running = true; state.message = ''; await save(state); panel(state); run(state) })
  }
  if (!state.running) {
    button('Go to basket', () => { location.href = TROLLEY })
    button('Close', async () => { await new Promise((r) => chrome.storage.local.remove(KEY, r)); box.remove() })
  }
  box.append(title, status, list, buttons)
}

start()
