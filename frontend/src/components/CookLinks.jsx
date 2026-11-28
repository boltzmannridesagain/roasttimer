import { useState } from 'react'
import QRCode from './QRCode.jsx'

// A cook's own link (docs/COOKS_PLAN.md, part 1): it opens on their jobs and lets them tick their own off.
// Older meals without one fall back to the meal's link, opened on that cook.
export function cookLink(meal, chefId) {
  const entry = (meal.chefs || []).find((c) => String(c.chef) === String(chefId))
  if (entry && entry.token) return `${window.location.origin}/cook/${entry.token}`
  return `${window.location.origin}/cook/${meal.share_token}?chef=${chefId}`
}

// The meal's own link: everyone's jobs, view-only, for the fridge or a tablet.
export function everyoneLink(meal) {
  return `${window.location.origin}/cook/${meal.share_token}`
}

function LinkRow({ id, name, url, open, setOpen, copied, copy, extra }) {
  const whose = id === 'everyone' ? "everyone's jobs" : `${name}'s page`
  return (
    <li>
      <div className="cook-link-row">
        <strong>{name}</strong>
        <button type="button" className="link small" onClick={() => copy(id, url)} aria-label={id === 'everyone' ? "Copy the link to everyone's jobs" : `Copy ${name}'s link`}>
          {copied === id ? 'Copied' : 'Copy link'}
        </button>
        <button type="button" className="link small" aria-expanded={open === id}
          onClick={() => setOpen(open === id ? null : id)} aria-label={id === 'everyone' ? `${open === id ? 'Hide' : 'Show'} the QR code for everyone's jobs` : `${open === id ? 'Hide' : 'Show'} ${name}'s QR code`}>
          {open === id ? 'Hide QR code' : 'QR code'}
        </button>
        {extra}
      </div>
      {open === id && (
        <div className="cook-qr">
          <QRCode text={url} label={`QR code for ${whose}`} />
          <span className="muted small">Scan with a phone camera, or send the link:</span>
          <code>{url}</code>
        </div>
      )}
    </li>
  )
}

// Each cook's own page: a link to copy or a QR code to scan. It shows their jobs for the day and what's next,
// lets them tick their own jobs off once cooking starts, and needs no login. Available as soon as there's a plan,
// so it can be sent ahead. Below them, the meal's view-only link to everyone's jobs.
export default function CookLinks({ meal, chefs, actions }) {
  const [open, setOpen] = useState(null)
  const [copied, setCopied] = useState(null)
  if (!chefs || !chefs.length || !meal.share_token) return null
  function copy(id, url) {
    const done = () => { setCopied(id); setTimeout(() => setCopied(null), 1500) }
    if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, () => setOpen(id))
    else setOpen(id)
  }
  const shared = { open, setOpen, copied, copy }
  return (
    <div className="cook-links">
      <p className="muted small">Send each person their own page: their jobs for the day and what's next, no login
        needed. Once you start cooking, they can tick their own jobs off.</p>
      <ul>
        {chefs.map((c) => (
          <LinkRow key={c.id} id={c.id} name={c.name} url={cookLink(meal, c.id)} {...shared}
            extra={actions && actions.newLink && (
              <button type="button" className="link small muted" aria-label={`New link for ${c.name}`}
                title="Makes a new link and turns the old one off"
                onClick={() => { if (window.confirm(`Make a new link for ${c.name}? The old one stops working.`)) actions.newLink(c.id) }}>
                New link
              </button>
            )} />
        ))}
        <LinkRow id="everyone" name="Everyone's jobs (view only)" url={everyoneLink(meal)} {...shared} />
      </ul>
    </div>
  )
}
