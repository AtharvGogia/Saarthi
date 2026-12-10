import { BookOpen, BriefcaseBusiness, GraduationCap, Hammer, HeartPulse, House, Landmark, ShieldCheck, Wheat, Zap } from 'lucide-react'
import { CATEGORY_COLORS } from '@/lib/translations'
import { cn } from '@/lib/utils'

const ICONS = {
  Agriculture: Wheat,
  Health: HeartPulse,
  Housing: House,
  Energy: Zap,
  Banking: Landmark,
  Education: GraduationCap,
  'Skill Development': BookOpen,
  Employment: Hammer,
  Business: BriefcaseBusiness,
  'Social Security': ShieldCheck,
}

export default function SchemeCategory({ category, labels }) {
  const colors = CATEGORY_COLORS[category] || CATEGORY_COLORS['Social Security']
  const Icon = ICONS[category] || ShieldCheck

  return (
    <span className={cn('mb-3 inline-flex w-fit items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium', colors.bg, colors.text, colors.border)}>
      <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
      {labels[category] || category}
    </span>
  )
}
