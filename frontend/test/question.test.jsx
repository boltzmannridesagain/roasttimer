import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import Question, { answerText, oneAnswer } from '../src/components/Question.jsx'
import ChatPanel from '../src/components/ChatPanel.jsx'
import { stubFetch } from './fetchStub.js'

const food = { question: 'What would you like?', options: ['Chips', 'Pizza', 'Wings'], multiple: true, allow_other: true }
const people = { question: 'How many people?', options: ['About 10', 'About 20'], multiple: false, allow_other: true }
const card = { id: 3, kind: 'question', questions: [food, people], answered: false }

describe('question card', () => {
  it('words answers the same way as the server', () => {
    expect(oneAnswer({ selected: ['Chips', 'Pizza'], other: 'kievs' })).toBe('Chips, Pizza and something else: kievs')
    expect(oneAnswer({ selected: [], other: 'just toast' })).toBe('just toast')
    expect(answerText({ answers: [{ selected: ['Chips'], other: '' }, { selected: ['About 10'], other: '' }] }, [food, people]))
      .toBe('What would you like? Chips. How many people? About 10.')
  })

  it('needs every question answered, then sends them together', () => {
    const onAnswer = vi.fn()
    render(<Question message={card} active onAnswer={onAnswer} />)
    fireEvent.click(screen.getByLabelText('Chips'))
    fireEvent.click(screen.getByLabelText('Wings'))
    expect(screen.getByText('Send answer').disabled).toBe(true)
    fireEvent.click(screen.getAllByLabelText('Something else…')[0])
    fireEvent.change(screen.getByLabelText('Something else: What would you like?'), { target: { value: 'garlic bread' } })
    fireEvent.click(screen.getByLabelText('About 10'))
    fireEvent.click(screen.getByLabelText('About 20'))
    fireEvent.click(screen.getByText('Send answer'))
    expect(onAnswer).toHaveBeenCalledWith({ answers: [
      { selected: ['Chips', 'Wings'], other: 'garlic bread' }, { selected: ['About 20'], other: '' },
    ] })
  })

  it('shows the answer once answered', () => {
    render(<Question message={{ ...card, answered: true, answer: 'Chips. About 10.' }} active={false} onAnswer={() => {}} />)
    expect(screen.getByText('Answered: Chips. About 10.')).toBeTruthy()
  })

  it('sends the answers from the chat panel', async () => {
    const allowance = { used: 0, limit: 10, remaining: 10, guest: false }
    const calls = stubFetch({
      'meals/7/chat': { messages: [{ id: 1, kind: 'user', text: 'party food', notes: [] }, { ...card, questions: [food] }], allowance },
      'POST meals/7/chat': { messages: [{ id: 4, kind: 'user', text: 'Pizza', notes: [] }], allowance },
    })
    render(<ChatPanel meal={{ id: 7 }} onMeal={() => {}} />)
    fireEvent.click(await screen.findByLabelText('Pizza'))
    expect(screen.getByLabelText('Message').placeholder).toBe('Or type your answer…')
    fireEvent.click(screen.getByText('Send answer'))
    await waitFor(() => expect(calls).toContainEqual({ method: 'POST', path: 'meals/7/chat', body: { answer: { answers: [{ selected: ['Pizza'], other: '' }] } } }))
    expect(await screen.findByText('Answered: Pizza')).toBeTruthy()
  })
})
