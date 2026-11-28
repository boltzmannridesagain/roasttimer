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

describe("a cook's own link (part 1)", () => {
  const plan = {
    serve_at: '2026-11-08T18:00:00+00:00', delay: 0, tasks: [],
    chefs: [
      { id: '1', name: 'You', minutes: 20, items: [{ step: '1', name: 'Peel the potatoes', dish_name: 'Mash', start: -90, end: -75, part: 'all' }] },
      { id: '2', name: 'Sam', minutes: 10, items: [{ step: '2', name: 'Make the gravy', dish_name: 'Gravy', start: -15, end: -5, part: 'all' }] },
    ],
  }

  it('uses each cook\'s own token, and offers the view-only link for everyone', () => {
    const writeText = vi.fn(() => Promise.resolve())
    Object.assign(navigator, { clipboard: { writeText } })
    const own = { id: 7, share_token: 'tok123', chefs: [{ chef: 1, name: 'You', token: 'you-tok' }, { chef: 2, name: 'Sam', token: 'sam-tok' }] }
    const newLink = vi.fn()
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    render(<CookLinks meal={own} chefs={chefs} actions={{ newLink }} />)
    fireEvent.click(screen.getByLabelText("Copy Sam's link"))
    expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/cook/sam-tok`)
    fireEvent.click(screen.getByLabelText("Copy the link to everyone's jobs"))
    expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/cook/tok123`)
    fireEvent.click(screen.getByLabelText('New link for Sam'))
    expect(newLink).toHaveBeenCalledWith('2')
  })

  it('opens on its own cook, and can still show everyone', async () => {
    stubFetch({ 'cook/sam-tok': { name: 'Sunday lunch', guests: 6, plan, me: { id: '2', name: 'Sam' }, expired: false } })
    render(<MemoryRouter initialEntries={['/cook/sam-tok']}><Routes><Route path="/cook/:token" element={<CookPage />} /></Routes></MemoryRouter>)
    expect(await screen.findByText('All my jobs today')).toBeTruthy()
    expect(screen.queryByText(/Peel the potatoes/)).toBeNull()
    fireEvent.click(screen.getByText('Everyone'))
    expect(await screen.findByText("Everyone's jobs today")).toBeTruthy()
    expect(screen.getAllByText(/Peel the potatoes/).length).toBeGreaterThan(0)
  })

  it('says when the meal is over', async () => {
    stubFetch({ 'cook/old-tok': { name: 'Sunday lunch', me: { id: '2', name: 'Sam' }, expired: true, plan: null } })
    render(<MemoryRouter initialEntries={['/cook/old-tok']}><Routes><Route path="/cook/:token" element={<CookPage />} /></Routes></MemoryRouter>)
    expect(await screen.findByText('Sunday lunch is over')).toBeTruthy()
  })
})

describe("ticking jobs off from a cook's phone (part 2)", () => {
  const plan = {
    serve_at: '2099-11-08T18:00:00+00:00', delay: 0,
    tasks: [
      { step: '1', name: 'Peel the potatoes', dish_name: 'Mash', start: -90, end: -75, done: false },
      { step: '2', name: 'Make the gravy', dish_name: 'Gravy', start: -15, end: -5, done: false },
    ],
    chefs: [
      { id: '1', name: 'You', minutes: 20, items: [{ step: '1', name: 'Peel the potatoes', dish_name: 'Mash', start: -90, end: -75, part: 'all' }] },
      { id: '2', name: 'Sam', minutes: 10, items: [{ step: '2', name: 'Make the gravy', dish_name: 'Gravy', start: -15, end: -5, part: 'all' }] },
    ],
  }
  const page = { name: 'Sunday lunch', guests: 6, plan, me: { id: '2', name: 'Sam' }, expired: false,
    started_at: '2099-11-08T16:00:00+00:00', can_tick: true, my_steps: ['2'] }

  it('ticks only their own jobs, and says when the server refuses', async () => {
    const calls = stubFetch({ 'cook/sam-tok': page, 'POST cook/sam-tok/act': page })
    render(<MemoryRouter initialEntries={['/cook/sam-tok']}><Routes><Route path="/cook/:token" element={<CookPage />} /></Routes></MemoryRouter>)
    expect(await screen.findByText('Tick off my jobs')).toBeTruthy()
    const list = document.querySelector('.my-ticks')
    expect(list.textContent).toContain('Make the gravy')
    expect(list.textContent).not.toContain('Peel the potatoes')
    fireEvent.click(list.querySelector('button.primary.small'))
    await screen.findByText('Tick off my jobs')
    expect(calls.find((c) => c.method === 'POST').body).toEqual({ action: 'progress', step: '2', state: 'done' })
  })

  it('waits for cooking to start before offering buttons', async () => {
    stubFetch({ 'cook/sam-tok': { ...page, started_at: null, can_tick: false } })
    render(<MemoryRouter initialEntries={['/cook/sam-tok']}><Routes><Route path="/cook/:token" element={<CookPage />} /></Routes></MemoryRouter>)
    expect(await screen.findByText(/Once cooking starts, you can tick/)).toBeTruthy()
    expect(screen.queryByText('Tick off my jobs')).toBeNull()
  })
})

