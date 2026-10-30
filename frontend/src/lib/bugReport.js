import { post } from './api.js'

// The bug button: copies what's needed to look this moment up afterwards. Where bug reports are on (locally),
// it first saves a screenshot and the details on the server, and the copied text says where they are.

// A screenshot of what's in the window, as a PNG data URL. The page is redrawn from its elements
// (html2canvas), so it can differ a little from the screen.
export async function screenshot() {
  const { default: html2canvas } = await import('html2canvas')
  const root = document.documentElement
  const canvas = await html2canvas(document.body, {
    x: window.scrollX, y: window.scrollY,
    width: root.clientWidth, height: root.clientHeight,
    windowWidth: root.clientWidth, windowHeight: root.clientHeight,
    scale: Math.min(window.devicePixelRatio || 1, 2), logging: false, useCORS: true,
  })
  return canvas.toDataURL('image/png')
}

export function detailsText({ meal, messages, error, pending }) {
  const replies = (messages || []).filter((m) => m.kind === 'assistant')
  const lastReply = replies[replies.length - 1]
  const plan = meal.plan
  const lines = [
    'Roast Timer details',
    `Meal: ${meal.id} "${meal.name}"`,
    `Page: ${window.location.pathname}`,
    `Last reply: message ${lastReply ? lastReply.id : 'none'}${pending ? ' (a reply is still being written)' : ''}`,
    plan ? `Plan: ${plan.status}${meal.plan_stale ? ' (out of date)' : ''}, built ${meal.plan_built_at || 'never'}` : 'Plan: none',
    meal.started_at ? `Cooking since: ${meal.started_at}` : null,
    error ? `Error on screen: ${error}` : null,
    `Window: ${document.documentElement.clientWidth}×${document.documentElement.clientHeight}`,
    `Site: ${window.location.host}`,
    `Copied: ${new Date().toISOString()}`,
  ]
  return lines.filter(Boolean).join('\n')
}

// Saves (when on) and copies. Resolves when the text is on the clipboard.
export function copyBugDetails({ mealId, text, save }) {
  if (!save) return navigator.clipboard.writeText(text)
  const saved = (async () => {
    let shot = null
    let problem = null
    try {
      shot = await screenshot()
    } catch (e) {
      problem = `Screenshot: not taken (${(e && e.message) || e})`
    }
    try {
      const data = await post(`meals/${mealId}/bug-report`, { details: text, screenshot: shot })
      return [text, data.screenshot ? `Screenshot: ${data.screenshot}` : problem, `Saved: ${data.details}`].filter(Boolean).join('\n')
    } catch (e) {
      return `${text}\nScreenshot: not saved (${e.message})`
    }
  })()
  // The text is only known once the screenshot is saved; Safari and Firefox only allow copying straight
  // after the click, which a ClipboardItem given a promise counts as.
  if (window.ClipboardItem && navigator.clipboard.write) {
    return navigator.clipboard
      .write([new window.ClipboardItem({ 'text/plain': saved.then((t) => new Blob([t], { type: 'text/plain' })) })])
      .catch(() => saved.then((t) => navigator.clipboard.writeText(t)))
  }
  return saved.then((t) => navigator.clipboard.writeText(t))
}
