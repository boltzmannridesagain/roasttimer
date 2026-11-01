// Roast Timer's "Send to Sainsbury's" (a test). Roast Timer opens Sainsbury's search with the shopping list in the
// address after "#roasttimer=". This script, running only on sainsburys.co.uk in the shopper's own browser, keeps
// that list and works through it: search for an item, press "Add" on the top result (skipping sponsored ones), wait,
// then the next item. Nothing leaves the browser, and Roast Timer never sees the shopper's login.
// It uses the site's own buttons, so it stops working if Sainsbury's changes its page; see ADD and SEARCH below.

const KEY = 'roasttimer'
const ADD = 'button[data-testid="gw-add-to-basket"]'
const IN_BASKET = '[data-testid="gw-product-card-item-quantity"]' // A product's quantity counter: it's in the basket.
// Sainsbury's list search: the same results page with a tab for every item on the list, so the shopper can see the
// whole list and where it's got to. Each tab is a full page load (about 2.5 s), the floor for each item.
const SEARCH = (term, list) => `https://www.sainsburys.co.uk/groceries/search?searchTerm=${encodeURIComponent(term)}`
  + (list ? `&searchList=${encodeURIComponent(list)}` : '')
const TROLLEY = 'https://www.sainsburys.co.uk/gol-ui/trolley'
const WAIT_FOR_RESULTS = 15000
const PAUSE = () => 500 + Math.random() * 500 // A short, human-sized gap between items.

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
    await save({ meal: incoming.meal || 'Roast Timer', items: incoming.items, i: 0, done: [], running: true, began: Date.now(),
                 check: incoming.check || null, fixes: null, f: 0 })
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
    const want = SEARCH(item.search, state.items.map((x) => x.search.replace(/,/g, ' ')).join(','))
    const here = (new URLSearchParams(location.search).get('searchTerm') || '').toLowerCase()
    if (!(location.pathname === '/groceries/search' && here === item.search.toLowerCase())) {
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
    const visible = () => [...document.querySelectorAll(ADD)].filter((b) => b.offsetParent !== null)
    await waitFor(visible, WAIT_FOR_RESULTS)
    await sleep(300) // Let the page settle so the list of results is complete.
    const buttons = visible()
    const inBasket = () => document.querySelectorAll(IN_BASKET).length
    let outcome
    if (alreadyInBasket(item)) {
      // Something from this search is already in the basket (added before, or by the shopper): don't add another.
      outcome = { ...item, status: 'already in basket' }
    } else if (!buttons.length) {
      outcome = { ...item, status: 'not found' }
    } else {
      const button = choose(buttons, item)
      const product = productName(button)
      const before = inBasket()
      button.click()
      const added = (await waitFor(() => (inBasket() > before ? [true] : []), 6000)).length > 0
      const packs = added ? packsNeeded(product, item) : 1
      const got = packs > 1 ? await topUp(product, packs) : 1
      if (!added && /login|logon|signin/i.test(location.href)) {
        state.running = false
        state.message = 'Log in to Sainsbury\'s in this tab, then press Resume.'
        await save(state)
        panel(state)
        return
      }
      const options = buttons.filter((b) => !paid(b)).map(productName).filter((n) => n !== product).slice(0, 8)
      outcome = added ? { ...item, status: 'added', product, packs: got, options } : { ...item, status: 'not added', product }
    }
    state.done.push(outcome)
    state.i += 1
    await save(state)
    panel(state)
    await sleep(PAUSE())
  }
  if (state.running && state.i >= state.items.length && state.check && state.fixes === null) {
    await askForCheck(state)
  }
  while (state.running && state.fixes && state.f < state.fixes.length) {
    if (!(await swapNext(state))) return // Navigating to the next swap; carried on from the saved state.
  }
  if (state.i >= state.items.length && (!state.fixes || state.f >= state.fixes.length)) {
    state.running = false
    const seconds = state.began ? Math.round((Date.now() - state.began) / 1000) : null
    state.message = `All done${seconds ? ` in ${seconds} seconds` : ''}. Check the basket: amounts are one of each, so adjust anything you need more of.`
    await save(state)
    panel(state)
  }
}

