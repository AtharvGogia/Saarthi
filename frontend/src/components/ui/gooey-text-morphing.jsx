import * as React from 'react'
import { cn } from '@/lib/utils'
import { usePrefersReducedMotion } from '@/hooks/usePrefersReducedMotion'

export function GooeyText({
  texts,
  morphTime = 1,
  cooldownTime = 0.25,
  className,
  textClassName,
}) {
  const prefersReducedMotion = usePrefersReducedMotion()
  const containerRef = React.useRef(null)
  const text1Ref = React.useRef(null)
  const text2Ref = React.useRef(null)

  React.useEffect(() => {
    if (prefersReducedMotion || !texts?.length) return

    let textIndex = texts.length - 1
    let time = new Date()
    let morph = 0
    let cooldown = cooldownTime
    let animId = null
    let isInView = true
    let isTabVisible = document.visibilityState !== 'hidden'

    if (text1Ref.current && text2Ref.current) {
      text1Ref.current.textContent = texts[textIndex % texts.length]
      text2Ref.current.textContent = texts[(textIndex + 1) % texts.length]
    }

    const setMorph = (fraction) => {
      if (text1Ref.current && text2Ref.current) {
        text2Ref.current.style.filter = `blur(${Math.min(8 / fraction - 8, 100)}px)`
        text2Ref.current.style.opacity = `${Math.pow(fraction, 0.4) * 100}%`

        const inv = 1 - fraction
        text1Ref.current.style.filter = `blur(${Math.min(8 / inv - 8, 100)}px)`
        text1Ref.current.style.opacity = `${Math.pow(inv, 0.4) * 100}%`
      }
    }

    const doCooldown = () => {
      morph = 0
      if (text1Ref.current && text2Ref.current) {
        text2Ref.current.style.filter = ''
        text2Ref.current.style.opacity = '100%'
        text1Ref.current.style.filter = ''
        text1Ref.current.style.opacity = '0%'
      }
    }

    const doMorph = () => {
      morph -= cooldown
      cooldown = 0
      let fraction = morph / morphTime

      if (fraction > 1) {
        cooldown = cooldownTime
        fraction = 1
      }

      setMorph(fraction)
    }

    const stopLoop = () => {
      if (animId !== null) {
        cancelAnimationFrame(animId)
        animId = null
      }
    }

    function animate() {
      if (!isInView || !isTabVisible) {
        animId = null
        return
      }
      animId = requestAnimationFrame(animate)
      const newTime = new Date()
      const shouldIncrementIndex = cooldown > 0
      const dt = Math.min((newTime.getTime() - time.getTime()) / 1000, 0.1)
      time = newTime

      cooldown -= dt

      if (cooldown <= 0) {
        if (shouldIncrementIndex) {
          textIndex = (textIndex + 1) % texts.length
          if (text1Ref.current && text2Ref.current) {
            text1Ref.current.textContent = texts[textIndex % texts.length]
            text2Ref.current.textContent = texts[(textIndex + 1) % texts.length]
          }
        }
        doMorph()
      } else {
        doCooldown()
      }
    }

    const startLoop = () => {
      if (isInView && isTabVisible && animId === null) {
        time = new Date()
        animId = requestAnimationFrame(animate)
      }
    }

    const handleVisibilityChange = () => {
      isTabVisible = document.visibilityState !== 'hidden'
      if (isTabVisible) startLoop()
      else stopLoop()
    }

    const observer = new IntersectionObserver(
      ([entry]) => {
        isInView = entry.isIntersecting
        if (isInView) startLoop()
        else stopLoop()
      },
      { threshold: 0 }
    )

    if (containerRef.current) observer.observe(containerRef.current)
    document.addEventListener('visibilitychange', handleVisibilityChange)
    startLoop()

    return () => {
      stopLoop()
      observer.disconnect()
      document.removeEventListener('visibilitychange', handleVisibilityChange)
    }
  }, [prefersReducedMotion, texts, morphTime, cooldownTime])

  if (prefersReducedMotion) {
    return (
      <div className={cn('relative flex items-center justify-center', className)}>
        <span className={cn('inline-block select-none text-center text-foreground', textClassName)}>
          {texts?.[0] ?? ''}
        </span>
      </div>
    )
  }

  return (
    <div ref={containerRef} className={cn('relative flex items-center justify-center', className)}>
      <svg className="absolute h-0 w-0" aria-hidden="true" focusable="false">
        <defs>
          <filter id="threshold">
            <feColorMatrix
              in="SourceGraphic"
              type="matrix"
              values="1 0 0 0 0
                      0 1 0 0 0
                      0 0 1 0 0
                      0 0 0 255 -140"
            />
          </filter>
        </defs>
      </svg>

      <div
        className="flex items-center justify-center w-full h-full"
        style={{ filter: 'url(#threshold)' }}
      >
        <span
          ref={text1Ref}
          className={cn(
            'absolute inline-block select-none text-center',
            'text-foreground',
            textClassName
          )}
        />
        <span
          ref={text2Ref}
          className={cn(
            'absolute inline-block select-none text-center',
            'text-foreground',
            textClassName
          )}
        />
      </div>
    </div>
  )
}
