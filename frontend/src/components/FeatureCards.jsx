import { motion } from 'framer-motion'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { FileText, MessageSquare, Mic, Target } from 'lucide-react'

const features = [
  {
    icon: MessageSquare,
    title: 'Ask in Your Language',
    description:
      'Ask any question about a government scheme in Hindi, Tamil, Telugu, Marathi and six more languages. Saarthi answers in simple, everyday words.',
    color: '#185FA5',
  },
  {
    icon: Target,
    title: 'Find My Schemes',
    description:
      'Answer four quick questions about your work, income, land and age. Saarthi lists the schemes you are likely eligible for and how to apply.',
    color: '#1D9E75',
  },
  {
    icon: FileText,
    title: 'Official Sources',
    description:
      'Answers come from official scheme guidelines, FAQs and government notices, and show which document they came from.',
    color: '#E8601C',
  },
  {
    icon: Mic,
    title: 'Speak and Listen',
    description:
      'Speak your question in supported browsers and have answers read aloud.',
    color: '#7F77DD',
  },
]

const containerVariants = {
  hidden: {},
  visible: {
    transition: {
      staggerChildren: 0.1,
    },
  },
}

const cardVariants = {
  hidden: { opacity: 0, y: 24 },
  visible: {
    opacity: 1,
    y: 0,
    transition: {
      type: 'spring',
      stiffness: 180,
      damping: 20,
    },
  },
}

export default function FeatureCards() {
  return (
    <section id="features" className="relative overflow-hidden border-y border-border/40 scroll-mt-14">
      {/* Layer 1: Subtle grid lines */}
      <div
        className="absolute inset-0 z-0 pointer-events-none"
        aria-hidden="true"
        style={{
          background: 'white',
          backgroundImage: `
            linear-gradient(to right, rgba(71,85,105,0.06) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(71,85,105,0.06) 1px, transparent 1px)
          `,
          backgroundSize: '40px 40px',
        }}
      />
      {/* Layer 2: Saffron glow — left */}
      <div
        className="absolute inset-0 z-0 pointer-events-none"
        aria-hidden="true"
        style={{
          backgroundImage: 'radial-gradient(circle at 20% 50%, rgba(255,153,51,0.08) 0%, transparent 60%)',
        }}
      />
      {/* Layer 3: Violet glow — right */}
      <div
        className="absolute inset-0 z-0 pointer-events-none"
        aria-hidden="true"
        style={{
          backgroundImage: 'radial-gradient(circle at 80% 30%, rgba(127,119,221,0.08) 0%, transparent 60%)',
        }}
      />
      {/* Layer 4: Soft center bloom */}
      <div
        className="absolute inset-0 z-0 pointer-events-none"
        aria-hidden="true"
        style={{
          backgroundImage: 'radial-gradient(circle at 50% 50%, rgba(24,95,165,0.05) 0%, transparent 50%)',
        }}
      />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-20 sm:py-24 relative z-10">
        <div className="text-center mb-12 sm:mb-14">
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight mb-3">
            Everything a citizen needs
          </h2>
          <p className="text-muted-foreground text-sm max-w-lg mx-auto">
            Built for accessibility, simple language, and 10 major Indian languages.
          </p>
        </div>

        <motion.div
          className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5"
          variants={containerVariants}
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, margin: '-60px' }}
        >
          {features.map((feature) => (
            <motion.div
              key={feature.title}
              variants={cardVariants}
            >
              <Card
                className="h-full border-border/60"
                style={{
                  background: 'rgba(255,255,255,0.75)',
                  backdropFilter: 'blur(12px)',
                  WebkitBackdropFilter: 'blur(12px)',
                }}
              >
                <CardHeader className="pb-3">
                  <div
                    className="mb-3 flex h-10 w-10 items-center justify-center rounded-lg"
                    style={{
                      background: `${feature.color}12`,
                      border: `1px solid ${feature.color}25`,
                    }}
                  >
                    <feature.icon className="h-4 w-4" style={{ color: feature.color }} />
                  </div>
                  <CardTitle className="text-sm leading-snug">{feature.title}</CardTitle>
                </CardHeader>
                <CardContent>
                  <CardDescription className="text-xs leading-relaxed">{feature.description}</CardDescription>
                </CardContent>
              </Card>
            </motion.div>
          ))}
        </motion.div>
      </div>
    </section>
  )
}