// "Add Featured, Nectar Price, Sainsbury's Plain Flour 1.5kg to basket" -> "Sainsbury's Plain Flour 1.5kg".
function productName(button) {
  return (button.getAttribute('aria-label') || '')
    .replace(/^Add /i, '').replace(/ to basket$/i, '')
    .replace(/^((Featured|Sponsored|Nectar Price|New|Offer)\s*,\s*)+/i, '')
}

const paid = (button) => /^Add (Featured|Sponsored)\b/i.test(button.getAttribute('aria-label') || '')

// A pack size from a product name, in grams or millilitres: "1.5kg" -> 1500, "4 pints" -> 2272, "500g" -> 500,
// and multipacks in all: "4x400g" -> 1600.
function packSize(name) {
  const m = name.match(/(?:(\d+)\s*[x×]\s*)?(\d+(?:\.\d+)?)\s*(kg|g|ml|l|litres?|ltr|pints?)\b/i)
  if (!m) return null
  const n = parseFloat(m[2]) * (m[1] ? parseInt(m[1], 10) : 1)
  const unit = m[3].toLowerCase()
  if (unit === 'kg' || unit.startsWith('l')) return n * 1000
  if (unit.startsWith('pint')) return n * 568
  return n
}

// Words, compared loosely: "Leaves" ~ "Leaf", "Onions" ~ "Onion", "Worcester" ~ "Worcestershire".
const IGNORED = new Set(['sainsbury', 'the', 'and', 'or', 'of', 'with', 'in', 'a', 'so', 'by', 'british', 'irish'])
const stem = (w) => w.toLowerCase().replace(/[^a-z]/g, '').replace(/ves$/, 'f').replace(/(es|s)$/, '')
const stems = (text) => text.split(/[\s,&×/()-]+/).filter((w) => w && !/\d/.test(w)).map(stem).filter((w) => w.length > 1 && !IGNORED.has(w))
const alike = (a, b) => a === b || (a.length >= 4 && b.length >= 4 && (a.startsWith(b) || b.startsWith(a)))

// How well a product's name fits what was searched for: how many of the searched words it has, and how many words
// it has that weren't asked for ("Spring Onions Bunch" has two more than "Onions 1kg").
function fit(name, search) {
  const want = stems(search)
  const have = stems(name)
  return {
    matched: want.filter((w) => have.some((h) => alike(w, h))).length,
    extra: have.filter((h) => !want.some((w) => alike(w, h))).length,
    all: want.length,
  }
}

// Which result to add: never a paid placement; the best fit to the words searched for (most of them, fewest extra
// words); then, for a weight or volume, the one that wastes least once enough packs are counted.
function choose(buttons, item) {
  const unpaid = buttons.filter((b) => !paid(b)).slice(0, 15)
  const pool = (unpaid.length ? unpaid : buttons).map((b, i) => ({ b, i, name: productName(b), ...fit(productName(b), item.search) }))
  const best = Math.max(...pool.map((p) => p.matched))
  let group = pool.filter((p) => p.matched === best)
  const fewest = Math.min(...group.map((p) => p.extra))
  const weighed = item.unit === 'g' || item.unit === 'ml'
  // By weight, one extra word ("Italian Chopped Tomatoes 400g") is fine if it wastes less than four small tins.
  group = group.filter((p) => p.extra <= fewest + (weighed ? 1 : 0))
  if (weighed) {
    const size = (p) => packSize(p.name)
    const packs = (p) => (size(p) ? packsFor(item.amount, size(p)) : Infinity)
    const waste = (p) => (size(p) ? packs(p) * size(p) - item.amount : Infinity)
    group.sort((a, b) => waste(a) - waste(b) || packs(a) - packs(b) || a.extra - b.extra || a.i - b.i)
  } else {
    group.sort((a, b) => a.extra - b.extra || a.i - b.i)
  }
  return group[0].b
}

