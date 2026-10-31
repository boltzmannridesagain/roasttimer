import { useState } from 'react'
import { currentTheme, setTheme } from '../lib/theme.js'

const base = { width: 16, height: 16, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 2, strokeLinecap: 'round', 'aria-hidden': true }
const Sun = () => <svg {...base}><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>
const Moon = () => <svg {...base}><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z" /></svg>

// The light/dark switch in the top bar. It shows the mode you'd switch to.
export default function ThemeSwitch() {
  const [theme, setState] = useState(currentTheme)
  const dark = theme === 'dark'
  function flip() {
    const next = dark ? 'light' : 'dark'
    setTheme(next)
    setState(next)
  }
  return (
    <button type="button" className="pill theme-switch" role="switch" aria-checked={dark} aria-label="Dark mode" onClick={flip}
      title={dark ? 'Switch to light mode' : 'Switch to dark mode'}>
      {dark ? <Sun /> : <Moon />}<span>{dark ? 'Light' : 'Dark'}</span>
    </button>
  )
}
