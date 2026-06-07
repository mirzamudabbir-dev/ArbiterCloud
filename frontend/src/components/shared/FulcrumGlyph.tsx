export interface FulcrumGlyphProps {
  size?: number
  className?: string
}

export default function FulcrumGlyph({ size = 16, className }: FulcrumGlyphProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 16 16"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className={className}
      style={{ flexShrink: 0 }}
    >
      <line x1="1.5" y1="5" x2="14.5" y2="5" stroke="currentColor" strokeWidth="1.25" strokeLinecap="round" />
      <path d="M8 5 L5 12 L11 12 Z" stroke="currentColor" strokeWidth="1.25" strokeLinejoin="round" />
      <line x1="3" y1="13" x2="13" y2="13" stroke="currentColor" strokeWidth="1.25" strokeLinecap="round" />
    </svg>
  )
}
