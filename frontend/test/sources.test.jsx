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
