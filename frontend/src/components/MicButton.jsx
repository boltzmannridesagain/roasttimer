import { dictationSupported } from '../lib/dictation.js'

// The mic beside Send: press to speak, press again to stop. Red while it listens. Hidden where the browser can't
// recognise speech.
export default function MicButton({ dictation, text, disabled, onFocus }) {
  if (!dictationSupported()) return null
  function toggle() {
    if (dictation.listening) dictation.stop()
    else dictation.start(text)
    if (onFocus) onFocus()
  }
  const label = dictation.listening ? 'Stop listening' : 'Speak your message'
  return (
    <button type="button" className={`mic${dictation.listening ? ' listening' : ''}`} onClick={toggle} disabled={disabled}
      title={label} aria-label={label} aria-pressed={dictation.listening}>
      {dictation.listening ? (
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2" /></svg>
      ) : (
        <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
          <rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
        </svg>
      )}
    </button>
  )
}
