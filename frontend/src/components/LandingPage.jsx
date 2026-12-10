import React, { Suspense, lazy, useEffect, useRef, useState } from 'react'
import { motion, MotionConfig } from 'framer-motion'
import { Badge } from '@/components/ui/badge'
import { ArrowRight, ChevronRight, Languages, Target } from 'lucide-react'
import Navbar from './Navbar'
import Hero from './Hero'
import FeatureCards from './FeatureCards'
import CaseStudy from './CaseStudy'
import HowItWorks from './HowItWorks'
import MagneticButton from './MagneticButton'
import AnimatedFooter from '@/components/ui/animated-footer'
import { ContainerScroll } from '@/components/ui/container-scroll-animation'
import { usePrefersReducedMotion } from '@/hooks/usePrefersReducedMotion'

const SpiralAnimation = lazy(() => import('@/components/ui/spiral-animation'))

export default function LandingPage({ onStart, onFindSchemes, onSelectLanguage }) {
  const prefersReducedMotion = usePrefersReducedMotion()
  const ctaRef = useRef(null)
  const [shouldLoadSpiral, setShouldLoadSpiral] = useState(false)

  useEffect(() => {
    if (prefersReducedMotion || shouldLoadSpiral) return
    const target = ctaRef.current
    if (!target) return

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setShouldLoadSpiral(true)
          observer.disconnect()
        }
      },
      { rootMargin: '250px' }
    )
    observer.observe(target)
    return () => observer.disconnect()
  }, [prefersReducedMotion, shouldLoadSpiral])

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen bg-white text-foreground font-sans overflow-x-clip">
        {/* Scroll-responsive Navbar */}
        <Navbar onStart={onStart} onFindSchemes={onFindSchemes} />

        {/* Hero with Antigravity particles + GooeyText + MagneticButtons */}
        <Hero onStart={onStart} onFindSchemes={onFindSchemes} />

        {/* Features Grid */}
        <FeatureCards />

        {/* Case Study wrapped in ContainerScroll for 3D perspective effect */}
        <section className="bg-gradient-to-b from-white to-muted/20">
          <ContainerScroll
            titleComponent={
              <div>
                <Badge variant="outline" className="mb-4 backdrop-blur-sm">
                  Real-World Case Study
                </Badge>
                <h2 className="text-3xl sm:text-4xl font-bold tracking-tight mb-3">
                  How Saarthi{' '}
                  <span className="bg-gradient-to-r from-[#185FA5] to-[#7F77DD] bg-clip-text text-transparent">
                    Helps You
                  </span>
                </h2>
                <p className="text-muted-foreground text-sm max-w-lg mx-auto">
                  Saarthi guides citizens through scheme eligibility checks by asking the right questions.
                </p>
              </div>
            }
          >
            <CaseStudy />
          </ContainerScroll>
        </section>

        {/* How It Works */}
        <HowItWorks onStart={onStart} />

        {/* Language Support Banner */}
        <section className="border-t border-border/40">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 py-12">
            <motion.div
              className="flex flex-col sm:flex-row items-center justify-between gap-6 p-5 sm:p-6 rounded-2xl bg-gradient-to-r from-muted/30 to-muted/10 border border-border/40"
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ type: 'spring', stiffness: 140, damping: 20 }}
            >
              <div className="flex items-center gap-4">
                <div className="flex h-11 w-11 flex-shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#185FA5] to-[#7F77DD] text-white shadow-lg">
                  <Languages className="h-5 w-5" />
                </div>
                <div>
                  <p className="font-semibold text-sm">10 Languages Supported</p>
                  <p className="text-xs text-muted-foreground">
                    English · Hindi · Tamil · Telugu · Kannada · Marathi · Bengali · Gujarati · Punjabi · Malayalam
                  </p>
                </div>
              </div>
              <MagneticButton
                onClick={onStart}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 h-10 px-6 text-sm font-medium rounded-lg bg-gradient-to-r from-[#1a1a2e] to-[#16213e] text-white shadow-lg hover:shadow-xl transition-shadow cursor-pointer border-0 flex-shrink-0"
              >
                Select Your Language <ChevronRight className="h-4 w-4" />
              </MagneticButton>
            </motion.div>
          </div>
        </section>

        {/* Closing CTA with lazy-loaded GSAP SpiralAnimation */}
        <section
          ref={ctaRef}
          className="relative h-[520px] sm:h-[600px] overflow-hidden bg-[#0a0a0f]"
        >
          {/* Fallback / reduced-motion radial glow */}
          <div
            aria-hidden="true"
            className="absolute inset-0 pointer-events-none"
            style={{
              backgroundImage:
                'radial-gradient(circle at 50% 50%, rgba(255,153,51,0.14) 0%, rgba(24,95,165,0.1) 35%, transparent 70%)',
            }}
          />

          {!prefersReducedMotion && shouldLoadSpiral && (
            <div className="absolute inset-0">
              <Suspense fallback={null}>
                <SpiralAnimation />
              </Suspense>
            </div>
          )}

          <div className="absolute inset-0 flex flex-col items-center justify-center z-10 px-4 sm:px-6 text-center">
            <motion.h2
              className="text-3xl sm:text-5xl font-bold tracking-tight mb-4 text-white"
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ type: 'spring', stiffness: 140, damping: 20 }}
            >
              Ready to get started?
            </motion.h2>
            <motion.p
              className="text-white/70 text-sm mb-8 sm:mb-10 max-w-md mx-auto"
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ type: 'spring', stiffness: 140, damping: 20, delay: 0.1 }}
            >
              Free to use, no sign-up needed. Find out what you are entitled to in a few minutes.
            </motion.p>
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ type: 'spring', stiffness: 140, damping: 20, delay: 0.2 }}
              className="flex flex-col sm:flex-row items-center justify-center gap-3 w-full sm:w-auto"
            >
              <MagneticButton
                onClick={onStart}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 h-12 px-8 sm:px-10 text-base font-medium rounded-xl bg-gradient-to-r from-[#FF9933] to-[#E8601C] text-white shadow-xl shadow-[#FF9933]/20 hover:shadow-2xl hover:shadow-[#FF9933]/30 transition-shadow cursor-pointer border-0"
              >
                Start for Free <ArrowRight className="h-4 w-4" />
              </MagneticButton>
              <MagneticButton
                onClick={onFindSchemes}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 h-12 px-8 text-base font-medium rounded-xl bg-white/10 backdrop-blur-sm border border-white/20 text-white hover:bg-white/20 transition-colors cursor-pointer"
              >
                <Target className="h-4 w-4" />
                Find My Schemes
              </MagneticButton>
            </motion.div>
          </div>
        </section>

        {/* Animated Footer */}
        <AnimatedFooter
          onStart={onStart}
          onFindSchemes={onFindSchemes}
          onSelectLanguage={onSelectLanguage}
        />
      </div>
    </MotionConfig>
  )
}
