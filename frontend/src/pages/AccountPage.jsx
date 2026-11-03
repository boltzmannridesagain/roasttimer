import { useEffect, useState } from 'react'
import { api, get, patch } from '../lib/api.js'
import { Field } from '../components/Field.jsx'

const PROVIDERS = { google: 'Google', apple: 'Apple' }

// The signed-in person's account: name and email, password, connected sign-ins, their data, and deleting it.
// Changing email or password, and connecting Google or Apple, are the account pages under /accounts/.
export default function AccountPage() {
  const [account, setAccount] = useState(null)
  const [error, setError] = useState(null)
  const [confirm, setConfirm] = useState('')
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    get('account').then(setAccount).catch((e) => setError(e.status === 403 ? 'guest' : e.message))
  }, [])

  if (error === 'guest') {
    return (
      <div className="page narrow">
        <h1>Your account</h1>
        <p className="lede">You're using Roast Timer as a guest, so your meals are kept on this device only.</p>
        <p><a href="/accounts/signup/">Sign up</a> to keep them everywhere, or <a href="/accounts/login/">log in</a>.</p>
      </div>
    )
  }
  if (!account) return <div className="page narrow">{error ? <p className="error" role="alert">{error}</p> : <p className="muted">Loading…</p>}</div>

  async function saveName(name) {
    setError(null)
    try {
      setAccount(await patch('account', { name }))
    } catch (e) {
      setError(e.message)
    }
  }

  async function remove(e) {
    e.preventDefault()
    setError(null)
    setDeleting(true)
    try {
      await api('account', { method: 'DELETE', body: account.has_password ? { password: confirm } : { confirm } })
      window.location.href = '/'
    } catch (err) {
      setError(err.message)
      setDeleting(false)
    }
  }

  return (
    <div className="page narrow account-page">
      <h1>Your account</h1>
      {error && <p className="error" role="alert">{error}</p>}

      <section className="card">
        <h2>You</h2>
        <Field label="Your name" value={account.name} onSave={saveName} />
        <p>
          <strong>Email:</strong> {account.email}{' '}
          {account.verified ? <span className="tag">verified</span> : <span className="tag warn">not verified yet</span>}
        </p>
        {!account.verified && <p className="muted small">Check your inbox for the link we sent, or send it again from <a href="/accounts/email/">your email settings</a>.</p>}
        <p><a href="/accounts/email/">Change email</a></p>
      </section>

      <section className="card">
        <h2>Signing in</h2>
        <p>
          {account.has_password
            ? <a href="/accounts/password/change/">Change password</a>
            : <>You sign in with {account.connected.map((p) => PROVIDERS[p] || p).join(' or ')}. <a href="/accounts/password/set/">Set a password</a> to sign in with your email too.</>}
        </p>
        <p>
          {account.connected.length ? <>Connected: {account.connected.map((p) => PROVIDERS[p] || p).join(', ')}. </> : null}
          <a href="/accounts/3rdparty/">Google and Apple sign-in</a>
        </p>
      </section>

      <section className="card">
        <h2>Your data</h2>
        <p>Everything that's yours (kitchen, cooks, recipes, meals and their chats) as one file.</p>
        <p><a href="/api/account/export" download>Download my data</a></p>
      </section>

      <section className="card">
        <h2>Delete account</h2>
        <p>This deletes your account and everything in it, for good: kitchen, cooks, recipes, meals and chats.</p>
        <form onSubmit={remove} className="delete-account">
          {account.has_password
            ? <label className="field">Your password<input type="password" autoComplete="current-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} /></label>
            : <label className="field">Type "delete" to confirm<input value={confirm} onChange={(e) => setConfirm(e.target.value)} /></label>}
          <button type="submit" className="danger" disabled={!confirm || deleting}>{deleting ? 'Deleting…' : 'Delete my account'}</button>
        </form>
      </section>
    </div>
  )
}
