import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import CookLinks, { cookLink } from '../src/components/CookLinks.jsx'
import QRCode from '../src/components/QRCode.jsx'
import CookPage from '../src/pages/CookPage.jsx'
import { stubFetch } from './fetchStub.js'

const meal = { id: 7, share_token: 'tok123' }
const chefs = [{ id: '1', name: 'You' }, { id: '2', name: 'Sam' }]

describe('links for each cook', () => {
  it("gives each cook their own link, to copy or scan", async () => {
    const writeText = vi.fn(() => Promise.resolve())
    Object.assign(navigator, { clipboard: { writeText } })
    render(<CookLinks meal={meal} chefs={chefs} />)
    fireEvent.click(screen.getByLabelText("Copy Sam's link"))
    expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/cook/tok123?chef=2`)
    expect(await screen.findByText('Copied')).toBeTruthy()
    fireEvent.click(screen.getByLabelText("Show Sam's QR code"))
    expect(screen.getByRole('img', { name: "QR code for Sam's page" })).toBeTruthy()
    expect(screen.getByText(cookLink(meal, '2'))).toBeTruthy()
  })

  it('draws a real QR code', () => {
    const { container } = render(<QRCode text="https://example.com/cook/abc?chef=1" />)
    const path = container.querySelector('path').getAttribute('d')
    expect(path.split('M').length).toBeGreaterThan(100) // Hundreds of dark squares.
    expect(container.querySelector('svg').getAttribute('viewBox')).toBe('0 0 33 33') // 29 modules plus the margin.
  })
})

describe("a cook's own page", () => {
  it('shows their whole day as well as now and next', async () => {
    const plan = {
      serve_at: '2026-11-08T18:00:00+00:00', delay: 0, tasks: [], day_before: [{ dish_name: 'Lasagne', steps: [] }],
      chefs: [
        { id: '1', name: 'You', minutes: 20, items: [{ step: '1', name: 'Peel the potatoes', dish_name: 'Mash', start: -90, end: -75, part: 'all' }] },
        { id: '2', name: 'Sam', minutes: 10, items: [{ step: '2', name: 'Make the gravy', dish_name: 'Gravy', start: -15, end: -5, part: 'all' }] },
      ],
    }
    stubFetch({ 'cook/tok123': { name: 'Sunday lunch', guests: 6, plan } })
    render(<MemoryRouter initialEntries={['/cook/tok123?chef=2']}><Routes><Route path="/cook/:token" element={<CookPage />} /></Routes></MemoryRouter>)
    expect(await screen.findByText('All my jobs today')).toBeTruthy()
    expect(screen.getAllByText(/Make the gravy/).length).toBeGreaterThan(0)
    expect(screen.queryByText(/Peel the potatoes/)).toBeNull()
    expect(screen.getByText('Done ahead: Lasagne.')).toBeTruthy()
  })
})
