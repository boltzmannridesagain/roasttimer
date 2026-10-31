// Small line icons, drawn in the current text colour.
const base = { width: 22, height: 22, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true }

export const Check = (p) => <svg {...base} {...p}><path d="M5 12l5 5 9-10" /></svg>
export const Oven = (p) => <svg {...base} {...p}><rect x="4" y="5" width="16" height="15" rx="2" /><path d="M4 9h16M8 7h.01M12 7h.01" /></svg>
export const Pan = (p) => <svg {...base} {...p}><path d="M3 12h13a0 0 0 0 1 0 0 5 5 0 0 1-5 5H8a5 5 0 0 1-5-5zM16 12h5" /></svg>
export const Knife = (p) => <svg {...base} {...p}><path d="M4 20l9-9M14 4l6 6-5 5-6-6z" /></svg>
export const Plate = (p) => <svg {...base} {...p}><path d="M3 15h18M5 15a7 7 0 0 1 14 0M12 6v2" /></svg>
export const Bulb = (p) => <svg {...base} {...p}><path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-4 10.5c.8.8 1 1.5 1 2.5h6c0-1 .2-1.7 1-2.5A6 6 0 0 0 12 3z" /></svg>
export const Cup = (p) => <svg {...base} {...p}><path d="M5 9h11v5a5 5 0 0 1-5 5h-1a5 5 0 0 1-5-5zM16 10h1a2 2 0 0 1 0 4h-1M8 3v3M12 3v3" /></svg>
export const Alert = (p) => <svg {...base} {...p}><path d="M12 9v4M12 17h.01M10.3 3.9L2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" /></svg>
export const Chef = (p) => <svg {...base} {...p}><path d="M7 13a4 4 0 0 1-1-7.9A5 5 0 0 1 15 4a4 4 0 0 1 3 7v2H7zM7 13v6h11v-6" /></svg>
export const Undo = (p) => <svg {...base} {...p}><path d="M9 14L4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3" /></svg>
export const Plus = (p) => <svg {...base} {...p}><path d="M12 5v14M5 12h14" /></svg>
export const Group = (p) => <svg {...base} {...p}><circle cx="7" cy="8" r="3" /><circle cx="17" cy="8" r="3" /><circle cx="12" cy="16" r="3" /></svg>
export const Roast = (p) => <svg {...base} {...p}><path d="M6 14c0-4 3-8 6-8s6 4 6 8-3 5-6 5-6-1-6-5zM4 21h16" /></svg>