// Packs to cover an amount, rounding up only when what's left over is more than about a sixth of a pack:
// 200 g of leaves is one 180 g bag; 800 g of tomatoes is two 400 g tins; 1 kg in 400 g packs is three.
function packsFor(amount, size) {
  const whole = Math.floor(amount / size)
  return Math.max(1, whole + (amount - whole * size > size * 0.15 ? 1 : 0))
}

// Is something matching this search already in the basket? (Not just anything on the page: the garlic baguette
// added a moment ago also shows up when searching for garlic.)
function alreadyInBasket(item) {
  return [...document.querySelectorAll(IN_BASKET)].some((q) => {
    const name = q.textContent.split(/Decrease Value|Update Value|Increase Value/)[0].trim()
    const f = fit(name, item.search)
    return f.all > 0 && f.matched === f.all
  })
}

// How many packs cover the amount needed, from the pack size in the name: 1 kg of mince in 500g packs is 2, 6 eggs
// in a box of 6 is 1. At most 6, so a misread can't fill the basket.
const MAX_PACKS = 6
function packsNeeded(product, item) {
  if (item.unit === 'g' || item.unit === 'ml') {
    const size = packSize(product)
    return size ? Math.min(MAX_PACKS, packsFor(item.amount, size)) : 1
  }
  const m = product.match(/\bx\s?(\d+)\b|(\d+)\s*(?:pack|pk)\b/i)
  if (m) return Math.min(MAX_PACKS, Math.max(1, Math.ceil((item.amount || 1) / parseInt(m[1] || m[2], 10))))
  if (packSize(product)) return 1 // "Celery Sticks 250g": one bag, however many sticks were wanted.
  return Math.min(MAX_PACKS, Math.max(1, Math.round(item.amount || 1))) // Loose or single items: one each.
}

// Presses + on the product's quantity control until it shows `packs`. Returns the quantity reached.
async function topUp(product, packs) {
  const control = () => [...document.querySelectorAll(IN_BASKET)].find((q) => q.textContent.startsWith(product))
  const quantity = () => {
    const m = (control()?.textContent || '').match(/Update Value, (\d+)/)
    return m ? parseInt(m[1], 10) : 1
  }
  for (let tries = 0; quantity() < packs && tries < packs * 2; tries++) {
    const plus = [...(control()?.querySelectorAll('button') || [])].find((b) => /^Increase/i.test(b.textContent.trim()))
    if (!plus) break
    const before = quantity()
    plus.click()
    await waitFor(() => (quantity() > before ? [true] : []), 4000)
  }
  return quantity()
}

// Roast Timer's last look: what was wanted, what went in, and the alternatives. Wrong ones with a better option
// become swaps; wrong ones without are flagged for the shopper.
async function askForCheck(state) {
  state.message = 'Checking the basket with Roast Timer…'
  panel(state)
  const added = state.done.map((d, k) => ({ d, k })).filter(({ d }) => d.status === 'added')
  const body = { token: state.check.token, items: added.map(({ d }) => ({ wanted: d.name, amount: d.shown, added: d.product, options: d.options || [] })) }
  const answer = await new Promise((r) => chrome.runtime.sendMessage({ type: 'check', url: state.check.url, body }, r))
  state.fixes = []
  if (!answer || !answer.ok) {
    state.checkNote = `Couldn't check the basket (${(answer && answer.data && answer.data.error) || 'no answer'}).`
  } else {
    for (const v of answer.data.items || []) {
      const { d, k } = added[v.n - 1] || {}
      if (!d || v.ok) continue
      if (v.use) state.fixes.push({ k, use: v.use, why: v.why })
      else d.flag = v.why || 'Check this one'
    }
    state.checkNote = state.fixes.length ? `Checked: swapping ${state.fixes.length}.` : 'Checked: everything looks right.'
  }
  state.message = ''
  await save(state)
}

