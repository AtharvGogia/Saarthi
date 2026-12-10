import React from 'react'
import { motion } from 'framer-motion'
import { ArrowRight, Target, Zap } from 'lucide-react'
import Antigravity from './Antigravity'
import MagneticButton from './MagneticButton'
import { GooeyText } from '@/components/ui/gooey-text-morphing'

const HERO_MORPH_TEXTS = [
  'Government Schemes',
  'सरकारी योजनाएं',
  'Scheme Eligibility',
  'सरल जानकारी',
]

export default function Hero({ onStart, onFindSchemes }) {
  return (
    <section className="relative overflow-hidden min-h-[100svh] flex items-center justify-center pt-16">
      {/* Antigravity particle canvas — absolute background */}
      <Antigravity
        particleColor="#FF9933"
        backgroundColor="transparent"
        particleCount={80}
        mobileParticleCount={30}
        interactionRadius={150}
      />

      {/* Gradient mesh background */}
      <div className="absolute inset-0 z-0 pointer-events-none" aria-hidden="true">
        <div className="absolute inset-0 bg-[linear-gradient(to_right,#8080800a_1px,transparent_1px),linear-gradient(to_bottom,#8080800a_1px,transparent_1px)] bg-[size:24px_24px]" />
        <div className="absolute top-0 left-1/4 h-[420px] w-[420px] -translate-y-1/3 rounded-full bg-gradient-to-br from-[#FF9933]/20 to-[#FF9933]/5 blur-[100px]" />
        <div className="absolute top-1/4 right-1/4 h-[360px] w-[360px] rounded-full bg-gradient-to-br from-[#185FA5]/15 to-[#7F77DD]/10 blur-[100px]" />
        <div className="absolute bottom-0 left-1/2 -translate-x-1/2 h-[280px] w-[520px] rounded-full bg-gradient-to-t from-violet-100/30 to-transparent blur-[80px]" />
      </div>

      {/* Hero Content — above particles */}
      <div className="relative z-[1] w-full max-w-4xl mx-auto px-4 sm:px-6 py-20 sm:py-28 text-center">
        {/* Pill badge */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.1 }}
          className="mb-6 sm:mb-8 inline-flex items-center gap-2 rounded-full border border-border/40 bg-white/70 backdrop-blur-sm px-3.5 sm:px-4 py-1.5 text-xs text-muted-foreground shadow-sm"
        >
          <Zap className="h-3 w-3 text-amber-500 flex-shrink-0" />
          <span>Official scheme documents · 10 languages</span>
        </motion.div>

        {/* Main Heading */}
        <motion.h1
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, delay: 0.2 }}
          className="text-3xl sm:text-5xl lg:text-7xl font-bold tracking-tight text-foreground mb-2"
        >
          Your Simple Guide to
        </motion.h1>

        {/* Gooey morphing text */}
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.7, delay: 0.35 }}
          className="h-[72px] sm:h-[104px] lg:h-[124px] mb-5 sm:mb-6 flex items-center justify-center"
        >
          <GooeyText
            texts={HERO_MORPH_TEXTS}
            morphTime={1.5}
            cooldownTime={0.6}
            className="h-full w-full"
            textClassName="font-bold bg-gradient-to-r from-[#FF9933] via-[#185FA5] to-[#7F77DD] bg-clip-text text-transparent text-[26px] sm:text-5xl lg:text-6xl leading-tight"
          />
        </motion.div>

        {/* Subheading */}
        <motion.p
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.45 }}
          className="mx-auto max-w-2xl text-base sm:text-lg text-muted-foreground mb-3"
        >
          Saarthi explains <strong className="text-foreground font-medium">government schemes in your language</strong> and helps you <strong className="text-foreground font-medium">find the ones you are eligible for</strong> — built for rural citizens of India.
        </motion.p>

        <motion.p
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.55 }}
          className="mx-auto max-w-xl text-sm text-muted-foreground mb-10 sm:mb-12"
        >
          Ask about PM Kisan, crop insurance, pensions, housing and more — in Hindi, Tamil, Telugu, Marathi, and other languages. Get a clear, simple answer.
        </motion.p>

        {/* CTA Buttons */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.65 }}
          className="flex flex-col sm:flex-row items-center justify-center gap-3.5 sm:gap-4"
        >
          <MagneticButton
            onClick={onStart}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 h-12 px-8 text-base font-medium rounded-xl bg-gradient-to-r from-[#FF9933] to-[#E8601C] text-white shadow-xl shadow-[#FF9933]/25 hover:shadow-2xl hover:shadow-[#FF9933]/30 transition-shadow cursor-pointer border-0"
          >
            Ask Saarthi Free
            <ArrowRight className="h-4 w-4" />
          </MagneticButton>
          <MagneticButton
            onClick={onFindSchemes}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 h-12 px-8 text-base font-medium rounded-xl bg-white/80 backdrop-blur-sm border border-border/60 text-foreground shadow-sm hover:bg-white hover:shadow-md transition-all cursor-pointer"
          >
            <Target className="h-4 w-4 text-[#185FA5]" />
            Find My Schemes
          </MagneticButton>
        </motion.div>

        {/* Floating stats */}
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, delay: 0.85 }}
          className="mt-14 sm:mt-16 grid grid-cols-3 gap-4 sm:gap-12 max-w-md mx-auto"
        >
          {[
            { value: '10', label: 'Languages' },
            { value: '30', label: 'Verified Schemes' },
            { value: 'Free', label: 'No Sign-up' },
          ].map((stat) => (
            <div key={stat.label} className="text-center">
              <p className="text-2xl sm:text-3xl font-bold bg-gradient-to-r from-[#FF9933] to-[#E8601C] bg-clip-text text-transparent">
                {stat.value}
              </p>
              <p className="text-xs text-muted-foreground mt-0.5">{stat.label}</p>
            </div>
          ))}
        </motion.div>
      </div>

      {/* Bottom fade */}
      <div className="absolute bottom-0 left-0 right-0 h-24 bg-gradient-to-t from-white to-transparent z-[2] pointer-events-none" />
    </section>
  )
}
