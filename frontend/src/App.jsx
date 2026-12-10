import { useEffect, useState } from 'react'
import './index.css'
import LanguageSelect from './components/LanguageSelect'
import ChatInterface from './components/ChatInterface'
import LandingPage from './components/LandingPage'
import SchemeRecommender from './components/SchemeRecommender'
import BrandMark from './components/BrandMark'
import { Home, Globe, Target, MessageSquare } from 'lucide-react'
import { getT, LANGUAGES } from '@/lib/translations'
import { stopSpeaking } from '@/lib/speech'
import { cn } from '@/lib/utils'

const LANGUAGE_KEY = 'saarthi-language'
const PATHS = ['/', '/language', '/chat', '/schemes']

function savedLanguage() {
  try {
    const choice = localStorage.getItem(LANGUAGE_KEY)
    return LANGUAGES.find(({ name }) => name === choice)?.name ?? null
  } catch {
    return null
  }
}

function viewPath(path, language) {
  const normalized = path.replace(/\/+$/, '') || '/'
  if (normalized === '/chat' && !language) return '/language'
  return PATHS.includes(normalized) ? normalized : '/'
}

function AppNavigation({ path, language, onNavigate }) {
  const t = getT(language)
  const currentLanguage = LANGUAGES.find(({ name }) => name === language)
  const items = [
    { href: '/', icon: Home, label: t.nav.home },
    { href: '/chat', icon: MessageSquare, label: t.nav.chat },
    { href: '/schemes', icon: Target, label: t.submit },
    { href: '/language', icon: Globe, label: t.nav.language, detail: currentLanguage },
  ]

  return (
    <aside className="app-navigation shrink-0 border-b border-border/60 bg-muted/20 md:flex md:w-[220px] md:flex-col md:border-b-0 md:border-r md:p-4">
      <div className="mb-8 hidden items-center gap-2.5 px-1 md:flex">
        <BrandMark />
        <span className="text-lg font-bold tracking-tight">Saarthi</span>
      </div>
      <nav aria-label={t.nav.label} className="grid grid-cols-4 gap-1 md:flex md:flex-col">
        {items.map(({ href, icon, label, detail }) => {
          const Icon = icon
          return (
            <a
              key={href}
              href={viewPath(href, language)}
              aria-current={path === href ? 'page' : undefined}
              onClick={(event) => {
                if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
                event.preventDefault()
                onNavigate(href)
              }}
              className={cn(
                'flex min-h-12 min-w-0 flex-col items-center justify-center gap-1 overflow-hidden rounded-lg px-1 py-1.5 text-center text-[11px] font-medium leading-tight',
                'transition-colors md:flex-row md:justify-start md:gap-2.5 md:px-3 md:text-left md:text-sm',
                path === href ? 'bg-secondary font-semibold text-primary' : 'text-muted-foreground hover:bg-accent hover:text-foreground',
              )}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="min-w-0 max-w-full [overflow-wrap:anywhere]">
                {label}
                {detail && (
                  <span lang={detail.locale} className="mt-0.5 block text-[10px] font-normal text-muted-foreground">
                    {detail.native}
                  </span>
                )}
              </span>
            </a>
          )
        })}
      </nav>
    </aside>
  )
}

function App() {
  const [language, setLanguage] = useState(savedLanguage)
  const [{ path, visited }, setRoute] = useState(() => {
    const initialPath = viewPath(window.location.pathname, language)
    return { path: initialPath, visited: new Set([initialPath]) }
  })
  const [preFillMessage, setPreFillMessage] = useState(null)

  const setPath = (next) => {
    setRoute(current => current.path === next
      ? current
      : { path: next, visited: new Set([...current.visited, next]) })
  }

  useEffect(() => {
    function syncPath() {
      const current = window.location.pathname
      const next = viewPath(current, language)
      if (next !== current) window.history.replaceState(null, '', next)
      setPath(next)
    }

    function handlePop() {
      setPreFillMessage(null)
      syncPath()
    }

    syncPath()
    window.addEventListener('popstate', handlePop)
    return () => window.removeEventListener('popstate', handlePop)
  }, [language])

  useEffect(() => () => stopSpeaking(), [path])

  useEffect(() => {
    const locale = path === '/' ? 'en' : LANGUAGES.find(({ name }) => name === language)?.locale
    document.documentElement.lang = locale || 'en'
  }, [language, path])

  const navigate = (destination, nextLanguage = language) => {
    const next = viewPath(destination, nextLanguage)
    if (next === window.location.pathname) return
    window.history.pushState(null, '', next)
    setPath(next)
    window.scrollTo({ top: 0, behavior: 'instant' })
  }

  const handleNavigation = (destination) => {
    setPreFillMessage(null)
    navigate(destination)
  }

  const handleLanguageSelect = (choice) => {
    // Prime the speech engine during a user interaction.
    if ('speechSynthesis' in window) {
      const utterance = new SpeechSynthesisUtterance('')
      utterance.volume = 0
      window.speechSynthesis.speak(utterance)
    }
    try {
      localStorage.setItem(LANGUAGE_KEY, choice)
    } catch {
      // The language still works in this tab when storage is unavailable.
    }
    setLanguage(choice)
    navigate('/chat', choice)
  }

  const handleLearnMore = (scheme) => {
    setPreFillMessage(`Tell me everything about ${scheme.name} — how to apply, eligibility, and benefits.`)
    navigate('/chat')
  }

  return (
    <>
      {path === '/' && (
        <LandingPage
          onStart={() => handleNavigation('/chat')}
          onFindSchemes={() => handleNavigation('/schemes')}
          onSelectLanguage={handleLanguageSelect}
        />
      )}
      <div hidden={path === '/'} className={cn(
        'app-shell w-full flex-col overflow-hidden bg-background text-foreground md:flex-row',
        path !== '/' && 'flex',
      )}>
        <AppNavigation path={path} language={language} onNavigate={handleNavigation} />
        <main className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
          {path === '/language' && <LanguageSelect language={language} onSelect={handleLanguageSelect} />}
          {visited.has('/chat') && (
            <div hidden={path !== '/chat'} className={cn('min-h-0 flex-1 flex-col', path === '/chat' && 'flex')}>
              <ChatInterface
                active={path === '/chat'}
                language={language}
                onFindSchemes={() => handleNavigation('/schemes')}
                preFillMessage={preFillMessage}
                onPreFillConsumed={() => setPreFillMessage(null)}
              />
            </div>
          )}
          {visited.has('/schemes') && (
            <div hidden={path !== '/schemes'} className={cn('min-h-0 flex-1 flex-col', path === '/schemes' && 'flex')}>
              <SchemeRecommender active={path === '/schemes'} language={language} onLearnMore={handleLearnMore} />
            </div>
          )}
        </main>
      </div>
    </>
  )
}

export default App
