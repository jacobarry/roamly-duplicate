// src/components/HeroBanner.jsx
import React, { useState, useMemo } from 'react'

/**
 * Full-bleed hero banner with overlay text.
 *
 * Props:
 * - src: string (image url)
 * - title?: string
 * - subtitle?: string
 * - height?: "sm" | "md" | "lg" (default: "lg")
 * - align?: "bottom-left" | "bottom-center" | "bottom-right" |
 *           "center-left" | "center" | "center-right" (default: "bottom-left")
 * - darken?: number (0..1 overlay amount, default 0.35)
 * - className?: string
 * - fallback?: string
 */
export default function HeroBanner({
  src,
  title,
  subtitle,
  height = 'lg',
  align = 'bottom-left',
  darken = 0.35,
  className = '',
  fallback = '/static/img/fallback.jpg',
}) {
  const [imgSrc, setImgSrc] = useState(src || fallback)

  const overlayClass = useMemo(() => {
    const pct = Math.max(0, Math.min(1, darken)) * 100
    const steps = [0, 5, 10, 20, 30, 40, 50, 60]
    const picked = steps.reduce((a, b) =>
      Math.abs(b - pct) < Math.abs(a - pct) ? b : a
    )
    return picked > 0 ? `bg-black/${picked}` : ''
  }, [darken])

  const HEIGHTS = {
    sm: 'h-40 md:h-52 lg:h-60',
    md: 'h-48 md:h-64 lg:h-72',
    lg: 'h-56 md:h-72 lg:h-80',
  }

  const alignCls =
    {
      'bottom-left': 'items-end justify-start',
      'bottom-center': 'items-end justify-center',
      'bottom-right': 'items-end justify-end',
      'center-left': 'items-center justify-start',
      center: 'items-center justify-center',
      'center-right': 'items-center justify-end',
    }[align] || 'items-end justify-start'

  if (!src && !fallback) return null

  return (
    <div className={`relative w-full ${className}`}>
      {/* Image layer (non-interactive so it doesn't steal clicks/drags) */}
      <div className={`${HEIGHTS[height] || HEIGHTS.lg} w-full bg-gray-200`}>
        <img
          src={imgSrc}
          alt={title ? `${title} cover photo` : 'Destination cover photo'}
          className="block h-full w-full select-none object-cover pointer-events-none"
          loading="lazy"
          onError={() => setImgSrc(fallback)}
        />
      </div>

      {/* Overlay layer: DO NOT capture events */}
      <div className={`absolute inset-0 z-0 ${overlayClass} pointer-events-none`}>
        <div className={`flex h-full w-full ${alignCls}`}>
          {/* Text: allow events (e.g., tooltips/links you might add later) */}
          <div className="pointer-events-auto px-4 pb-4 md:px-6 md:pb-6">
            {title ? (
              <div className="text-xl md:text-3xl font-semibold text-white drop-shadow">
                {title}
              </div>
            ) : null}
            {subtitle ? (
              <div className="mt-0.5 text-sm md:text-base text-white/85 drop-shadow-sm">
                {subtitle}
              </div>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  )
}