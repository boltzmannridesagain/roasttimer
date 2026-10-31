import qrcode from 'qrcode-generator'

// A QR code drawn as SVG squares, so it's crisp at any size and follows the page's colours (dark on light, always:
// phone cameras read that best).
export default function QRCode({ text, size = 168, label }) {
  const qr = qrcode(0, 'M')
  qr.addData(text)
  qr.make()
  const n = qr.getModuleCount()
  const margin = 2
  const cells = []
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) if (qr.isDark(r, c)) cells.push(`M${c + margin} ${r + margin}h1v1h-1z`)
  }
  const full = n + margin * 2
  return (
    <svg className="qr" width={size} height={size} viewBox={`0 0 ${full} ${full}`} role="img" aria-label={label || 'QR code'}
      shapeRendering="crispEdges">
      <rect width={full} height={full} fill="#FFFFFF" />
      <path d={cells.join('')} fill="#111111" />
    </svg>
  )
}
