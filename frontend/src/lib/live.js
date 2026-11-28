import { useEffect, useState } from 'react'

// Cooking day helpers. Plans give minutes relative to serving; "now" is worked out the same way.

export function minutesNow(serveAt, now = Date.now()) {
  return (now - new Date(serveAt).getTime()) / 60000
}

export function useNow(intervalMs = 15000) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), intervalMs)
    return () => clearInterval(id)
  }, [intervalMs])
  return now
}

// What one chef is doing now, what's next, and what's after that.
export function chefStatus(plan, chefId, nowMin) {
  const chef = (plan.chefs || []).find((c) => String(c.id) === String(chefId))
  if (!chef) return null
  const done = new Set(plan.tasks.filter((t) => t.done).map((t) => t.step))
  const items = chef.items.filter((i) => !done.has(i.step))
  return {
    name: chef.name,
    now: items.filter((i) => i.start <= nowMin && nowMin < i.end),
    next: items.find((i) => i.start > nowMin) || null,
    later: items.filter((i) => i.start > nowMin).slice(1, 4),
    overdue: items.filter((i) => i.end <= nowMin),
  }
}

export function until(minutes) {
  const m = Math.ceil(minutes)
  if (m <= 0) return 'now'
  if (m < 60) return `in ${m} min`
  const h = Math.floor(m / 60)
  return `in ${h} h ${m % 60} min`
}

export const HEADS_UP = 5 // Minutes before a job when it's highlighted.

// Sound. Phones only play sound after a tap, so a page that will beep later makes its sound player during one
// (unlockSound) and reuses it, rather than making a new one each time.
let sound = null

function player() {
  const AudioContext = window.AudioContext || window.webkitAudioContext
  if (!AudioContext) return null
  if (!sound) sound = new AudioContext()
  if (sound.state === 'suspended' && sound.resume) sound.resume()
  return sound
}

export function unlockSound() {
  try {
    const ctx = player()
    if (!ctx) return
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    gain.gain.value = 0 // Silent: just enough to be allowed to play later.
    osc.connect(gain).connect(ctx.destination)
    osc.start()
    osc.stop(ctx.currentTime + 0.01)
  } catch {
    // No sound available; the screen still shows it.
  }
}

// A short beep when something becomes due (only if the person has switched sound on); `times` beeps in a row.
export function beep(times = 1) {
  try {
    const ctx = player()
    if (!ctx) return
    for (let i = 0; i < times; i++) {
      const osc = ctx.createOscillator()
      osc.frequency.value = 880
      osc.connect(ctx.destination)
      osc.start(ctx.currentTime + i * 0.35)
      osc.stop(ctx.currentTime + i * 0.35 + 0.25)
    }
  } catch {
    // No sound available; the screen still shows it.
  }
}
