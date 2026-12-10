import { ChevronRight, Square, Volume2 } from 'lucide-react'
import { getT } from '@/lib/translations'
import { useSpeaker } from '@/lib/speech'
import { sourceTitle } from '@/lib/sourceTitle'
import { Button } from '@/components/ui/button'
import SchemeCategory from './SchemeCategory'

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
                            {sourceTitle(doc)}{page != null && ` · ${labels.page} ${page}`}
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

    const speaker = useSpeaker()
    const benefit = scheme.benefit && `${t.benefit}. ${scheme.benefit}`
    const listenText = [scheme.name, scheme.summary, benefit].filter(Boolean).join('. ')

    return (
        <article className="flex min-w-0 flex-col rounded-2xl border border-border/60 bg-white p-5 shadow-sm [overflow-wrap:anywhere]">
            <SchemeCategory category={scheme.category} labels={t.categories} />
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

            <div className="mt-auto flex flex-wrap items-center gap-2">
                <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => speaker.toggle(listenText, language)}
                    aria-pressed={speaker.speaking}
                    className="min-h-11 rounded-lg"
                >
                    {speaker.speaking ? <Square className="h-3 w-3" /> : <Volume2 className="h-3 w-3" />}
                    {speaker.speaking ? t.chat.stop : t.listen}
                </Button>
                <Button
                    type="button"
                    size="sm"
                    onClick={() => onLearnMore(scheme)}
                    className="h-auto min-h-11 flex-1 whitespace-normal rounded-lg py-2"
                >
                    {t.learnMore}
                    <ChevronRight className="h-3.5 w-3.5" />
                </Button>
            </div>
            {speaker.error && <p role="status" className="mt-2 text-xs text-muted-foreground">{t.chat.listenError}</p>}
        </article>
    )
}
