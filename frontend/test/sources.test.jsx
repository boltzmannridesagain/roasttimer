import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { SafetyAndSources } from '../src/pages/DishPage.jsx'

describe("a recipe's safety check and sources", () => {
  it('links each source and shows how to tell it is cooked', () => {
    render(<SafetyAndSources dish={{ safety: 'Medium 70°C inside.', sources: [
      { name: 'Simply Beef & Lamb (AHDB): How to roast beef', url: 'https://www.simplybeefandlamb.co.uk/x', note: '25 min per 450 g + 25.' },
    ] }} />)
    expect(screen.getByText('Medium 70°C inside.')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Simply Beef & Lamb (AHDB): How to roast beef' }).getAttribute('href')).toBe('https://www.simplybeefandlamb.co.uk/x')
  })

  it('says plainly when times are not from a published guide', () => {
    render(<SafetyAndSources dish={{ safety: '', sources: [] }} />)
    expect(screen.getByText(/not from a published guide/)).toBeTruthy()
  })
})

describe('sending the shopping list to Sainsbury\'s', () => {
  it('opens the first search and carries the whole list for the extension', async () => {
    const { sainsburysLink, searchTerm } = await import('../src/components/Shopping.jsx')
    expect(searchTerm('Baked beans (415 g tins)')).toBe('Baked beans')
    const link = sainsburysLink({ name: 'Sunday lunch' }, [
      { name: 'Carrots', shown: '500 g', amount: 500, unit: 'g' }, { name: 'Kidney beans (tins)', shown: '2', amount: 2, unit: '' }])
    const [page, hash] = link.split('#roasttimer=')
    expect(page).toBe('https://www.sainsburys.co.uk/groceries/search?searchTerm=Carrots&searchList=Carrots%2CKidney%20beans')
    expect(JSON.parse(decodeURIComponent(hash))).toEqual({ meal: 'Sunday lunch', items: [
      { name: 'Carrots', shown: '500 g', search: 'Carrots', amount: 500, unit: 'g' },
      { name: 'Kidney beans (tins)', shown: '2', search: 'Kidney beans', amount: 2, unit: '' }] })
  })
})
