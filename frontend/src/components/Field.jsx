import { useEffect, useState } from 'react'

// An input that saves when you leave it (or press Enter), only if the value changed.
export function Field({ value, onSave, type = 'text', label, className = '', ...rest }) {
  const [draft, setDraft] = useState(value ?? '')
  useEffect(() => { setDraft(value ?? '') }, [value])
  function commit() {
    const next = type === 'number' ? (draft === '' ? null : Number(draft)) : draft
    if (String(next ?? '') !== String(value ?? '')) onSave(next)
  }
  const input = (
    <input
      type={type}
      value={draft}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => { if (e.key === 'Enter') e.currentTarget.blur() }}
      aria-label={label}
      className={className}
      {...rest}
    />
  )
  return label && !rest['data-bare'] ? <label className="field">{label}{input}</label> : input
}

export function Select({ value, onSave, options, label }) {
  return (
    <select value={value ?? ''} aria-label={label} onChange={(e) => onSave(e.target.value || null)}>
      {options.map(([v, text]) => <option key={v} value={v}>{text}</option>)}
    </select>
  )
}
