import React, { Suspense, lazy, useEffect, useRef, useState } from 'react'
import { motion, MotionConfig } from 'framer-motion'
import { ArrowRight, Languages, Target } from 'lucide-react'
import Navbar from './Navbar'
import Hero from './Hero'
import FeatureCards from './FeatureCards'
import CaseStudy from './CaseStudy'
import HowItWorks from './HowItWorks'
import MagneticButton from './MagneticButton'
import AnimatedFooter from '@/components/ui/animated-footer'
import AuthorFooter from '@/components/author-footer/AuthorFooter'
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
                <h2 className="text-3xl sm:text-4xl font-bold tracking-tight mb-3">
                  How Saarthi{' '}
                  <span className="text-[#185FA5]">
                    Helps You
                  </span>
                </h2>
                <p className="text-muted-foreground text-sm max-w-lg mx-auto">
                  This example shows how Saarthi asks follow-up questions about scheme eligibility.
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
                Ask Saarthi <ArrowRight className="h-4 w-4" />
              </MagneticButton>
            </motion.div>
          </div>
        </section>

        {/* Closing CTA with lazy-loaded GSAP SpiralAnimation */}
        <section
          ref={ctaRef}
          className="relative isolate flex min-h-[350px] items-center overflow-hidden bg-[#0a0a0f] sm:min-h-[560px]"
        >
          {/* Fallback / reduced-motion radial glow */}
          <div
            aria-hidden="true"
            className="absolute inset-0 pointer-events-none"
            style={{
              backgroundImage:
                'radial-gradient(ellipse at 20% 18%, rgba(232,96,28,0.22), transparent 62%), radial-gradient(ellipse at 75% 95%, rgba(127,119,221,0.36), transparent 75%)',
            }}
          />

          {!prefersReducedMotion && shouldLoadSpiral && (
            <div className="absolute inset-0">
              <Suspense fallback={null}>
                <SpiralAnimation />
              </Suspense>
            </div>
          )}

          <div className="relative z-10 mx-auto flex w-full max-w-4xl flex-col items-center px-4 py-14 text-center sm:px-6 sm:py-20">
            <h2 className="mb-4 text-3xl font-bold tracking-tight text-white sm:text-5xl">
              Ready to get started?
            </h2>
            <p className="mx-auto mb-8 max-w-md text-sm text-white/75 sm:mb-10">
              Explore schemes you may qualify for. Free to use, no sign-up needed.
            </p>
            <div className="flex w-full flex-col items-center justify-center gap-3 sm:w-auto sm:flex-row">
              <MagneticButton
                onClick={onStart}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 h-12 px-8 sm:px-10 text-base font-medium rounded-xl bg-gradient-to-r from-[#FF9933] to-[#E8601C] text-white shadow-xl shadow-[#FF9933]/20 hover:shadow-2xl hover:shadow-[#FF9933]/30 transition-shadow cursor-pointer border-0"
              >
                Ask Saarthi <ArrowRight className="h-4 w-4" />
              </MagneticButton>
              <MagneticButton
                onClick={onFindSchemes}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 h-12 px-8 text-base font-medium rounded-xl bg-white/10 backdrop-blur-sm border border-white/20 text-white hover:bg-white/20 transition-colors cursor-pointer"
              >
                <Target className="h-4 w-4" />
                Find My Schemes
              </MagneticButton>
            </div>
          </div>
        </section>

        {/* Animated Footer */}
        <AnimatedFooter
          onStart={onStart}
          onFindSchemes={onFindSchemes}
          onSelectLanguage={onSelectLanguage}
        />
        <AuthorFooter />
      </div>
    </MotionConfig>
  )
}
