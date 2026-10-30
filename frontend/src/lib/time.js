// Plans give times as minutes relative to serving (0 = serve time, -90 = an hour and a half before).

export const ZONE = 'Europe/London'

export function at(serveAt, minutes) {
  return new Date(new Date(serveAt).getTime() + minutes * 60000)
}

export function clock(date) {
  return new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: ZONE }).format(date)
}

export function clockAt(serveAt, minutes) {
  return clock(at(serveAt, minutes))
}

export function day(date) {
  return new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: ZONE }).format(new Date(date))
}

export function duration(minutes) {
  const m = Math.round(Math.abs(minutes))
  if (m < 60) return `${m} min`
  const h = Math.floor(m / 60)
  const r = m % 60
  return r ? `${h} h ${r} min` : `${h} h`
}

// For <input type="datetime-local">: "YYYY-MM-DDTHH:MM" in UK time, and back to an ISO string the API accepts.
export function toLocalInput(iso) {
  const parts = new Intl.DateTimeFormat('en-GB', {
    year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false, timeZone: ZONE,
  }).formatToParts(new Date(iso))
  const get = (t) => parts.find((p) => p.type === t).value
  return `${get('year')}-${get('month')}-${get('day')}T${get('hour')}:${get('minute')}`
}

export function nextServeTime(hour = 18) {
  const d = new Date()
  d.setDate(d.getDate() + (d.getHours() >= hour ? 1 : 0))
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(hour)}:00`
}

export const UNIT_LABEL = { g: 'g', ml: 'ml', each: '' }

export function quantity(q, unit) {
  if (unit === 'g' && q >= 1000) return `${+(q / 1000).toFixed(2)} kg`
  if (unit === 'ml' && q >= 1000) return `${+(q / 1000).toFixed(2)} litres`
  if (unit === 'each') return `${+q}`
  return `${+q} ${unit}`
}
