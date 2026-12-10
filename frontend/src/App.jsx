import React, { useState } from 'react'
import './index.css'
import LanguageSelect from './components/LanguageSelect'
import ChatInterface from './components/ChatInterface'
import LandingPage from './components/LandingPage'
import SchemeRecommender from './components/SchemeRecommender'
import { Button } from '@/components/ui/button'
import { Home, Globe, Target, MessageSquare } from 'lucide-react'

function App() {
  const [view, setView] = useState('landing') // landing, language, chat, recommend
  const [language, setLanguage] = useState(null)
  const [preFillMessage, setPreFillMessage] = useState(null)

  const handleStart = () => setView('language')

  const handleLanguageSelect = (lang) => {
    // Prime the speech engine to unlock it for future automated guidance
    if ('speechSynthesis' in window) {
      const utterance = new SpeechSynthesisUtterance('')
      utterance.volume = 0
      window.speechSynthesis.speak(utterance)
    }
    setLanguage(lang)
    setView('chat')
    localStorage.setItem('saarthi-language', lang)
  }

  const handleBackToLanding = () => {
    setView('landing')
    setLanguage(null)
  }

  const handleBackToLanguage = () => setView('language')

  // Called from ChatInterface "Find My Schemes" suggestion
  const handleFindSchemes = () => setView('recommend')

  // Called from SchemeCard "Learn More" button — navigates to chat with pre-filled question
  // The answer comes back in the selected language, so the question can stay in English.
  const handleLearnMore = (scheme) => {
    setPreFillMessage(`Tell me everything about ${scheme.name} — how to apply, eligibility, and benefits.`)
    setView('chat')
  }

  if (view === 'landing') {
    return (
      <div className="min-h-screen w-full overflow-x-clip bg-background text-foreground font-sans">
        <LandingPage
          onStart={handleStart}
          onFindSchemes={handleFindSchemes}
          onSelectLanguage={handleLanguageSelect}
        />
      </div>
    )
  }

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-background text-foreground font-sans">
      <>
          {/* Sidebar — only shown in language/chat views */}
          <aside className="hidden md:flex w-[220px] flex-shrink-0 flex-col border-r border-border/60 bg-muted/20 p-4">
            {/* Logo */}
            <div className="flex items-center gap-2 mb-8 px-1">
              <div className="flex h-7 w-7 items-center justify-center rounded-md bg-primary">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none">
                  <path d="M12 2L3 7v10l9 5 9-5V7L12 2z" stroke="white" strokeWidth="2" strokeLinejoin="round" fill="rgba(255,255,255,0.15)" />
                  <path d="M12 7v10M7 9.5l5 2.5 5-2.5" stroke="white" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </div>
              <div>
                <p className="text-sm font-semibold leading-none">Saarthi</p>
                <p className="text-[10px] text-muted-foreground mt-0.5">AI for Citizens</p>
              </div>
            </div>

            {/* Nav */}
            <nav className="flex flex-col gap-1 flex-1">
              <Button
                variant="ghost"
                size="sm"
                className="justify-start gap-2 text-muted-foreground hover:text-foreground"
                onClick={handleBackToLanding}
              >
                <Home className="h-3.5 w-3.5" />
                Home
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="justify-start gap-2 text-muted-foreground hover:text-foreground"
                onClick={handleBackToLanguage}
              >
                <Globe className="h-3.5 w-3.5" />
                Change Language
              </Button>
              <Button
                variant={view === 'chat' ? 'secondary' : 'ghost'}
                size="sm"
                className="justify-start gap-2 text-muted-foreground hover:text-foreground"
                onClick={() => setView(language ? 'chat' : 'language')}
              >
                <MessageSquare className="h-3.5 w-3.5" />
                Ask Saarthi
              </Button>
              <Button
                variant={view === 'recommend' ? 'secondary' : 'ghost'}
                size="sm"
                className="justify-start gap-2 text-muted-foreground hover:text-foreground"
                onClick={() => setView('recommend')}
              >
                <Target className="h-3.5 w-3.5" />
                Find My Schemes
              </Button>
            </nav>

            {/* Footer */}
            <div className="mt-auto pt-4 border-t border-border/60">
              {language && (
                <div className="flex items-center gap-2 px-1 mb-2">
                  <div className="flex h-5 w-5 items-center justify-center rounded-full bg-primary text-white text-[9px] font-bold font-mono">
                    {language.slice(0, 2).toUpperCase()}
                  </div>
                  <p className="text-xs text-muted-foreground">{language}</p>
                </div>
              )}
              <p className="text-[10px] text-muted-foreground px-1">v2.0.0</p>
            </div>
          </aside>

          {/* Main content */}
          <main className="flex-1 flex flex-col overflow-hidden">
            {view === 'language' && <LanguageSelect onSelect={handleLanguageSelect} />}
            {view === 'chat' && (
              <ChatInterface
                language={language}
                onBack={handleBackToLanguage}
                onFindSchemes={handleFindSchemes}
                preFillMessage={preFillMessage}
                onPreFillConsumed={() => setPreFillMessage(null)}
              />
            )}
            {view === 'recommend' && (
              <SchemeRecommender
                language={language}
                onLearnMore={handleLearnMore}
              />
            )}
          </main>
        </>
    </div>
  )
}

export default App
