import React from 'react'

interface Props {
  size?: number
  dark?: boolean
  showText?: boolean
}

/**
 * Original OnlyMage geometric emblem — distinct hexagonal prism-lens badge
 * inspired by crisp modern creator-platform badges, NOT a copy of OnlyFans' mark.
 */
export const OnlyMageLogo: React.FC<Props> = ({ size = 34, dark = false, showText = true }) => {
  const accentStart = dark ? '#C77DFF' : '#00E65A'
  const accentEnd = dark ? '#8B1DE0' : '#00B347'

  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <svg width={size} height={size} viewBox="0 0 64 64" fill="none" aria-label="OnlyMage logo">
        <defs>
          <linearGradient id={dark ? 'omLogoDark' : 'omLogoLight'} x1="6" y1="6" x2="58" y2="58" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor={accentStart} />
            <stop offset="100%" stopColor={accentEnd} />
          </linearGradient>
        </defs>
        <path d="M32 3L55 16.5V47.5L32 61L9 47.5V16.5L32 3Z" fill={`url(#${dark ? 'omLogoDark' : 'omLogoLight'})`} />
        <circle cx="29" cy="31" r="13.5" stroke="#FFFFFF" strokeWidth="5.5" />
        <circle cx="29" cy="31" r="4.5" fill="#FFFFFF" />
        <path d="M40.5 23.5L51 19L45.5 34.5L39 39.5" stroke="#FFFFFF" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      {showText && (
        <div className="leading-none">
          <div className="text-lg font-extrabold tracking-tight">
            Only<span className="om-accent-text">Mage</span>
          </div>
          <div className="text-[10px] font-semibold tracking-widest uppercase opacity-60">by RORYROCKINLAND</div>
        </div>
      )}
    </div>
  )
}
