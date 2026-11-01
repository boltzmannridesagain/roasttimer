import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import Shopping from '../src/components/Shopping.jsx'
import { stubFetch } from './fetchStub.js'

const items = [
  { name: 'Beef mince', amount: 500, unit: 'g', shown: '500 g', dishes: ['Bolognese sauce'], extra: false, staple: false },
  { name: 'Dark chocolate', amount: 25, unit: 'g', shown: '25 g', dishes: ['Bolognese sauce'], extra: true, staple: false },
  { name: 'Olive oil', amount: 1, unit: '', shown: '1', dishes: ['Bolognese sauce'], extra: true, staple: true },
]

const listInLink = () => {
  const href = screen.getByRole('link', { name: /Build my basket/ }).getAttribute('href')
  return JSON.parse(decodeURIComponent(href.split('#roasttimer=')[1])).items.map((i) => i.name)
}

describe('shopping list', () => {
  it('marks extras, keeps staples out of the basket until ticked, and builds a Sainsbury\'s basket', async () => {
    stubFetch({ 'meals/7/shopping': items })
    render(<Shopping meal={{ id: 7, name: 'Spag bol', guests: 4 }} />)
    expect((await screen.findAllByText('your extra')).length).toBe(2)
    expect(screen.getByText('You probably have these')).toBeTruthy()
    expect(screen.getByAltText("Sainsbury's")).toBeTruthy()
    expect(listInLink()).toEqual(['Beef mince', 'Dark chocolate'])
    expect(screen.getByText('2 items')).toBeTruthy()
    fireEvent.click(screen.getByLabelText('Buy Olive oil'))
    expect(listInLink()).toEqual(['Beef mince', 'Dark chocolate', 'Olive oil'])
    fireEvent.click(screen.getByLabelText('Buy Beef mince'))
    expect(listInLink()).toEqual(['Dark chocolate', 'Olive oil'])
  })
})
