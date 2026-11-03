import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import AccountPage from '../src/pages/AccountPage.jsx'
import { stubFetch } from './fetchStub.js'

const account = { email: 'sam@example.com', verified: false, name: 'Sam', joined: '2026-11-03T10:00:00+00:00', has_password: true, connected: [] }

describe('account page', () => {
  it('shows the details, the unverified email and the ways to manage them', async () => {
    stubFetch({ account })
    render(<AccountPage />)
    expect(await screen.findByText('sam@example.com')).toBeTruthy()
    expect(screen.getByText('not verified yet')).toBeTruthy()
    expect(screen.getByText('Change password').getAttribute('href')).toBe('/accounts/password/change/')
    expect(screen.getByText('Download my data').getAttribute('href')).toBe('/api/account/export')
  })
  it('asks for the password before deleting', async () => {
    const calls = stubFetch({ account, 'DELETE account': { ok: true } })
    const go = vi.fn()
    Object.defineProperty(window, 'location', { value: { set href(v) { go(v) } }, writable: true })
    render(<AccountPage />)
    const button = await screen.findByText('Delete my account')
    expect(button.disabled).toBe(true)
    fireEvent.change(screen.getByLabelText('Your password'), { target: { value: 'secret-pass' } })
    fireEvent.click(button)
    await waitFor(() => expect(go).toHaveBeenCalledWith('/'))
    expect(calls.find((c) => c.method === 'DELETE').body).toEqual({ password: 'secret-pass' })
  })
  it('people who only use Google type "delete" instead', async () => {
    stubFetch({ account: { ...account, has_password: false, connected: ['google'] } })
    render(<AccountPage />)
    expect(await screen.findByLabelText('Type "delete" to confirm')).toBeTruthy()
    expect(screen.getByText(/You sign in with Google/)).toBeTruthy()
  })
})
