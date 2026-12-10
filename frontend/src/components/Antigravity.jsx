import React, { useRef, useEffect, useCallback } from 'react'
import { usePrefersReducedMotion } from '@/hooks/usePrefersReducedMotion'

export default function Antigravity({
  particleColor = '#FF9933',
  backgroundColor = 'transparent',
  particleCount = 80,
  mobileParticleCount = 30,
  interactionRadius = 150,
  speed = 0.3,
  particleSize = 2,
}) {
  const prefersReducedMotion = usePrefersReducedMotion()
  const canvasRef = useRef(null)
  const particlesRef = useRef([])
  const mouseRef = useRef({ x: -9999, y: -9999 })
  const animRef = useRef(null)

  const initParticles = useCallback((width, height) => {
    const isSmallScreen = typeof window !== 'undefined' && window.innerWidth <= 640
    const count = isSmallScreen ? Math.min(particleCount, mobileParticleCount) : particleCount
    const particles = []
    for (let i = 0; i < count; i++) {
      particles.push({
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * speed,
        vy: (Math.random() - 0.5) * speed,
        size: Math.random() * particleSize + 0.5,
        opacity: Math.random() * 0.5 + 0.3,
      })
    }
    return particles
  }, [particleCount, mobileParticleCount, speed, particleSize])

  useEffect(() => {
    if (prefersReducedMotion) return
    const canvas = canvasRef.current
    if (!canvas || !canvas.parentElement) return

    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const parent = canvas.parentElement
    let width = parent.clientWidth
    let height = parent.clientHeight
    canvas.width = width
    canvas.height = height

    particlesRef.current = initParticles(width, height)

    let isInView = true
    let isTabVisible = document.visibilityState !== 'hidden'

    const stopLoop = () => {
      if (animRef.current !== null) {
        cancelAnimationFrame(animRef.current)
        animRef.current = null
      }
    }

    const animate = () => {
      if (!isInView || !isTabVisible) {
        animRef.current = null
        return
      }

      ctx.clearRect(0, 0, width, height)

      if (backgroundColor !== 'transparent') {
        ctx.fillStyle = backgroundColor
        ctx.fillRect(0, 0, width, height)
      }

      const particles = particlesRef.current
      const mouse = mouseRef.current

      for (let i = 0; i < particles.length; i++) {
        const p = particles[i]

        // Cursor repulsion
        const dx = p.x - mouse.x
        const dy = p.y - mouse.y
        const dist = Math.sqrt(dx * dx + dy * dy)

        if (dist < interactionRadius && dist > 0) {
          const force = (interactionRadius - dist) / interactionRadius
          const angle = Math.atan2(dy, dx)
          p.vx += Math.cos(angle) * force * 0.6
          p.vy += Math.sin(angle) * force * 0.6
        }

        // Friction
        p.vx *= 0.98
        p.vy *= 0.98

        // Re-add base drift so particles don't stop
        p.vx += (Math.random() - 0.5) * 0.02
        p.vy += (Math.random() - 0.5) * 0.02

        p.x += p.vx
        p.y += p.vy

        // Wrap around edges
        if (p.x < -10) p.x = width + 10
        if (p.x > width + 10) p.x = -10
        if (p.y < -10) p.y = height + 10
        if (p.y > height + 10) p.y = -10

        // Draw particle
        ctx.beginPath()
        ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2)
        ctx.fillStyle = particleColor
        ctx.globalAlpha = p.opacity
        ctx.fill()

        // Draw connections
        for (let j = i + 1; j < particles.length; j++) {
          const p2 = particles[j]
          const d = Math.sqrt(
            (p.x - p2.x) ** 2 + (p.y - p2.y) ** 2
          )
          if (d < 120) {
            ctx.beginPath()
            ctx.moveTo(p.x, p.y)
            ctx.lineTo(p2.x, p2.y)
            ctx.strokeStyle = particleColor
            ctx.globalAlpha = (1 - d / 120) * 0.15
            ctx.lineWidth = 0.5
            ctx.stroke()
          }
        }
      }

      ctx.globalAlpha = 1
      animRef.current = requestAnimationFrame(animate)
    }

    const startLoop = () => {
      if (isInView && isTabVisible && animRef.current === null) {
        animRef.current = requestAnimationFrame(animate)
      }
    }

    const handleResize = () => {
      width = parent.clientWidth
      height = parent.clientHeight
      canvas.width = width
      canvas.height = height
      particlesRef.current = initParticles(width, height)
    }

    const handleMouseMove = (e) => {
      const rect = canvas.getBoundingClientRect()
      mouseRef.current = {
        x: e.clientX - rect.left,
        y: e.clientY - rect.top,
      }
    }

    const handleMouseLeave = () => {
      mouseRef.current = { x: -9999, y: -9999 }
    }

    const handleVisibilityChange = () => {
      isTabVisible = document.visibilityState !== 'hidden'
      if (isTabVisible) {
        startLoop()
      } else {
        stopLoop()
      }
    }

    const observer = new IntersectionObserver(
      ([entry]) => {
        isInView = entry.isIntersecting
        if (isInView) {
          startLoop()
        } else {
          stopLoop()
        }
      },
      { threshold: 0 }
    )
    observer.observe(canvas)

    parent.addEventListener('mousemove', handleMouseMove)
    parent.addEventListener('mouseleave', handleMouseLeave)
    window.addEventListener('resize', handleResize)
    document.addEventListener('visibilitychange', handleVisibilityChange)

    startLoop()

    return () => {
      stopLoop()
      observer.disconnect()
      parent.removeEventListener('mousemove', handleMouseMove)
      parent.removeEventListener('mouseleave', handleMouseLeave)
      window.removeEventListener('resize', handleResize)
      document.removeEventListener('visibilitychange', handleVisibilityChange)
    }
  }, [prefersReducedMotion, particleColor, backgroundColor, interactionRadius, initParticles])

  if (prefersReducedMotion) return null

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      style={{
        position: 'absolute',
        inset: 0,
        width: '100%',
        height: '100%',
        zIndex: 0,
        pointerEvents: 'none',
      }}
    />
  )
}
