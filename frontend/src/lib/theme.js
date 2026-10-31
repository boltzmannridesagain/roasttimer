// Light or dark. It follows the device until someone uses the switch; their choice is then remembered in this
// browser and set on <html data-theme> (the page templates set it again before drawing, so there's no flash).
const KEY = 'theme'

function stored() {
  try {
    const value = localStorage.getItem(KEY)
    return value === 'light' || value === 'dark' ? value : null
  } catch {
    return null
  }
}

export function deviceTheme() {
  return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function currentTheme() {
  return document.documentElement.dataset.theme || stored() || deviceTheme()
}

export function setTheme(theme) {
  document.documentElement.dataset.theme = theme
  try {
    localStorage.setItem(KEY, theme)
  } catch {
    // Private windows can refuse storage: the switch still works until the page is closed.
  }
}
