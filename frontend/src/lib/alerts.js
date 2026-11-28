import { useEffect, useRef, useState } from 'react'
import { beep } from './live.js'

// A cook's phone nudging them (docs/COOKS_PLAN.md, part 3): a beep and a buzz a minute before each of their jobs
// and again when it's due, and the screen kept on while they're cooking. All in the page: no app, no push service.
// It only works while the page is open on screen; a phone in a pocket needs push, which isn't built.

export const LEAD = 1 // Minutes before a job when the first nudge comes.

// The nudges that fell due between two moments (minutes from serving): "soon" a minute before a job, "now" at it.
export function alertsDue(items, fromMin, toMin, lead = LEAD) {
  const out = []
  for (const i of items) {
    if (i.start - lead > fromMin && i.start - lead <= toMin) out.push({ item: i, kind: 'soon' })
    if (i.start > fromMin && i.start <= toMin) out.push({ item: i, kind: 'now' })
  }
  return out
}

// Beeps and buzzes for one cook's jobs while `on` ("*": everyone's, for the kitchen screen, with names); returns
// the latest nudge's words, shown on screen for a minute.
export function useCookAlerts(plan, chefId, nowMin, on) {
  const last = useRef(nowMin)
  const [message, setMessage] = useState(null)
  useEffect(() => {
    const from = last.current
    last.current = nowMin
    if (!on || !plan || chefId == null) return
    const all = chefId === '*'
    const chefs = (plan.chefs || []).filter((c) => all || String(c.id) === String(chefId))
    const items = chefs.flatMap((c) => c.items.map((i) => ({ ...i, who: all ? c.name : null })))
    const done = new Set(plan.tasks.filter((t) => t.done).map((t) => t.step))
    const due = alertsDue(items.filter((i) => !done.has(i.step)), from, nowMin)
    if (!due.length) return
    const nowJob = due.find((d) => d.kind === 'now')
    const shown = nowJob || due[0]
    beep(nowJob ? 2 : 1)
    if (navigator.vibrate) navigator.vibrate(nowJob ? [300, 150, 300] : [200])
    const who = shown.item.who ? `${shown.item.who}, ` : ''
    setMessage({ text: `${who}${nowJob ? 'now' : 'in a minute'}: ${shown.item.name}`, at: Date.now() })
  }, [nowMin, on, plan, chefId])
  if (message && Date.now() - message.at > 60000) return null
  return message && message.text
}

// Keeps the screen on while `on`, where the browser can (the Screen Wake Lock). Browsers let go of it when the page
// is hidden, so it's asked for again when the page comes back. Returns whether this browser can do it at all.
export function useWakeLock(on) {
  const supported = typeof navigator !== 'undefined' && 'wakeLock' in navigator
  useEffect(() => {
    if (!on || !supported) return undefined
    let lock = null
    let gone = false
    const ask = () => {
      if (document.visibilityState !== 'visible') return
      navigator.wakeLock.request('screen').then((l) => {
        if (gone) l.release()
        else lock = l
      }).catch(() => {})
    }
    ask()
    document.addEventListener('visibilitychange', ask)
    return () => {
      gone = true
      document.removeEventListener('visibilitychange', ask)
      if (lock) lock.release().catch(() => {})
    }
  }, [on, supported])
  return supported
}
