// The app's mark: a timer with a little steam vent on top.
export default function Logo({ size = 34 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 34 34" aria-hidden="true">
      <circle cx="17" cy="19" r="12" fill="var(--tomato-soft)" stroke="var(--accent)" strokeWidth="2.5" />
      <path d="M17 12v7l4 3" stroke="var(--accent)" strokeWidth="2.5" fill="none" strokeLinecap="round" />
      <path d="M13 4h8" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" />
    </svg>
  )
}
