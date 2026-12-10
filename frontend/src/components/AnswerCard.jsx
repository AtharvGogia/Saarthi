import React, { useState } from 'react'
import { Volume2, FileText, ChevronDown, ChevronUp, ExternalLink } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { getT } from '@/lib/translations'

const langMap = {
  English: 'en-US', Hindi: 'hi-IN', Tamil: 'ta-IN', Telugu: 'te-IN',
  Marathi: 'mr-IN', Bengali: 'bn-IN', Kannada: 'kn-IN', Gujarati: 'gu-IN',
  Punjabi: 'pa-IN', Malayalam: 'ml-IN',
}

// Web link for a source; PDF viewers open at the right page with #page=N.
function sourceHref({ url, page, filename }) {
  if (!/^https?:\/\//i.test(url || '')) return null
  const isPdf = /\.pdf$/i.test(url.split(/[?#]/)[0]) || /\.pdf$/i.test(filename || '')
  return isPdf && page ? `${url.split('#')[0]}#page=${page}` : url
}

function uniqueSources(sources) {
  const byPlace = new Map()
  for (const src of sources) {
    const key = `${src.url || src.filename}|${src.page ?? ''}`
    if (!byPlace.has(key)) byPlace.set(key, src)
  }
  return [...byPlace.values()]
}

function AnswerCard({ content, language }) {
  const { text, grounded, streaming } = content
  const [expandedSource, setExpandedSource] = useState(null)
  const t = getT(language)
  // Sources are only shown once the finished answer is known to come from them.
  const sources = grounded ? uniqueSources(content.sources || []) : []

  if (!text) return null

  const speak = () => {
    if (!('speechSynthesis' in window)) {
      alert('Text-to-speech not supported in this browser.')
      return
    }
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = langMap[language] || 'en-US'
    utterance.rate = 0.9
    window.speechSynthesis.speak(utterance)
  }

  return (
    <div className="flex flex-col gap-3 w-full animate-fade-in">
      {/* Label row */}
      <div className="flex items-center justify-between">
        <span className="text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
          Saarthi
        </span>
        <Button
          variant="outline"
          size="sm"
          onClick={speak}
          disabled={streaming}
          className="h-6 px-2 text-[11px] gap-1 rounded"
        >
          <Volume2 className="h-3 w-3" />
          Listen
        </Button>
      </div>

      {/* Main answer bubble */}
      <div className="rounded-2xl rounded-tl-sm border border-border/60 bg-muted/30 px-4 py-3">
        <p className="text-sm leading-relaxed text-foreground whitespace-pre-wrap">{text}</p>
      </div>

      {/* Sources — Perplexity style */}
      {sources.length > 0 && (
        <div className="flex flex-col gap-1.5">
          {/* Source chips row */}
          <p className="text-[10px] font-semibold uppercase tracking-widest text-muted-foreground mb-0.5">
            {t.chat.sources}
          </p>
          <div className="flex flex-wrap gap-2">
            {sources.map((src, idx) => {
              const href = sourceHref(src)
              const Name = href ? 'a' : 'span'
              return (
                <div
                  key={idx}
                  className={cn(
                    'flex items-stretch rounded-lg border text-xs font-medium transition-all duration-150',
                    expandedSource === idx
                      ? 'border-primary/30 bg-primary/5 text-primary'
                      : 'border-border/60 bg-background text-muted-foreground hover:border-primary/20 hover:text-foreground'
                  )}
                >
                  <Name
                    {...(href ? { href, target: '_blank', rel: 'noopener noreferrer' } : {})}
                    title={src.filename}
                    className={cn('flex items-center gap-1.5 px-2.5 py-1.5', href && 'hover:text-primary')}
                  >
                    <span className="flex h-4 w-4 flex-shrink-0 items-center justify-center rounded text-[9px] font-bold bg-muted text-foreground">
                      {idx + 1}
                    </span>
                    <FileText className="h-3 w-3 flex-shrink-0" />
                    <span className="max-w-[160px] truncate">{src.filename}</span>
                    {src.page != null && (
                      <span className="whitespace-nowrap">· {t.schemeCard.page} {src.page}</span>
                    )}
                    {href && <ExternalLink className="h-3 w-3 flex-shrink-0" />}
                  </Name>
                  {src.snippet && (
                    <button
                      type="button"
                      onClick={() => setExpandedSource(expandedSource === idx ? null : idx)}
                      aria-expanded={expandedSource === idx}
                      aria-label={`${t.schemeCard.source} ${idx + 1}`}
                      className="flex items-center border-l border-border/60 px-1.5"
                    >
                      {expandedSource === idx
                        ? <ChevronUp className="h-3 w-3" />
                        : <ChevronDown className="h-3 w-3" />}
                    </button>
                  )}
                </div>
              )
            })}
          </div>

          {/* Expanded snippet */}
          {expandedSource !== null && sources[expandedSource]?.snippet && (
            <div className="rounded-lg border border-border/60 bg-muted/20 px-3 py-2.5 text-[11px] text-muted-foreground leading-relaxed animate-fade-in">
              <p className="font-medium text-foreground text-xs mb-1">
                {sources[expandedSource].filename}
                {sources[expandedSource].page !== null && sources[expandedSource].page !== undefined
                  ? ` — ${t.schemeCard.page} ${sources[expandedSource].page}`
                  : ''}
              </p>
              <p className="italic">"{sources[expandedSource].snippet}..."</p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

export default AnswerCard
