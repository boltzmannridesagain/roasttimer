// The little kitchen scenes the chat plays while it works out an answer (see Thinking.jsx). Their movement is
// in styles.css under "The chat's thinking scenes"; each part moves around its own box.
export const SCENES = {
  timer: (
    <svg className="scene-art" viewBox="0 0 80 56" aria-hidden="true">
      <g className="t-face">
        <rect className="t-button" x="34" y="3" width="12" height="6" rx="3" fill="var(--accent)" />
        <circle cx="40" cy="31" r="19" fill="var(--tomato-soft)" stroke="var(--accent)" strokeWidth="3" />
        <g stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" opacity="0.55">
          <line x1="40" y1="16" x2="40" y2="19" /><line x1="55" y1="31" x2="52" y2="31" />
          <line x1="40" y1="46" x2="40" y2="43" /><line x1="25" y1="31" x2="28" y2="31" />
        </g>
        <line className="t-hand" x1="40" y1="31" x2="40" y2="19" stroke="var(--accent)" strokeWidth="3" strokeLinecap="round" />
        <circle cx="40" cy="31" r="2.6" fill="var(--accent)" />
      </g>
    </svg>
  ),

  pot: (
    <svg className="scene-art" viewBox="0 0 80 56" aria-hidden="true">
      <g fill="none" stroke="var(--muted)" strokeWidth="2" strokeLinecap="round">
        <path className="p-steam" d="M32 14c-2-3 2-5 0-8" />
        <path className="p-steam d1" d="M40 13c-2-3 2-5 0-8" />
        <path className="p-steam d2" d="M48 14c-2-3 2-5 0-8" />
      </g>
      <g className="p-lid">
        <circle cx="40" cy="17.5" r="2.6" fill="var(--oven-hot)" />
        <rect x="20" y="19" width="40" height="5" rx="2.5" fill="var(--oven-hot)" />
      </g>
      <rect x="13" y="27" width="8" height="4" rx="2" fill="var(--accent)" />
      <rect x="59" y="27" width="8" height="4" rx="2" fill="var(--accent)" />
      <rect x="19" y="24" width="42" height="21" rx="5" fill="var(--accent)" />
      <rect x="23" y="28" width="34" height="3" rx="1.5" fill="var(--accent-ink)" opacity="0.25" />
      <path className="p-flame" d="M30 53c-2.5 0-3.5-2-2-4.5l2-3 2 3c1.5 2.5.5 4.5-2 4.5z" fill="var(--hob)" />
      <path className="p-flame d1s" d="M40 53c-2.5 0-3.5-2-2-4.5l2-3 2 3c1.5 2.5.5 4.5-2 4.5z" fill="var(--hob)" />
      <path className="p-flame d2s" d="M50 53c-2.5 0-3.5-2-2-4.5l2-3 2 3c1.5 2.5.5 4.5-2 4.5z" fill="var(--hob)" />
    </svg>
  ),

  oven: (
    <svg className="scene-art" viewBox="0 0 80 56" aria-hidden="true">
      <rect x="16" y="3" width="48" height="50" rx="7" fill="var(--card)" stroke="var(--ink-2)" strokeWidth="2.5" />
      <line x1="16" y1="15" x2="64" y2="15" stroke="var(--ink-2)" strokeWidth="2" />
      <g className="o-knob"><circle cx="25" cy="9" r="3" fill="var(--rest-a)" stroke="var(--ink-2)" strokeWidth="1.5" /><line x1="25" y1="9" x2="25" y2="6.5" stroke="var(--ink-2)" strokeWidth="1.5" strokeLinecap="round" /></g>
      <g className="o-knob"><circle cx="34" cy="9" r="3" fill="var(--rest-a)" stroke="var(--ink-2)" strokeWidth="1.5" /><line x1="34" y1="9" x2="34" y2="6.5" stroke="var(--ink-2)" strokeWidth="1.5" strokeLinecap="round" /></g>
      <circle className="o-light" cx="56" cy="9" r="2.4" fill="var(--accent)" />
      <rect x="22" y="20" width="36" height="27" rx="5" fill="var(--butter-soft)" stroke="var(--ink-2)" strokeWidth="1.5" />
      <rect className="o-glow" x="23" y="21" width="34" height="25" rx="4" fill="var(--butter)" />
      <g fill="none" stroke="var(--oven-hot)" strokeWidth="1.5" strokeLinecap="round">
        <path className="o-heat" d="M33 32c-1.5-2 1.5-3.5 0-5.5" />
        <path className="o-heat d1" d="M40 31c-1.5-2 1.5-3.5 0-5.5" />
        <path className="o-heat d2" d="M47 32c-1.5-2 1.5-3.5 0-5.5" />
      </g>
      <line x1="25" y1="43" x2="55" y2="43" stroke="var(--ink-2)" strokeWidth="1.5" strokeLinecap="round" />
      <circle className="o-roast" cx="31.5" cy="38" r="2.6" fill="var(--counter)" />
      <circle className="o-roast" cx="48.5" cy="38" r="2.6" fill="var(--counter)" />
      <ellipse className="o-roast" cx="40" cy="38" rx="8.5" ry="5" fill="var(--counter)" />
    </svg>
  ),

  chop: (
    <svg className="scene-art" viewBox="0 0 80 56" aria-hidden="true">
      <rect x="4" y="45" width="72" height="7" rx="3.5" fill="var(--counter)" />
      <path d="M6 37l5-3 4 3-5 3z" fill="var(--other)" />
      <path d="M8 31l6 4-3 3z" fill="var(--other)" />
      <path d="M13 38c0-3 2-5 5-5h17v12H18c-3 0-5-3-5-7z" fill="var(--oven)" />
      <g fill="var(--oven)" stroke="var(--oven-hot)" strokeWidth="1">
        <ellipse className="c-coin" cx="44" cy="41" rx="2.6" ry="4.2" />
        <ellipse className="c-coin d1" cx="44" cy="41" rx="2.6" ry="4.2" />
        <ellipse className="c-coin d2" cx="44" cy="41" rx="2.6" ry="4.2" />
      </g>
      <g className="c-knife">
        <rect x="35" y="4" width="7" height="13" rx="2.5" fill="var(--ink-2)" />
        <path d="M35 17h7v25c0 2-1.5 3-3 3h-1c-2 0-3-1.5-3-3z" fill="var(--blade)" stroke="var(--steel)" strokeWidth="1.5" />
      </g>
    </svg>
  ),

  plan: (
    <svg className="scene-art" viewBox="0 0 80 56" aria-hidden="true">
      <g fill="none" stroke="var(--muted)" strokeWidth="1.5" strokeLinecap="round">
        <path className="p-steam" d="M9 28c-1.5-2 1.5-3.5 0-5.5" />
        <path className="p-steam d1" d="M15 28c-1.5-2 1.5-3.5 0-5.5" />
      </g>
      <path d="M4 36H2.5a4 4 0 0 0 0 8H4" fill="none" stroke="var(--hob)" strokeWidth="2" />
      <rect x="4" y="31" width="16" height="19" rx="3.5" fill="var(--hob)" />
      <rect x="6.5" y="34" width="11" height="2.5" rx="1.25" fill="var(--card)" opacity="0.35" />
      <g transform="rotate(-3 49 29)">
        <rect x="24" y="6" width="50" height="46" rx="4" fill="var(--card)" stroke="var(--ink-2)" strokeWidth="1.5" />
        <line x1="37" y1="10" x2="37" y2="50" stroke="var(--oven)" strokeWidth="1" opacity="0.5" />
        <g fill="var(--card)" stroke="var(--ink-2)" strokeWidth="1.3">
          <circle cx="33" cy="6" r="2" /><circle cx="43" cy="6" r="2" /><circle cx="53" cy="6" r="2" /><circle cx="63" cy="6" r="2" />
        </g>
        <g fill="none" stroke="var(--muted)" strokeWidth="1.2">
          <rect x="29" y="15" width="6" height="6" rx="1.5" /><rect x="29" y="23" width="6" height="6" rx="1.5" />
          <rect x="29" y="31" width="6" height="6" rx="1.5" /><rect x="29" y="39" width="6" height="6" rx="1.5" />
        </g>
        <g fill="none" stroke="var(--sage-ink)" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path className="n-tick r0" d="M30.3 18l1.7 1.8 3.2-3.6" />
          <path className="n-tick r1" d="M30.3 26l1.7 1.8 3.2-3.6" />
          <path className="n-tick r2" d="M30.3 34l1.7 1.8 3.2-3.6" />
          <path className="n-tick r3" d="M30.3 42l1.7 1.8 3.2-3.6" />
        </g>
        <g fill="none" stroke="var(--ink-2)" strokeWidth="1.4" strokeLinecap="round">
          <path className="n-line r0" pathLength="1" d="M39 18c3-2 5 2 8 0s5 2 8 0 5 2 8 0" />
          <path className="n-line r1" pathLength="1" d="M39 26c3-2 5 2 8 0s5 2 8 0 5 2 8 0" />
          <path className="n-line r2" pathLength="1" d="M39 34c3-2 5 2 8 0s5 2 8 0 5 2 8 0" />
          <path className="n-line r3" pathLength="1" d="M39 42c3-2 5 2 8 0s5 2 8 0 5 2 8 0" />
        </g>
        <g className="n-pencil">
          <g transform="translate(39 18) rotate(-55)">
            <path d="M0 0l5-2.2v4.4z" fill="var(--butter-soft)" stroke="var(--ink-2)" strokeWidth="0.8" strokeLinejoin="round" />
            <path d="M0 0l1.8-.8v1.6z" fill="var(--ink-2)" />
            <rect x="5" y="-2.2" width="17" height="4.4" fill="var(--butter)" />
            <rect x="22" y="-2.2" width="2.5" height="4.4" fill="var(--steel)" />
            <rect x="24.5" y="-2.2" width="3.5" height="4.4" rx="1.5" fill="var(--oven)" />
          </g>
        </g>
      </g>
    </svg>
  ),

  peas: (
    <svg className="scene-art" viewBox="0 0 80 56" aria-hidden="true">
      <circle className="f-pea" cx="24" cy="34" r="5" fill="var(--other)" />
      <circle className="f-pea d1s" cx="36" cy="34" r="5" fill="var(--other)" />
      <circle className="f-pea d2s" cx="48" cy="34" r="5" fill="var(--other)" />
      <g className="f-pan">
        <path d="M10 39h50c0 6-5 10-11 10H21c-6 0-11-4-11-10z" fill="var(--ink-2)" />
        <rect x="58" y="38" width="20" height="4.5" rx="2.25" fill="var(--ink-2)" />
      </g>
    </svg>
  ),

  bbq: (
    <svg className="scene-art" viewBox="0 0 80 56" aria-hidden="true">
      <g fill="none" stroke="var(--muted)" strokeWidth="2" strokeLinecap="round">
        <path className="b-smoke" d="M28 13c-2-3 2-5 0-8" />
        <path className="b-smoke d1" d="M41 11c-2-3 2-5 0-8" />
        <path className="b-smoke d2" d="M54 13c-2-3 2-5 0-8" />
      </g>
      <path className="p-flame" d="M17 26c-2.5 0-3.5-2-2-4.5l2-3 2 3c1.5 2.5.5 4.5-2 4.5z" fill="var(--butter)" />
      <path className="p-flame d1s" d="M40 26c-2.5 0-3.5-2-2-4.5l2-3 2 3c1.5 2.5.5 4.5-2 4.5z" fill="var(--accent)" />
      <path className="p-flame d2s" d="M63 26c-2.5 0-3.5-2-2-4.5l2-3 2 3c1.5 2.5.5 4.5-2 4.5z" fill="var(--butter)" />
      <line x1="12" y1="26.5" x2="68" y2="26.5" stroke="var(--steel)" strokeWidth="2.5" strokeLinecap="round" />
      <g className="b-sausage">
        <rect x="21" y="19" width="16" height="6.5" rx="3.25" fill="var(--oven)" />
        <path d="M26 19.5v5.5M32 19.5v5.5" stroke="var(--oven-hot)" strokeWidth="1.3" />
      </g>
      <g className="b-sausage d1">
        <rect x="43" y="19" width="16" height="6.5" rx="3.25" fill="var(--oven)" />
        <path d="M48 19.5v5.5M54 19.5v5.5" stroke="var(--oven-hot)" strokeWidth="1.3" />
      </g>
      <path d="M14 28h52c0 9-11 14-26 14S14 37 14 28z" fill="var(--ink-2)" />
      <g stroke="var(--ink-2)" strokeWidth="2.5" strokeLinecap="round">
        <line x1="26" y1="40" x2="20" y2="53" /><line x1="54" y1="40" x2="60" y2="53" /><line x1="40" y1="42" x2="40" y2="53" />
      </g>
    </svg>
  ),

  mixer: (
    <svg className="scene-art" viewBox="0 0 80 56" aria-hidden="true">
      <circle className="m-splat" cx="24" cy="31" r="1.8" fill="var(--butter)" />
      <circle className="m-splat r" cx="48" cy="30" r="1.8" fill="var(--butter)" />
      <g className="m-body">
        <rect x="12" y="48" width="50" height="5" rx="2.5" fill="var(--accent)" />
        <rect x="50" y="14" width="10" height="36" rx="4" fill="var(--accent)" />
        <g className="m-whisk">
          <line x1="36" y1="20" x2="36" y2="25" stroke="var(--steel)" strokeWidth="2" />
          <ellipse cx="36" cy="31" rx="5" ry="7" fill="none" stroke="var(--steel)" strokeWidth="1.6" />
          <line x1="36" y1="24" x2="36" y2="38" stroke="var(--steel)" strokeWidth="1.3" />
        </g>
        <path d="M20 34h32l-3 12c-.5 2-2 3-4 3H27c-2 0-3.5-1-4-3z" fill="var(--blade)" stroke="var(--steel)" strokeWidth="1.5" />
        <ellipse cx="36" cy="34.5" rx="15" ry="2.5" fill="var(--butter)" />
        <rect x="18" y="9" width="44" height="12" rx="6" fill="var(--accent)" />
        <rect x="24" y="12" width="20" height="2.5" rx="1.25" fill="var(--accent-ink)" opacity="0.3" />
      </g>
    </svg>
  ),

  airfryer: (
    <svg className="scene-art" viewBox="0 0 80 56" aria-hidden="true">
      <g className="a-drawer">
        <g className="a-chips" fill="var(--counter)" stroke="var(--butter-ink)" strokeWidth="0.6">
          <rect x="39" y="24" width="3" height="9" rx="1" transform="rotate(-14 40.5 28.5)" />
          <rect x="44" y="23" width="3" height="10" rx="1" transform="rotate(8 45.5 28)" />
          <rect x="49" y="24" width="3" height="9" rx="1" transform="rotate(-6 50.5 28.5)" />
          <rect x="54" y="25" width="3" height="8" rx="1" transform="rotate(16 55.5 29)" />
        </g>
        <rect x="36" y="30" width="28" height="16" rx="3" fill="var(--steel)" />
      </g>
      <rect x="34" y="6" width="34" height="46" rx="9" fill="var(--ink-2)" />
      <rect x="42" y="12" width="18" height="7" rx="2" fill="var(--soft)" />
      <circle className="o-light" cx="51" cy="15.5" r="1.8" fill="var(--accent)" />
      <g className="a-drawer">
        <rect x="31" y="28" width="6" height="20" rx="2.5" fill="var(--ink-2)" stroke="var(--card)" strokeWidth="1" />
        <rect x="22" y="35" width="10" height="5" rx="2.5" fill="var(--accent)" />
      </g>
    </svg>
  ),

  microwave: (
    <svg className="scene-art" viewBox="0 0 80 56" aria-hidden="true">
      <rect x="6" y="9" width="66" height="40" rx="6" fill="var(--card)" stroke="var(--ink-2)" strokeWidth="2.5" />
      <rect x="12" y="15" width="40" height="28" rx="4" fill="var(--butter-soft)" stroke="var(--ink-2)" strokeWidth="1.5" />
      <rect className="o-glow" x="13" y="16" width="38" height="26" rx="3" fill="var(--butter)" />
      <g fill="none" stroke="var(--muted)" strokeWidth="1.5" strokeLinecap="round">
        <path className="w-steam" d="M29 27c-1.5-2 1.5-3.5 0-5.5" />
        <path className="w-steam d1" d="M35 27c-1.5-2 1.5-3.5 0-5.5" />
      </g>
      <ellipse cx="32" cy="38.5" rx="14" ry="2.6" fill="var(--steel)" />
      <path d="M24 29h16c0 5-3.5 8.5-8 8.5s-8-3.5-8-8.5z" fill="var(--microwave)" />
      <rect className="w-stripe" x="26" y="30" width="2.5" height="5" rx="1.25" fill="var(--card)" />
      <rect x="57" y="15" width="11" height="7" rx="1.5" fill="var(--ink-2)" />
      <circle className="o-light" cx="62.5" cy="18.5" r="1.4" fill="var(--butter)" />
      <g fill="var(--rest-a)" stroke="var(--ink-2)" strokeWidth="1">
        <circle cx="60" cy="27" r="1.7" /><circle cx="65.5" cy="27" r="1.7" />
        <circle cx="60" cy="32" r="1.7" /><circle cx="65.5" cy="32" r="1.7" />
        <circle cx="62.7" cy="41" r="3.2" />
      </g>
      <g className="w-ding" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round">
        <line x1="73" y1="7" x2="77" y2="3" /><line x1="75" y1="11" x2="80" y2="10" /><line x1="69" y1="5" x2="70" y2="0.5" />
      </g>
    </svg>
  ),

  slow: (
    <svg className="scene-art" viewBox="0 0 80 56" aria-hidden="true">
      <g fill="var(--muted)">
        <text className="s-z" x="58" y="16" style={{ font: '600 7px var(--display)' }}>z</text>
        <text className="s-z d1" x="58" y="16" style={{ font: '600 9px var(--display)' }}>z</text>
        <text className="s-z d2" x="58" y="16" style={{ font: '600 11px var(--display)' }}>z</text>
      </g>
      <rect x="9" y="30" width="7" height="4" rx="2" fill="var(--ink-2)" />
      <rect x="64" y="30" width="7" height="4" rx="2" fill="var(--ink-2)" />
      <path d="M14 26h52v14c0 6-5 10-11 10H25c-6 0-11-4-11-10z" fill="var(--steel)" />
      <circle cx="40" cy="40" r="4" fill="var(--card)" stroke="var(--ink-2)" strokeWidth="1.5" />
      <line x1="40" y1="40" x2="37.5" y2="37.5" stroke="var(--ink-2)" strokeWidth="1.5" strokeLinecap="round" />
      <circle className="o-light" cx="50" cy="40" r="1.6" fill="var(--accent)" />
      <g className="s-lid">
        <path d="M16 26c0-6 10-9 24-9s24 3 24 9z" fill="var(--butter-soft)" stroke="var(--ink-2)" strokeWidth="1.5" />
        <circle className="s-bubble" cx="31" cy="22.5" r="2" fill="none" stroke="var(--oven-hot)" strokeWidth="1.2" />
        <circle className="s-bubble d1" cx="47" cy="22" r="1.6" fill="none" stroke="var(--oven-hot)" strokeWidth="1.2" />
        <rect x="36" y="13" width="8" height="5" rx="2.5" fill="var(--ink-2)" />
      </g>
    </svg>
  ),
}
