import { cn } from '@/lib/utils'
import { getT, LANGUAGES } from '@/lib/translations'
import { Globe } from 'lucide-react'

function LanguageSelect({ language, onSelect }) {
  const t = getT(language).picker

  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-y-auto">
      <div className="mx-auto my-auto w-full max-w-2xl px-4 py-6 text-center sm:px-6 sm:py-12">
        {/* Icon */}
        <div className="mb-4 inline-flex h-12 w-12 items-center justify-center rounded-2xl border border-border/60 bg-muted/40 shadow-sm sm:mb-6 sm:h-14 sm:w-14">
          <Globe className="h-6 w-6 text-muted-foreground" />
        </div>

        {/* Heading */}
        <h1 className="mb-2 text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          {t.title}
        </h1>
        <p className="mb-6 text-sm text-muted-foreground sm:mb-8">
          {t.description}
        </p>

        {/* Language Grid */}
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 sm:gap-3 lg:grid-cols-5">
          {LANGUAGES.map((lang) => (
            <button
              key={lang.name}
              type="button"
              onClick={() => onSelect(lang.name)}
              className={cn(
                'group flex flex-col items-center gap-1.5 rounded-xl border border-border/60 bg-background p-2.5 sm:gap-2 sm:p-3',
                'hover:border-primary/30 hover:bg-muted/40 hover:shadow-sm',
                'cursor-pointer text-center transition-colors duration-150',
                lang.name === language && 'border-primary/40 bg-muted/40',
              )}
            >
              <span aria-hidden="true" className="flex h-8 w-8 items-center justify-center rounded-full border border-border/60 bg-muted font-mono text-xs font-bold text-primary transition-colors duration-150 group-hover:border-primary group-hover:bg-primary group-hover:text-white">
                {lang.code}
              </span>
              <div>
                <p className="text-sm font-semibold text-foreground" lang={lang.locale}>{lang.native}</p>
                {lang.name !== lang.native && <p className="text-xs text-muted-foreground" lang="en">{lang.name}</p>}
              </div>
            </button>
          ))}
        </div>

        <p className="mt-5 text-xs text-muted-foreground sm:mt-8">
          {t.changeAnytime}
        </p>
      </div>
    </div>
  )
}

export default LanguageSelect
