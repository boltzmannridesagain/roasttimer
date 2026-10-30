import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { HouseholdProvider } from '../src/lib/household.jsx'
import DishPage from '../src/pages/DishPage.jsx'
import Shopping from '../src/components/Shopping.jsx'
import { stubFetch } from './fetchStub.js'

const me = { guest: true, user: null, appliances: [], chefs: [] }
const standard = {
  id: 3, name: 'Roast chicken', standard: true, description: 'Whole chicken.', unit: 'g', per_person: 375, max_piece: 2500,
  tips: '', ingredients: [{ id: 1, name: 'Whole chicken' }],
  steps: [{ id: 9, name: 'Roast the chicken', duration: 20, duration_per: 44, duration_scale: 'piece_kg', appliance_kind: 'oven', temp_min: 170, temp_max: 190, hold_after: 0 }],
}

function renderAt(path, element) {
  return render(
    <HouseholdProvider>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/recipes/:dishId" element={element} />
          <Route path="/recipes" element={<p>list</p>} />
        </Routes>
      </MemoryRouter>
    </HouseholdProvider>,
  )
}

describe('dish page', () => {
  it('shows a standard dish read-only, with its weight-based time, and copies it', async () => {
    const calls = stubFetch({ me, skills: [], categories: [], 'dishes/3': standard, 'POST dishes/3/copy': { ...standard, id: 4, standard: false, name: 'Roast chicken (mine)' }, 'dishes/4': { ...standard, id: 4, standard: false, name: 'Roast chicken (mine)' } })
    renderAt('/recipes/3', <DishPage />)
    expect(await screen.findByText('Roast the chicken')).toBeTruthy()
    expect(screen.getByText(/20 min \+ 44 min per kg of one piece/)).toBeTruthy()
    fireEvent.click(screen.getByText('Make my own version'))
    await waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.path === 'dishes/3/copy')).toBe(true))
  })

  it('lets you edit your own dish', async () => {
    const mine = { ...standard, id: 4, standard: false, name: 'Spatchcock chicken', category: 'meat', round_to: 250 }
    const calls = stubFetch({ me, skills: [], categories: [], 'dishes/4': mine, 'PATCH dishes/4': mine })
    renderAt('/recipes/4', <DishPage />)
    const perPerson = await screen.findByLabelText('Per person')
    fireEvent.change(perPerson, { target: { value: '400' } })
    fireEvent.blur(perPerson)
    await waitFor(() => expect(calls).toContainEqual({ method: 'PATCH', path: 'dishes/4', body: { per_person: 400 } }))
  })
})

describe('shopping list', () => {
  it('lists amounts and the dishes they are for', async () => {
    stubFetch({ 'meals/1/shopping': [{ name: 'Eggs', shown: '3', unit: '', dishes: ['Yorkshire puddings'] }] })
    render(<Shopping meal={{ id: 1, guests: 4, updated_at: 'x' }} />)
    expect(await screen.findByText('Eggs')).toBeTruthy()
    expect(screen.getByText(/Yorkshire puddings/)).toBeTruthy()
  })
})
