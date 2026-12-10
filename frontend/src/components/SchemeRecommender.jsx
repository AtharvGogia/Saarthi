import { useEffect, useRef, useState } from 'react'
import {
    ArrowLeft, ArrowRight, Beef, BriefcaseBusiness, CircleAlert, CircleEllipsis,
    Fish, GraduationCap, HardHat, RefreshCw, Search, Sparkles, Target, UserRound, Wheat,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { getT, INDIAN_STATES, SPEECH_LANGUAGES } from '@/lib/translations'
import SchemeRecommendationCard from './SchemeRecommendationCard'
import { API_BASE_URL } from '@/lib/api'

// Occupation tiles share an icon size and keep their original palette.
const OCCUPATION_META = [
    { key: 'farmer', icon: Wheat, bg: 'bg-green-50 border-green-200 hover:bg-green-100' },
    { key: 'fisher', icon: Fish, bg: 'bg-cyan-50 border-cyan-200 hover:bg-cyan-100' },
    { key: 'allied', icon: Beef, bg: 'bg-teal-50 border-teal-200 hover:bg-teal-100' },
    { key: 'student', icon: GraduationCap, bg: 'bg-blue-50 border-blue-200 hover:bg-blue-100' },
    { key: 'msme', icon: BriefcaseBusiness, bg: 'bg-amber-50 border-amber-200 hover:bg-amber-100' },
    { key: 'labour', icon: HardHat, bg: 'bg-orange-50 border-orange-200 hover:bg-orange-100' },
    { key: 'senior_citizen', icon: UserRound, bg: 'bg-purple-50 border-purple-200 hover:bg-purple-100' },
    { key: 'other', icon: CircleEllipsis, bg: 'bg-muted/40 border-border/60 hover:bg-muted/70' },
]

const INITIAL_PROFILE = {
    occupation: '',
    state: 'All India',
    income: 0,
    age: '',
    land_size: '',
    gender: null,
    bpl: null,
}

const STEP_KEYS = ['occupation', 'state', 'income', 'details']
const GENDERS = ['female', 'male', 'other']
const FIELD_CLASS = 'w-full rounded-xl border border-border/60 bg-background px-4 py-3 text-base md:text-sm placeholder:text-muted-foreground'

function ProgressBar({ step, total }) {
    return (
        <div className="w-full h-1.5 bg-muted rounded-full overflow-hidden">
            <div
                className="h-full bg-primary rounded-full transition-all duration-500 ease-out"
                style={{ width: `${(step / total) * 100}%` }}
            />
        </div>
    )
}

function SchemeRecommender({ language, onLearnMore }) {
    const t = getT(language)
    const [step, setStep] = useState(1) // 1=occupation, 2=state, 3=income, 4=details
    const [profile, setProfile] = useState(INITIAL_PROFILE)
    const [schemes, setSchemes] = useState(null)
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState(false)
    const scroller = useRef(null)

    const TOTAL_STEPS = STEP_KEYS.length

    useEffect(() => {
        if (scroller.current) scroller.current.scrollTop = 0
    }, [step])

    useEffect(() => {
        if (loading || !('speechSynthesis' in window)) return

        const speech = window.speechSynthesis
        const langCode = SPEECH_LANGUAGES[language] || SPEECH_LANGUAGES.English
        const message = schemes === null
            ? t.steps[STEP_KEYS[step - 1]].title
            : `${t.resultsTitle}. ${schemes.length} ${t.schemesFound}`

        const speak = () => {
            speech.cancel()
            const utterance = new SpeechSynthesisUtterance(message)
            utterance.lang = langCode
            utterance.rate = 0.95
            const matchingVoices = speech.getVoices().filter(voice => voice.lang === langCode)
            const voice = matchingVoices.find(voice => /Google|Natural|Premium/.test(voice.name)) || matchingVoices[0]
            if (voice) utterance.voice = voice
            speech.speak(utterance)
        }

        const timer = setTimeout(() => {
            if (speech.getVoices().length) speak()
            else speech.addEventListener('voiceschanged', speak, { once: true })
        }, 150)

        return () => {
            clearTimeout(timer)
            speech.removeEventListener('voiceschanged', speak)
        }
    }, [step, schemes, loading, language, t])

    const handleOccupation = (occ) => {
        setProfile(p => ({ ...p, occupation: occ }))
        setStep(2)
    }

    const handleState = (st) => {
        setProfile(p => ({ ...p, state: st }))
        setStep(3)
    }

    const handleIncome = (val) => {
        setProfile(p => ({ ...p, income: val }))
        setStep(4)
    }

    const handleSubmit = async () => {
        setLoading(true)
        setError(false)
        try {
            const res = await fetch(`${API_BASE_URL}/recommend`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    occupation: profile.occupation === 'senior_citizen' ? 'other' : profile.occupation,
                    income: Number(profile.income) || 0,
                    state: profile.state || 'All India',
                    // Coerce empty strings to 0 to avoid 422 from FastAPI
                    land_size: profile.land_size === '' ? 0 : Number(profile.land_size) || 0,
                    age: profile.age === '' ? 25 : Number(profile.age) || 25,
                    gender: profile.gender,
                    bpl: profile.bpl,
                    language: language || 'English',
                }),
            })
            if (!res.ok) throw new Error('Server error')
            const data = await res.json()
            setSchemes(data.schemes || [])
        } catch {
            setError(true)
        } finally {
            setLoading(false)
        }
    }

    const handleReset = () => {
        setStep(1)
        setProfile(INITIAL_PROFILE)
        setSchemes(null)
        setError(false)
    }

    // ── Results view ──────────────────────────────────────────────────────────
    if (schemes !== null && !loading) {
        return (
            <div className="flex-1 overflow-y-auto">
                <div className="mx-auto max-w-4xl px-4 py-6 sm:px-6 sm:py-8">
                    {/* Results header */}
                    <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
                        <div>
                            <div className="flex items-center gap-2 mb-1">
                                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary">
                                    <Target className="h-3.5 w-3.5 text-white" />
                                </div>
                                <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">{t.resultsTitle}</h1>
                                {schemes.length > 0 && (
                                    <span className="flex items-center justify-center h-5 min-w-5 px-1.5 rounded-full bg-primary text-primary-foreground text-[10px] font-bold">
                                        {schemes.length}
                                    </span>
                                )}
                            </div>
                            <p className="text-xs text-muted-foreground">
                                {t.occupations[profile.occupation]} · {profile.state === INITIAL_PROFILE.state ? t.allIndia : profile.state} · {t.steps.details.ageLabel} {profile.age}
                            </p>
                        </div>
                        <Button
                            variant="outline"
                            size="sm"
                            onClick={handleReset}
                            className="min-h-11 gap-1.5 rounded-lg text-xs"
                        >
                            <RefreshCw className="h-3.5 w-3.5" />
                            {t.tryAgain}
                        </Button>
                    </div>

                    {schemes.length === 0 ? (
                        <div className="text-center py-20 text-muted-foreground">
                            <Search className="mx-auto mb-4 h-8 w-8" strokeWidth={1.75} aria-hidden="true" />
                            <p className="text-sm max-w-sm mx-auto">{t.noResults}</p>
                            <Button onClick={handleReset} className="mt-6" size="sm">{t.tryAgain}</Button>
                        </div>
                    ) : (
                        <div className="space-y-8">
                            {[
                                { key: 'strong', items: schemes.filter(s => s.match !== 'possible') },
                                { key: 'possible', items: schemes.filter(s => s.match === 'possible') },
                            ].filter(group => group.items.length > 0).map(group => (
                                <section key={group.key}>
                                    {group.key === 'possible' && (
                                        <div className="mb-3">
                                            <h3 className="text-sm font-semibold text-foreground">{t.alsoCheckTitle}</h3>
                                            <p className="text-xs text-muted-foreground">{t.alsoCheckHint}</p>
                                        </div>
                                    )}
                                    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                                        {group.items.map((scheme) => (
                                            <SchemeRecommendationCard
                                                key={scheme.id}
                                                scheme={scheme}
                                                language={language}
                                                onLearnMore={onLearnMore}
                                            />
                                        ))}
                                    </div>
                                </section>
                            ))}
                        </div>
                    )}
                </div>
            </div>
        )
    }

    // ── Loading view ──────────────────────────────────────────────────────────
    if (loading) {
        return (
            <div className="flex-1 flex items-center justify-center flex-col gap-4 py-20">
                <div className="relative flex h-16 w-16 items-center justify-center">
                    <div className="absolute inset-0 rounded-full border-2 border-primary/20 animate-ping" />
                    <div className="h-10 w-10 rounded-full bg-primary/10 flex items-center justify-center">
                        <Sparkles className="h-5 w-5 text-primary animate-pulse" />
                    </div>
                </div>
                <p className="text-sm text-muted-foreground text-center max-w-xs">{t.loading}</p>
            </div>
        )
    }

    // ── Wizard steps ──────────────────────────────────────────────────────────
    return (
        <div ref={scroller} className="flex-1 overflow-y-auto">
            <div className="mx-auto max-w-2xl px-4 py-6 sm:px-6 sm:py-8">

                {/* Progress */}
                <div className="mb-8">
                    <div className="flex items-center justify-between mb-2">
                        <span className="text-xs text-muted-foreground font-medium">
                            {t.step} {step} {t.of} {TOTAL_STEPS}
                        </span>
                        <span className="text-xs text-muted-foreground">{Math.round((step / TOTAL_STEPS) * 100)}%</span>
                    </div>
                    <ProgressBar step={step} total={TOTAL_STEPS} />
                </div>

                {/* ── Step 1: Occupation ── */}
                {step === 1 && (
                    <div>
                        <h1 className="mb-2 text-2xl font-bold tracking-tight text-foreground sm:text-3xl">{t.steps.occupation.title}</h1>
                        <p className="text-sm text-muted-foreground mb-6">{t.steps.occupation.subtitle}</p>
                        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                            {OCCUPATION_META.map((occupation) => (
                                <button
                                    key={occupation.key}
                                    onClick={() => handleOccupation(occupation.key)}
                                    className={cn(
                                        'flex flex-col items-center justify-center text-center gap-2 p-4 rounded-xl border-2',
                                        'transition-colors duration-150 cursor-pointer text-sm font-medium min-h-[90px]',
                                        occupation.bg,
                                        profile.occupation === occupation.key && 'ring-2 ring-primary ring-offset-2'
                                    )}
                                >
                                    <occupation.icon className="h-6 w-6 text-primary" strokeWidth={1.75} aria-hidden="true" />
                                    <span className="leading-snug text-xs">{t.occupations[occupation.key]}</span>
                                </button>
                            ))}
                        </div>
                    </div>
                )}

                {/* ── Step 2: State ── */}
                {step === 2 && (
                    <div>
                        <h1 className="mb-2 text-2xl font-bold tracking-tight text-foreground sm:text-3xl">{t.steps.state.title}</h1>
                        <p className="text-sm text-muted-foreground mb-6">{t.steps.state.subtitle}</p>
                        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 max-h-80 overflow-y-auto p-1">
                            {INDIAN_STATES.map((st) => (
                                <button
                                    key={st}
                                    onClick={() => handleState(st)}
                                    className={cn(
                                        'min-h-11 rounded-lg border px-3 py-2.5 text-left text-xs transition-colors duration-100',
                                        profile.state === st
                                            ? 'border-primary bg-primary/5 text-primary font-semibold'
                                            : 'border-border/60 bg-background hover:border-primary/30 hover:bg-muted/40 text-muted-foreground hover:text-foreground'
                                    )}
                                >
                                    {st === INITIAL_PROFILE.state ? t.allIndia : st}
                                </button>
                            ))}
                        </div>
                        <div className="flex gap-2 mt-6">
                            <Button variant="outline" size="sm" onClick={() => setStep(1)} className="min-h-11 gap-1 rounded-lg">
                                <ArrowLeft className="h-3.5 w-3.5" />
                                {t.back}
                            </Button>
                        </div>
                    </div>
                )}

                {/* ── Step 3: Income ── */}
                {step === 3 && (
                    <div>
                        <h1 className="mb-2 text-2xl font-bold tracking-tight text-foreground sm:text-3xl">{t.steps.income.title}</h1>
                        <p className="text-sm text-muted-foreground mb-6">{t.steps.income.subtitle}</p>
                        <div className="flex flex-col gap-3">
                            {t.incomeRanges.map((range) => (
                                <button
                                    key={range.value}
                                    onClick={() => handleIncome(range.value)}
                                    className={cn(
                                        'flex items-center justify-between px-4 py-3.5 rounded-xl border-2 text-sm font-medium transition-colors duration-150',
                                        profile.income === range.value
                                            ? 'border-primary bg-primary/5 text-primary'
                                            : 'border-border/60 bg-background hover:border-primary/30 hover:bg-muted/40 text-foreground'
                                    )}
                                >
                                    <span>{range.label}</span>
                                    {profile.income === range.value && (
                                        <span className="h-2 w-2 rounded-full bg-primary" />
                                    )}
                                </button>
                            ))}
                        </div>
                        <div className="flex gap-2 mt-6">
                            <Button variant="outline" size="sm" onClick={() => setStep(2)} className="min-h-11 gap-1 rounded-lg">
                                <ArrowLeft className="h-3.5 w-3.5" />
                                {t.back}
                            </Button>
                        </div>
                    </div>
                )}

                {/* ── Step 4: Profile details ── */}
                {step === 4 && (
                    <div>
                        <h1 className="mb-2 text-2xl font-bold tracking-tight text-foreground sm:text-3xl">{t.steps.details.title}</h1>
                        <p className="text-sm text-muted-foreground mb-6">{t.steps.details.subtitle}</p>

                        <div className="flex flex-col gap-4 mb-6">
                            <div>
                                <label htmlFor="scheme-age" className="text-xs font-semibold text-foreground mb-1.5 block">
                                    {t.steps.details.ageLabel}
                                </label>
                                <input
                                    id="scheme-age"
                                    type="number"
                                    min="1"
                                    max="120"
                                    placeholder={t.steps.details.agePlaceholder}
                                    value={profile.age}
                                    onChange={(e) => setProfile(p => ({ ...p, age: e.target.value }))}
                                    className={FIELD_CLASS}
                                />
                            </div>

                            <div>
                                <label htmlFor="scheme-land" className="text-xs font-semibold text-foreground mb-1.5 block">
                                    {t.steps.details.landLabel}
                                </label>
                                <input
                                    id="scheme-land"
                                    type="number"
                                    min="0"
                                    step="any"
                                    placeholder={t.steps.details.landPlaceholder}
                                    value={profile.land_size}
                                    onChange={(e) => setProfile(p => ({ ...p, land_size: e.target.value }))}
                                    className={FIELD_CLASS}
                                />
                            </div>
                            <div>
                                <label htmlFor="scheme-gender" className="text-xs font-semibold text-foreground mb-1.5 block">
                                    {t.gender.label}
                                </label>
                                <select
                                    id="scheme-gender"
                                    value={profile.gender ?? ''}
                                    onChange={(e) => setProfile(p => ({ ...p, gender: e.target.value || null }))}
                                    className={FIELD_CLASS}
                                >
                                    <option value="">{t.gender.unspecified}</option>
                                    {GENDERS.map(gender => <option key={gender} value={gender}>{t.gender[gender]}</option>)}
                                </select>
                            </div>
                            <div>
                                <label htmlFor="scheme-bpl" className="text-xs font-semibold text-foreground mb-1.5 block">
                                    {t.bpl.label}
                                </label>
                                <select
                                    id="scheme-bpl"
                                    value={profile.bpl === null ? '' : String(profile.bpl)}
                                    onChange={(e) => {
                                        const value = e.target.value
                                        setProfile(p => ({ ...p, bpl: value === '' ? null : value === 'true' }))
                                    }}
                                    className={FIELD_CLASS}
                                >
                                    <option value="">{t.bpl.unknown}</option>
                                    <option value="true">{t.bpl.yes}</option>
                                    <option value="false">{t.bpl.no}</option>
                                </select>
                            </div>
                        </div>

                        {error && (
                            <p role="alert" className="mb-4 flex items-start gap-2 rounded-lg border border-destructive/20 bg-destructive/5 p-3 text-xs text-destructive">
                                <CircleAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
                                {t.recommendError}
                            </p>
                        )}

                        <div className="flex gap-2">
                            <Button variant="outline" size="sm" onClick={() => setStep(3)} className="min-h-11 gap-1 rounded-lg">
                                <ArrowLeft className="h-3.5 w-3.5" />
                                {t.back}
                            </Button>
                            <Button
                                onClick={handleSubmit}
                                disabled={!profile.age}
                                className="h-auto min-h-11 flex-1 gap-2 whitespace-normal rounded-lg"
                            >
                                <Sparkles className="h-4 w-4" />
                                {t.submit}
                                <ArrowRight className="h-4 w-4" />
                            </Button>
                        </div>
                    </div>
                )}
            </div>
        </div>
    )
}

export default SchemeRecommender
