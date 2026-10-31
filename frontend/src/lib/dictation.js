import { useEffect, useRef, useState } from 'react'

// Speaking a message instead of typing it, with the browser's own speech recognition (Chrome, Edge and Safari;
// Firefox has none, so the mic isn't shown there). The words go into the message box as they're heard, for the
// person to check and send: nothing is sent by itself. Chrome and Edge do the recognising on their makers' servers,
// not here. Taken from bizi's assistant (resources/js/Assistant/dictation.js).
const Recognition = typeof window !== 'undefined' ? (window.SpeechRecognition || window.webkitSpeechRecognition) : null

export const dictationSupported = () => !!(typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition))

const PROBLEMS = {
  'not-allowed': 'The microphone is blocked. Allow it from the icon in the address bar.',
  'service-not-allowed': 'The microphone is blocked. Allow it from the icon in the address bar.',
  'audio-capture': 'No microphone was found.',
  'no-speech': 'Nothing was heard. Press the mic and try again.',
  network: 'Speech recognition needs an internet connection.',
  'language-not-supported': "Speech recognition doesn't support this browser's language.",
}

// onText gets the whole box: what was typed before the mic was pressed, then the words heard so far.
export function useDictation(onText) {
  const [listening, setListening] = useState(false)
  const [problem, setProblem] = useState(null)
  const current = useRef(null)
  const callback = useRef(onText)
  callback.current = onText

  useEffect(() => () => cancel(), []) // eslint-disable-line react-hooks/exhaustive-deps

  const start = (before) => {
    const Impl = Recognition || window.SpeechRecognition || window.webkitSpeechRecognition
    if (!Impl || current.current) return
    const recognition = new Impl()
    recognition.lang = navigator.language || 'en-GB'
    recognition.continuous = true
    recognition.interimResults = true
    recognition.onresult = (e) => {
      if (current.current !== recognition) return // cancelled: its last words are no longer wanted
      const heard = Array.from(e.results).map((r) => r[0].transcript.trim()).filter(Boolean).join(' ')
      const typed = before.trimEnd()
      callback.current(typed && heard ? `${typed} ${heard}` : typed || heard)
    }
    recognition.onerror = (e) => {
      if (PROBLEMS[e.error]) setProblem(PROBLEMS[e.error])
    }
    recognition.onend = () => {
      if (current.current === recognition) current.current = null
      setListening(false)
    }
    current.current = recognition
    setProblem(null)
    setListening(true)
    try {
      recognition.start()
    } catch {
      current.current = null
      setListening(false)
    }
  }

  // Stops listening but keeps the words still being made out.
  const stop = () => {
    if (current.current) current.current.stop()
  }

  // Stops listening and drops anything still to come: for sending, or typing over it.
  const cancel = () => {
    const recognition = current.current
    current.current = null
    if (recognition) recognition.abort()
    setListening(false)
  }

  return { listening, problem, start, stop, cancel }
}
