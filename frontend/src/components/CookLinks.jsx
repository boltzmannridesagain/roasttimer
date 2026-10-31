import { useState } from 'react'
import QRCode from './QRCode.jsx'

export function cookLink(meal, chefId) {
  return `${window.location.origin}/cook/${meal.share_token}?chef=${chefId}`
}

// Each cook's own page: a link to copy or a QR code to scan. It shows their jobs for the day and what's next,
// updates itself, and needs no login. Available as soon as there's a plan, so it can be sent ahead.
export default function CookLinks({ meal, chefs }) {
  const [open, setOpen] = useState(null)
  const [copied, setCopied] = useState(null)
  if (!chefs || !chefs.length || !meal.share_token) return null
  function copy(id) {
    const done = () => { setCopied(id); setTimeout(() => setCopied(null), 1500) }
    if (navigator.clipboard) navigator.clipboard.writeText(cookLink(meal, id)).then(done, () => setOpen(id))
    else setOpen(id)
  }
  return (
    <div className="cook-links">
      <p className="muted small">Send each person their own page: their jobs for the day and what's next, no login needed.</p>
      <ul>
        {chefs.map((c) => (
          <li key={c.id}>
            <div className="cook-link-row">
              <strong>{c.name}</strong>
              <button type="button" className="link small" onClick={() => copy(c.id)} aria-label={`Copy ${c.name}'s link`}>
                {copied === c.id ? 'Copied' : 'Copy link'}
              </button>
              <button type="button" className="link small" aria-expanded={open === c.id}
                onClick={() => setOpen(open === c.id ? null : c.id)} aria-label={`${open === c.id ? 'Hide' : 'Show'} ${c.name}'s QR code`}>
                {open === c.id ? 'Hide QR code' : 'QR code'}
              </button>
            </div>
            {open === c.id && (
              <div className="cook-qr">
                <QRCode text={cookLink(meal, c.id)} label={`QR code for ${c.name}'s page`} />
                <span className="muted small">Scan with a phone camera, or send the link:</span>
                <code>{cookLink(meal, c.id)}</code>
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}
