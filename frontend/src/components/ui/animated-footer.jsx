import React, { useEffect, useRef, useState } from 'react'
import { ArrowRight, Github, Shield } from 'lucide-react'
import { usePrefersReducedMotion } from '@/hooks/usePrefersReducedMotion'

const SUPPORTED_LANGUAGES = [
  'English',
  'Hindi',
  'Tamil',
  'Telugu',
  'Bengali',
  'Marathi',
  'Kannada',
  'Gujarati',
  'Punjabi',
  'Malayalam',
]

const AUTHORS = [
  { name: 'Atharv Gogia', url: 'https://github.com/AtharvGogia' },
  { name: 'Kunal Krishna', url: 'https://github.com/kunal12krishna' },
  { name: 'Arnav Shrivastava', url: 'https://github.com/Arnav-Shrivastava' },
]

const AnimatedFooter = ({
  barCount = 23,
  onStart,
  onFindSchemes,
  onSelectLanguage,
}) => {
  const prefersReducedMotion = usePrefersReducedMotion()
  const waveRefs = useRef([])
  const footerRef = useRef(null)
  const [isVisible, setIsVisible] = useState(false)
  const animationFrameRef = useRef(null)

  useEffect(() => {
    if (prefersReducedMotion) return
    const target = footerRef.current
    if (!target) return

    const observer = new IntersectionObserver(
      ([entry]) => {
        setIsVisible(entry.isIntersecting)
      },
      { threshold: 0.1 }
    )
    observer.observe(target)
    return () => observer.disconnect()
  }, [prefersReducedMotion])

  useEffect(() => {
    if (prefersReducedMotion || !isVisible) return

    let t = 0
    let isTabVisible = document.visibilityState !== 'hidden'

    const stopLoop = () => {
      if (animationFrameRef.current !== null) {
        cancelAnimationFrame(animationFrameRef.current)
        animationFrameRef.current = null
      }
    }

    const animateWave = () => {
      if (!isTabVisible) {
        animationFrameRef.current = null
        return
      }
      const waveElements = waveRefs.current
      let offset = 0
      waveElements.forEach((element, index) => {
        if (element) {
          offset += Math.max(0, 20 * Math.sin((t + index) * 0.3))
          element.style.transform = `translateY(${index + offset}px)`
        }
      })
      t += 0.1
      animationFrameRef.current = requestAnimationFrame(animateWave)
    }

    const handleVisibilityChange = () => {
      isTabVisible = document.visibilityState !== 'hidden'
      if (isTabVisible && animationFrameRef.current === null) {
        animationFrameRef.current = requestAnimationFrame(animateWave)
      } else if (!isTabVisible) {
        stopLoop()
      }
    }

    document.addEventListener('visibilitychange', handleVisibilityChange)
    animateWave()

    return () => {
      stopLoop()
      document.removeEventListener('visibilitychange', handleVisibilityChange)
    }
  }, [prefersReducedMotion, isVisible])

  return (
    <footer
      ref={footerRef}
      className="bg-[#0a0a0f] text-white relative flex flex-col w-full justify-between overflow-hidden"
    >
      {/* Radial glow at top */}
      <div
        aria-hidden="true"
        className="absolute top-0 left-1/2 -translate-x-1/2 w-[600px] max-w-full h-[300px] pointer-events-none"
        style={{
          backgroundImage: 'radial-gradient(ellipse at center top, rgba(255,153,51,0.06) 0%, transparent 70%)',
        }}
      />

      {/* Main content */}
      <div className="relative z-10 mx-auto max-w-6xl w-full px-4 sm:px-6 pt-16 pb-10">
        {/* Brand */}
        <div className="mb-12">
          <div className="flex items-center gap-2.5 mb-4">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-[#FF9933] to-[#E8601C] shadow-lg shadow-[#FF9933]/20">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path d="M12 2L3 7v10l9 5 9-5V7L12 2z" stroke="white" strokeWidth="2" strokeLinejoin="round" fill="rgba(255,255,255,0.15)" />
              </svg>
            </div>
            <span className="font-bold text-xl tracking-tight">Saarthi</span>
          </div>
          <p className="text-white/50 text-sm leading-relaxed mb-6 max-w-lg">
            Multilingual guide to Indian government schemes. Ask questions in your language or find the schemes you are eligible for.
          </p>
          <div className="flex items-center gap-1.5 text-white/35 text-xs">
            <Shield className="h-3 w-3" />
            <span>Free to use, no sign-up needed</span>
          </div>
        </div>

        {/* Dotted separator */}
        <div className="border-t border-dotted border-white/[0.08] mb-10" />

        {/* Link Groups Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8 mb-12">
          {/* Product */}
          <div>
            <h4 className="text-[10px] font-semibold uppercase tracking-widest text-white/30 mb-4">
              Product
            </h4>
            <ul className="space-y-2.5">
              <li>
                <button
                  type="button"
                  onClick={onStart}
                  className="text-sm text-white/50 hover:text-white/90 transition-colors cursor-pointer bg-transparent border-0 p-0 text-left"
                >
                  Chat
                </button>
              </li>
              <li>
                <button
                  type="button"
                  onClick={onFindSchemes}
                  className="text-sm text-white/50 hover:text-white/90 transition-colors cursor-pointer bg-transparent border-0 p-0 text-left"
                >
                  Find My Schemes
                </button>
              </li>
            </ul>
          </div>

          {/* Languages */}
          <div>
            <h4 className="text-[10px] font-semibold uppercase tracking-widest text-white/30 mb-4">
              Languages
            </h4>
            <ul className="grid grid-cols-2 gap-x-4 gap-y-2">
              {SUPPORTED_LANGUAGES.map((lang) => (
                <li key={lang}>
                  <button
                    type="button"
                    onClick={() => (onSelectLanguage ? onSelectLanguage(lang) : onStart?.())}
                    className="text-sm text-white/50 hover:text-white/90 transition-colors cursor-pointer bg-transparent border-0 p-0 text-left"
                  >
                    {lang}
                  </button>
                </li>
              ))}
            </ul>
          </div>

          {/* Built By — GitHub profiles */}
          <div>
            <h4 className="text-[10px] font-semibold uppercase tracking-widest text-white/30 mb-4">
              Built By
            </h4>
            <div className="flex flex-col gap-3">
              {AUTHORS.map((author) => (
                <a
                  key={author.url}
                  href={author.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="group flex items-center gap-2.5"
                >
                  <div className="flex h-8 w-8 items-center justify-center rounded-full border border-dotted border-white/15 group-hover:border-white/30 group-hover:bg-white/[0.04] transition-all flex-shrink-0">
                    <Github className="h-3.5 w-3.5 text-white/50 group-hover:text-white/80 transition-colors" />
                  </div>
                  <span className="text-sm text-white/50 group-hover:text-white/90 transition-colors">
                    {author.name}
                  </span>
                </a>
              ))}
            </div>
          </div>

          {/* Get Started */}
          <div>
            <h4 className="text-[10px] font-semibold uppercase tracking-widest text-white/30 mb-4">
              Get Started
            </h4>
            <div className="flex flex-col items-start gap-3">
              <button
                type="button"
                onClick={onStart}
                className="group inline-flex items-center gap-1.5 text-sm font-medium text-[#FF9933] hover:text-[#FFB366] transition-colors cursor-pointer bg-transparent border-0 p-0"
              >
                Ask Saarthi Free
                <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
              </button>
              <button
                type="button"
                onClick={onFindSchemes}
                className="group inline-flex items-center gap-1.5 text-sm font-medium text-white/60 hover:text-white transition-colors cursor-pointer bg-transparent border-0 p-0"
              >
                Find My Schemes
                <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
              </button>
            </div>
          </div>
        </div>

        {/* Dotted separator */}
        <div className="border-t border-dotted border-white/[0.08] mb-6" />

        {/* Bottom bar */}
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between text-xs text-white/40">
          <div className="space-y-1 text-center sm:text-left">
            <p>
              Built by{' '}
              {AUTHORS.map((author, i) => (
                <span key={author.url}>
                  <a
                    href={author.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-white/65 hover:text-white hover:underline transition-colors"
                  >
                    {author.name}
                  </a>
                  {i < AUTHORS.length - 2 ? ', ' : i === AUTHORS.length - 2 ? ' & ' : ''}
                </span>
              ))}
            </p>
            <p className="text-white/35">
              Continues the original Saarthi (
              <a
                href="https://github.com/kunal12krishna/Saarthi"
                target="_blank"
                rel="noopener noreferrer"
                className="text-white/55 hover:text-white hover:underline transition-colors"
              >
                kunal12krishna/Saarthi
              </a>
              {' · '}
              <a
                href="https://saarthi-zvd.pages.dev/"
                target="_blank"
                rel="noopener noreferrer"
                className="text-white/55 hover:text-white hover:underline transition-colors"
              >
                saarthi-zvd.pages.dev
              </a>
              )
            </p>
          </div>
          <button
            type="button"
            onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
            className="text-white/40 hover:text-white/80 transition-colors cursor-pointer bg-transparent border-0 self-center sm:self-auto"
          >
            Back to top ↑
          </button>
        </div>
      </div>

      {/* Wave bars animation — hidden for prefers-reduced-motion */}
      {!prefersReducedMotion && (
        <div aria-hidden="true" style={{ overflow: 'hidden', height: 200 }}>
          <div style={{ marginTop: 0 }}>
            {Array.from({ length: barCount }).map((_, index) => (
              <div
                key={index}
                ref={(el) => {
                  waveRefs.current[index] = el
                }}
                style={{
                  height: `${index + 1}px`,
                  backgroundColor: 'rgb(255, 255, 255)',
                  transition: 'transform 0.1s ease',
                  willChange: 'transform',
                  marginTop: '-2px',
                }}
              />
            ))}
          </div>
        </div>
      )}
    </footer>
  )
}

export default AnimatedFooter