// One swap: go to that item's search, take out what was added, add the better option in enough packs.
// Returns false when it had to navigate (the page reloads and carries on).
async function swapNext(state) {
  const fix = state.fixes[state.f]
  const d = state.done[fix.k]
  const here = (new URLSearchParams(location.search).get('searchTerm') || '').toLowerCase()
  if (!(location.pathname === '/groceries/search' && here === d.search.toLowerCase())) {
    state.tries = (state.tries || 0) + 1
    if (state.tries <= 2) {
      await save(state)
      location.href = SEARCH(d.search, state.items.map((x) => x.search.replace(/,/g, ' ')).join(','))
      return false
    }
  }
  state.tries = 0
  await waitFor(() => [...document.querySelectorAll(ADD), ...document.querySelectorAll(IN_BASKET)], WAIT_FOR_RESULTS)
  await sleep(300)
  const removed = await takeOut(d.product)
  const button = [...document.querySelectorAll(ADD)].find((b) => productName(b) === fix.use)
  if (removed && button) {
    const before = document.querySelectorAll(IN_BASKET).length
    button.click()
    const added = (await waitFor(() => (document.querySelectorAll(IN_BASKET).length > before ? [true] : []), 6000)).length > 0
    const packs = added ? packsNeeded(fix.use, d) : 1
    const got = packs > 1 ? await topUp(fix.use, packs) : 1
    state.done[fix.k] = { ...d, status: added ? 'swapped' : 'not added', was: d.product, product: fix.use, packs: got, why: fix.why }
  } else {
    state.done[fix.k] = { ...d, flag: fix.why || 'Check this one' }
  }
  state.f += 1
  await save(state)
  panel(state)
  await sleep(PAUSE())
  return true
}

// Presses − on a product's quantity control until it's gone from the basket (confirming if asked).
async function takeOut(product) {
  const control = () => [...document.querySelectorAll(IN_BASKET)].find((q) => q.textContent.startsWith(product))
  for (let tries = 0; control() && tries < MAX_PACKS + 2; tries++) {
    const minus = [...control().querySelectorAll('button')].find((b) => /^Decrease/i.test(b.textContent.trim()))
    if (!minus) break
    minus.click()
    await sleep(700)
    const confirm = [...document.querySelectorAll('button')].find((b) => b.offsetParent !== null && /^Remove Item$/i.test(b.textContent.trim()))
    if (confirm) {
      confirm.click()
      await sleep(700)
    }
  }
  return !control()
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
  title.textContent = `Roast Timer · ${state.meal} · v${chrome.runtime.getManifest().version}`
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
    li.textContent = {
      swapped: `${d.shown} ${d.name} → ${d.packs > 1 ? `${d.packs} × ` : ''}${d.product} (swapped from ${d.was}: ${d.why})`,
      added: `${d.shown} ${d.name} → ${d.packs > 1 ? `${d.packs} × ` : ''}${d.product}`,
      'already in basket': `${d.shown} ${d.name}: already in your basket`,
      'not added': `${d.shown} ${d.name}: couldn't add ${d.product || 'it'} (log in, or add it yourself)`,
    }[d.status] || `${d.shown} ${d.name}: not found`
    if (d.flag) li.textContent += ` ⚠ ${d.flag}`
    if (d.status === 'not added' || d.status === 'not found' || d.flag) li.style.color = '#B3261E'
    if (d.status === 'swapped') li.style.color = '#2F5A3C'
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
  if (state.checkNote) {
    const note = document.createElement('div')
    note.textContent = state.checkNote
    note.style.cssText = 'margin:6px 0;font-weight:600'
    box.append(title, status, note, list, buttons)
  } else {
    box.append(title, status, list, buttons)
  }
}

start()
