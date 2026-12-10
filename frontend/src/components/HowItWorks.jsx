import { ArrowRight, Globe, MessageSquare, CheckCircle } from 'lucide-react'
import { cn } from '@/lib/utils'
import MagneticButton from './MagneticButton'

const steps = [
  {
    title: 'Choose Your Language',
    description: 'Choose one of 10 languages for your conversation with Saarthi.',
    icon: Globe,
    color: 'bg-violet-50 text-violet-800',
    features: ['English', 'Hindi', 'Tamil', 'Telugu', 'Marathi', '+ 5 more'],
  },
  {
    title: 'Ask or Find Schemes',
    description: 'Ask a question in chat or use Find My Schemes to see which schemes fit your profile.',
    icon: MessageSquare,
    color: 'bg-orange-50 text-orange-900',
    features: ['Ask Saarthi', 'Find My Schemes', 'Voice Input', 'Simple Questions'],
  },
  {
    title: 'Get a Clear Answer',
    description: 'See what the official documents say, how to apply and where to check the details.',
    icon: CheckCircle,
    color: 'bg-emerald-50 text-emerald-900',
    features: ['Eligibility Check', 'Steps to Apply', 'Source Citations', 'Read Aloud'],
  },
]

export default function HowItWorks({ onStart }) {
  return (
    <section id="how-it-works" className="scroll-mt-14 border-t border-border/60 bg-gradient-to-b from-white to-muted/10 py-20 md:py-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4 md:mb-12">
          <h2 className="text-3xl font-bold tracking-tight sm:text-4xl md:text-5xl">
            Simple as <span className="text-[#185FA5]">1 — 2 — 3</span>
          </h2>
          <MagneticButton
            onClick={onStart}
            className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-primary px-5 text-sm font-medium text-primary-foreground shadow-sm transition-colors hover:bg-primary/90"
          >
            Ask Saarthi <ArrowRight className="h-4 w-4" />
          </MagneticButton>
        </div>

        <ol className="grid gap-4 md:grid-cols-3">
          {steps.map((step, index) => (
            <li key={step.title} className="flex min-w-0 flex-col rounded-2xl border border-border/60 bg-white p-5 shadow-sm lg:p-6">
              <div className="mb-4 flex items-center justify-between">
                <span className={cn('flex h-10 w-10 items-center justify-center rounded-xl', step.color)}>
                  <step.icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <span aria-hidden="true" className={cn('rounded-lg px-2.5 py-1 text-sm font-semibold tabular-nums', step.color)}>
                  {index + 1}
                </span>
              </div>
              <h3 className="mb-2 text-lg font-semibold tracking-tight">{step.title}</h3>
              <p className="mb-5 text-sm leading-relaxed text-muted-foreground">{step.description}</p>
              <ul className={cn('mt-auto grid min-h-24 grid-cols-2 content-start gap-x-3 gap-y-2 rounded-xl p-3 text-xs font-medium leading-snug lg:p-4', step.color)}>
                {step.features.map((feature) => (
                  <li key={feature} className="flex items-start gap-1.5">
                    <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-current" aria-hidden="true" />
                    {feature}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
