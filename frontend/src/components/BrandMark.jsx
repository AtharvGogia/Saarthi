// Saarthi mark: a chariot wheel (a saarthi is a charioteer). Six spokes and a
// saffron hub keep it clearly distinct from the 24-spoke Ashoka Chakra.
const SPOKES = [0, 60, 120]

export default function BrandMark({ size = 32, className = '' }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      className={`shrink-0 rounded-[25%] shadow-sm shadow-black/20 ring-1 ring-inset ring-white/10 ${className}`}
      aria-hidden="true"
    >
      <rect width="48" height="48" rx="12" fill="#1E2140" />
      <circle cx="24" cy="24" r="13" stroke="#fff" strokeWidth="3.5" fill="none" />
      {SPOKES.map((angle) => (
        <line key={angle} x1="24" y1="11" x2="24" y2="37" stroke="#fff" strokeWidth="2.5" transform={`rotate(${angle} 24 24)`} />
      ))}
      <circle cx="24" cy="24" r="4.5" fill="#F08A24" />
    </svg>
  )
}
