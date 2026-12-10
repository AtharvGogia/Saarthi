import { ChevronRight, Volume2 } from 'lucide-react'
import { CATEGORY_COLORS, getT, SPEECH_LANGUAGES } from '@/lib/translations'
import { cn } from '@/lib/utils'

function SchemeSources({ citations, labels }) {
    const pages = new Map()
    for (const { doc, page, quote } of citations) {
        const key = `${doc}:${page}`
        if (!pages.has(key)) pages.set(key, { doc, page, quotes: new Set() })
        pages.get(key).quotes.add(quote)
    }

    return (
        <details className="rounded-lg border border-border/60 px-3 py-2 text-xs">
            <summary className="cursor-pointer font-semibold text-foreground">{labels.source}</summary>
            <div className="mt-2 divide-y divide-border/60">
                {Array.from(pages, ([key, { doc, page, quotes }]) => (
                    <details className="py-2" key={key}>
                        <summary className="cursor-pointer break-words text-muted-foreground">
                            {doc}{page != null && ` · ${labels.page} ${page}`}
                        </summary>
                        {Array.from(quotes, quote => (
                            <blockquote className="mt-2 border-l-2 border-primary/20 pl-2 leading-relaxed text-muted-foreground" lang="en" key={quote}>
                                {quote}
                            </blockquote>
                        ))}
                    </details>
                ))}
            </div>
        </details>
    )
}

export default function SchemeRecommendationCard({ scheme, language, onLearnMore }) {
    const t = getT(language)
    const labels = t.schemeCard
    const colors = CATEGORY_COLORS[scheme.category] || CATEGORY_COLORS['Social Security']

    const handleListen = () => {
        if (!('speechSynthesis' in window)) return

        const speech = window.speechSynthesis
        const benefit = scheme.benefit && `${t.benefit}. ${scheme.benefit}`
        const text = [scheme.name, scheme.summary, benefit].filter(Boolean).join(' ')
        const utterance = new SpeechSynthesisUtterance(text)
        utterance.lang = SPEECH_LANGUAGES[language] || SPEECH_LANGUAGES.English
        utterance.rate = 0.9

        const voices = speech.getVoices()
        const matchingVoices = voices.filter(voice => voice.lang === utterance.lang)
        const voice = matchingVoices.find(voice => /Google|Natural|Premium/.test(voice.name)) ||
            matchingVoices[0] || voices.find(voice => voice.default)
        if (voice) utterance.voice = voice

        speech.cancel()
        speech.speak(utterance)
    }

    return (
        <article className={cn(
            'group flex min-w-0 flex-col rounded-2xl border bg-white p-5 shadow-sm',
            'border-border/60 transition-all duration-200 hover:-translate-y-0.5 hover:border-primary/20 hover:shadow-md'
        )}>
            <div className="mb-3 flex items-center justify-between">
                <span className={cn(
                    'inline-flex items-center gap-1.5 rounded-full border px-2 py-1 text-[10px] font-semibold',
                    colors.bg, colors.text, colors.border
                )}>
                    <span className={cn('h-1.5 w-1.5 rounded-full', colors.dot)} />
                    {scheme.category}
                </span>
                <span className="text-xl" aria-hidden="true">{scheme.icon}</span>
            </div>
            <h3 className="mb-1 text-sm font-semibold leading-snug text-foreground">{scheme.name}</h3>
            {scheme.full_name && scheme.full_name !== scheme.name && (
                <p className="mb-2 text-[10px] leading-tight text-muted-foreground">{scheme.full_name}</p>
            )}

            <div className="mb-4 space-y-3 text-xs leading-relaxed text-muted-foreground">
                {scheme.summary && <p>{scheme.summary}</p>}
                {scheme.benefit && (
                    <p className="rounded-lg border border-primary/15 bg-primary/8 px-2.5 py-1.5 font-bold text-primary">
                        {scheme.benefit}
                    </p>
                )}
                {scheme.how_to_apply && (
                    <div>
                        <h4 className="font-semibold text-foreground">{labels.howToApply}</h4>
                        <p>{scheme.how_to_apply}</p>
                    </div>
                )}
                {scheme.documents_required.length > 0 && (
                    <div>
                        <h4 className="font-semibold text-foreground">{labels.documents}</h4>
                        <ul className="list-disc space-y-0.5 ps-4">
                            {scheme.documents_required.map(document => <li key={document}>{document}</li>)}
                        </ul>
                    </div>
                )}
                {scheme.helpline_or_portal && (
                    <div>
                        <h4 className="font-semibold text-foreground">{labels.helpline}</h4>
                        <p className="break-words">{scheme.helpline_or_portal}</p>
                    </div>
                )}
                {scheme.needs_confirmation.length > 0 && (
                    <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-amber-900">
                        <h4 className="font-semibold">{labels.confirm}</h4>
                        <ul className="mt-1 list-disc space-y-0.5 ps-4">
                            {scheme.needs_confirmation.map(item => <li key={item}>{item}</li>)}
                        </ul>
                    </div>
                )}
                {scheme.citations.length > 0 && <SchemeSources citations={scheme.citations} labels={labels} />}
            </div>

            <div className="mt-auto flex items-center gap-2">
                <button
                    type="button"
                    onClick={handleListen}
                    className="flex items-center gap-1.5 rounded-lg border border-border/60 px-2.5 py-1.5 text-[10px] font-medium text-muted-foreground transition-all hover:bg-muted/40 hover:text-foreground"
                >
                    <Volume2 className="h-3 w-3" />
                    {t.listen}
                </button>
                <button
                    type="button"
                    onClick={() => onLearnMore(scheme)}
                    className="flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground transition-all hover:bg-primary/90 group-hover:shadow-sm"
                >
                    {t.learnMore}
                    <ChevronRight className="h-3.5 w-3.5" />
                </button>
            </div>
        </article>
    )
}
