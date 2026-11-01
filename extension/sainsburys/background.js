// Asks Roast Timer to check a basket. The page can't reach Roast Timer itself (it's another site), so the content
// script asks here; the manifest's host_permissions allow these addresses only.
chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (message.type !== 'check') return false
  fetch(message.url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(message.body) })
    .then((r) => r.json().then((data) => reply({ ok: r.ok, data })))
    .catch((e) => reply({ ok: false, data: { error: String(e) } }))
  return true // The reply comes later.
})
