import { useEffect, useMemo, useState } from 'react'
import { CAPTIONS, pickScenes } from '../lib/thinking.js'
import { SCENES } from './ThinkingScenes.jsx'

const EACH = 3000 // How long each scene shows, in milliseconds.

// The chat's bubble while it works out an answer: kitchen scenes that fit the message and the meal, each with
// a line of text, ending on the plan being written up, round and round until the answer comes. The captions
// are friendly hints, not a report: the chat answers in one go. Screen readers just hear "Working it out".
export default function Thinking({ message, meal }) {
  // Chosen once per message, so a meal that changes mid-answer doesn't reshuffle them.
  const scenes = useMemo(() => pickScenes(message, meal), [message]) // eslint-disable-line react-hooks/exhaustive-deps
  const [tick, setTick] = useState(0)
  useEffect(() => {
    setTick(0)
    const timer = setInterval(() => setTick((t) => t + 1), EACH)
    return () => clearInterval(timer)
  }, [scenes])

  const scene = scenes[tick % scenes.length]
  const lines = CAPTIONS[scene]
  const caption = lines[Math.floor(tick / scenes.length) % lines.length]
  return (
    <div className="bubble assistant thinking" data-scene={scene}>
      <span key={tick} className="scene">{SCENES[scene]}</span>
      <span key={`c${tick}`} className="scene-caption" aria-hidden="true">{caption}</span>
      <span className="sr-only">Working it out…</span>
    </div>
  )
}
