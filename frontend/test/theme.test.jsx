import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ThemeSwitch from '../src/components/ThemeSwitch.jsx'

function device(dark) {
  window.matchMedia = vi.fn(() => ({ matches: dark }))
}

afterEach(() => {
  delete document.documentElement.dataset.theme
  localStorage.clear()
})

describe('light and dark switch', () => {
  it('starts with the device setting and switches to light, remembering the choice', () => {
    device(true)
    render(<ThemeSwitch />)
    const button = screen.getByRole('switch', { name: 'Dark mode' })
    expect(button.getAttribute('aria-checked')).toBe('true')
    expect(button.textContent).toBe('Light')
    fireEvent.click(button)
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(localStorage.getItem('theme')).toBe('light')
    expect(button.getAttribute('aria-checked')).toBe('false')
    expect(button.textContent).toBe('Dark')
  })

  it('uses a remembered choice over the device setting', () => {
    device(false)
    localStorage.setItem('theme', 'dark')
    render(<ThemeSwitch />)
    expect(screen.getByRole('switch').getAttribute('aria-checked')).toBe('true')
  })
})
