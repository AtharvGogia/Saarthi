import React, { useRef } from 'react'
import { useScroll, useTransform, motion } from 'framer-motion'
import { usePrefersReducedMotion } from '@/hooks/usePrefersReducedMotion'

export const ContainerScroll = ({ titleComponent, children }) => {
  const containerRef = useRef(null)
  const prefersReducedMotion = usePrefersReducedMotion()
  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ['start end', 'end start'],
  })
  const [isMobile, setIsMobile] = React.useState(false)

  React.useEffect(() => {
    const checkMobile = () => setIsMobile(window.innerWidth <= 768)
    checkMobile()
    window.addEventListener('resize', checkMobile)
    return () => window.removeEventListener('resize', checkMobile)
  }, [])

  const scaleDimensions = isMobile ? [0.94, 1] : [1.04, 1]
  const rotate = useTransform(scrollYProgress, [0, 0.5], [18, 0])
  const scale = useTransform(scrollYProgress, [0, 0.5], scaleDimensions)
  const translate = useTransform(scrollYProgress, [0, 0.5], [0, -40])

  return (
    <div
      className="py-16 md:py-24 flex items-center justify-center relative px-3 sm:px-6 md:px-12 overflow-x-clip"
      ref={containerRef}
    >
      <div className="w-full relative" style={{ perspective: '1000px' }}>
        <ScrollHeader
          translate={prefersReducedMotion ? 0 : translate}
          titleComponent={titleComponent}
        />
        <ScrollCard
          rotate={prefersReducedMotion ? 0 : rotate}
          scale={prefersReducedMotion ? 1 : scale}
        >
          {children}
        </ScrollCard>
      </div>
    </div>
  )
}

function ScrollHeader({ translate, titleComponent }) {
  return (
    <motion.div style={{ translateY: translate }} className="max-w-5xl mx-auto text-center mb-10 md:mb-14">
      {titleComponent}
    </motion.div>
  )
}

function ScrollCard({ rotate, scale, children }) {
  return (
    <motion.div
      style={{
        rotateX: rotate,
        scale,
        boxShadow:
          '0 0 #0000004d, 0 9px 20px #00000033, 0 37px 37px #00000024, 0 84px 50px #00000014',
      }}
      className="max-w-5xl mx-auto w-full border-4 border-[#6C6C6C] p-2 md:p-5 bg-[#222222] rounded-[24px] md:rounded-[30px] shadow-2xl"
    >
      <div className="w-full overflow-hidden rounded-2xl bg-gray-50">
        {children}
      </div>
    </motion.div>
  )
}