describe('passing jobs on and helping out (part 4)', () => {
  const plan = {
    serve_at: '2099-11-08T18:00:00+00:00', delay: 0,
    tasks: [{ step: '2', name: 'Make the gravy', dish_name: 'Gravy', start: -15, end: -5, done: false }],
    chefs: [{ id: '2', name: 'Sam', minutes: 10, items: [{ step: '2', name: 'Make the gravy', dish_name: 'Gravy', start: -15, end: -5, part: 'all' }] }],
  }
  const page = { name: 'Sunday lunch', guests: 6, plan, me: { id: '2', name: 'Sam' }, expired: false,
    started_at: '2099-11-08T16:00:00+00:00', can_tick: true, my_steps: ['2'], away: null,
    offers: [{ step: '1', name: 'Peel the potatoes', dish_name: 'Mash', start: -90, who: 'You' }] }
  const open = () => render(<MemoryRouter initialEntries={['/cook/sam-tok']}><Routes><Route path="/cook/:token" element={<CookPage />} /></Routes></MemoryRouter>)

  it("passes a job on, takes one over, and pops out", async () => {
    const calls = stubFetch({ 'cook/sam-tok': page, 'POST cook/sam-tok/act': page })
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    open()
    fireEvent.click(await screen.findByText("Can't do it"))
    await screen.findByText('Free now?')
    fireEvent.click(screen.getByText('Take it'))
    fireEvent.change(screen.getByLabelText('Back at'), { target: { value: '17:30' } })
    fireEvent.click(screen.getByText('Pop out'))
    await screen.findByText('Free now?')
    expect(calls.filter((c) => c.method === 'POST').map((c) => c.body)).toEqual([
      { action: 'cant', step: '2' }, { action: 'take', step: '1' }, { action: 'away', until: '17:30' },
    ])
  })

  it("says when they're out, and brings them back", async () => {
    const calls = stubFetch({ 'cook/sam-tok': { ...page, away: { from: '2099-11-08T16:30:00+00:00', to: '2099-11-08T17:30:00+00:00' } },
      'POST cook/sam-tok/act': page })
    open()
    fireEvent.click(await screen.findByText("I'm back"))
    await screen.findByText('Free now?')
    expect(calls.find((c) => c.method === 'POST').body).toEqual({ action: 'back' })
  })
})

describe('helpers become hosts (part 6)', () => {
  it('offers the menu to cook themselves once the meal is over', async () => {
    const calls = stubFetch({ 'cook/old-tok': { name: 'Sunday lunch', me: { id: '2', name: 'Sam' }, expired: true, plan: null },
      'POST cook/old-tok/own-meal': { meal: 42, left_out: 0 } })
    const assign = vi.fn()
    Object.defineProperty(window, 'location', { value: { ...window.location, assign }, configurable: true })
    render(<MemoryRouter initialEntries={['/cook/old-tok']}><Routes><Route path="/cook/:token" element={<CookPage />} /></Routes></MemoryRouter>)
    expect(await screen.findByText('Thanks for cooking, Sam!')).toBeTruthy()
    fireEvent.click(screen.getByText('Cook this menu yourself'))
    await vi.waitFor(() => expect(assign).toHaveBeenCalledWith('/meals/42'))
    expect(calls.some((c) => c.method === 'POST' && c.path === 'cook/old-tok/own-meal')).toBe(true)
  })
})
