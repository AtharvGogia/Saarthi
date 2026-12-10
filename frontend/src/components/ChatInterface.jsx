import { useState, useRef, useEffect } from 'react'
import AnswerCard from './AnswerCard'
import BrandMark from './BrandMark'
import { Button } from '@/components/ui/button'
import { Mic, MicOff, Send, MessageSquare, Target } from 'lucide-react'
import { cn } from '@/lib/utils'
import { sendChat, streamChat } from '@/lib/api'
import { getT, SPEECH_LANGUAGES } from '@/lib/translations'

// Statuses whose message is meant for the user; trying again at once would not help.
const SHOWN_STATUSES = [400, 413, 429, 503]

function ChatInterface({ active, language, onFindSchemes, preFillMessage, onPreFillConsumed }) {
  const [messages, setMessages] = useState([])
  const [inputText, setInputText] = useState('')
  const [waitingCount, setWaitingCount] = useState(0) // questions with no answer text yet
  const [isRecording, setIsRecording] = useState(false)
  const [micError, setMicError] = useState(false)
  const chatEndRef = useRef(null)
  const scrollRef = useRef(null)
  const lastId = useRef(0)
  const recognitionRef = useRef(null)
  const pendingChats = useRef(new Set())
  const sentPreFill = useRef(null)
  const isTyping = waitingCount > 0
  const labels = getT(language)
  const t = labels.chat
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
  const micLabel = !SpeechRecognition ? t.micUnavailable : isRecording ? t.micStop : t.micStart

  useEffect(() => {
    if (!active || (!messages.length && !isTyping)) return
    const streamed = messages.at(-1)?.streamed
    const box = scrollRef.current
    // Do not pull the reader back down if they scrolled up while the answer was growing.
    if (streamed && box && box.scrollHeight - box.scrollTop - box.clientHeight > 150) return
    chatEndRef.current?.scrollIntoView({ behavior: streamed ? 'auto' : 'smooth' })
  }, [active, messages, isTyping])

  const handleSend = async (textOverride = null) => {
    const text = textOverride || inputText
    if (!text.trim()) return

    const request = new AbortController()
    pendingChats.current.add(request)
    const { signal } = request
    const userMsg = { id: ++lastId.current, type: 'user', text }
    const replyId = ++lastId.current
    setMessages(prev => [...prev, userMsg])
    setInputText('')
    setWaitingCount(n => n + 1)

    let waiting = true
    const stopWaiting = () => {
      if (!waiting) return
      waiting = false
      setWaitingCount(n => n - 1)
    }
    // Adds the reply the first time, updates it after that.
    const showReply = (fields) => {
      stopWaiting()
      setMessages(prev => prev.some(m => m.id === replyId)
        ? prev.map(m => (m.id === replyId ? { ...m, ...fields } : m))
        : [...prev, { id: replyId, type: 'saarthi', ...fields }])
    }

    let answer = ''
    let sources = []
    let received = false // the stream has sent something
    let finished = false
    const showFailure = (message) => {
      finished = true
      showReply({
        text: answer ? `${answer}\n\n${t.interrupted}` : message,
        grounded: false,
        streaming: false,
      })
    }

    try {
      try {
        await streamChat(text, language, {
          signal,
          onSources: (event) => {
            received = true
            sources = event.sources
          },
          onDelta: (event) => {
            received = true
            answer += event.text
            showReply({ text: answer, streaming: true, streamed: true })
          },
          onDone: (event) => {
            received = true
            finished = true
            showReply({ text: event.answer || t.notFound, sources, grounded: event.grounded, streaming: false })
          },
          onError: (event) => {
            received = true
            showFailure(event.message)
          },
        })
      } catch (error) {
        if (signal.aborted) return
        console.error('Stream error:', error)
        if (finished) return
        if (received) return showFailure(t.unreachable)
        if (SHOWN_STATUSES.includes(error.status)) return showFailure(error.detail || t.unreachable)

        const data = await sendChat(text, language, signal)
        if (signal.aborted) return
        if (!data.saarthi_response && data.grounded !== false) throw new Error('Empty response from server')
        showReply({
          text: data.saarthi_response || t.notFound,
          sources: data.sources || [],
          grounded: data.grounded,
        })
      }
    } catch (error) {
      if (signal.aborted) return
      console.error('Error:', error)
      showFailure((SHOWN_STATUSES.includes(error.status) && error.detail) || t.unreachable)
    } finally {
      pendingChats.current.delete(request)
      if (!signal.aborted) stopWaiting()
    }
  }

  useEffect(() => {
    if (!active || sentPreFill.current === preFillMessage) return
    if (!preFillMessage) {
      sentPreFill.current = null
      return
    }
    const timer = setTimeout(() => {
      sentPreFill.current = preFillMessage
      handleSend(preFillMessage)
      onPreFillConsumed?.()
    }, 0)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, preFillMessage])

  // Hidden chat keeps receiving replies. Abort all requests if the view is removed.
  useEffect(() => {
    const requests = pendingChats.current
    return () => {
      for (const request of requests) request.abort()
    }
  }, [])

  useEffect(() => () => {
    const recognition = recognitionRef.current
    if (recognition) {
      recognition.onend = null
      recognition.onresult = null
      recognition.onerror = null
      recognition.abort()
      recognitionRef.current = null
      setIsRecording(false)
    }
  }, [active, language])

  const toggleRecording = () => {
    if (!SpeechRecognition) return
    if (recognitionRef.current) {
      recognitionRef.current.stop()
      return
    }

    setMicError(false)
    const recognition = new SpeechRecognition()
    recognition.lang = SPEECH_LANGUAGES[language] || SPEECH_LANGUAGES.English
    recognition.onend = () => {
      recognitionRef.current = null
      setIsRecording(false)
    }
    recognition.onerror = (event) => {
      if (event.error !== 'aborted') setMicError(true)
    }
    recognition.onresult = (event) => handleSend(event.results[0][0].transcript)
    try {
      recognition.start()
      recognitionRef.current = recognition
      setIsRecording(true)
    } catch {
      setMicError(true)
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col bg-background">
      {/* Header */}
      <header className="sticky top-0 z-10 border-b border-border/60 bg-background/95 backdrop-blur-sm">
        <div className="mx-auto flex min-h-14 w-full max-w-3xl items-center gap-2.5 px-4 py-2 sm:px-6">
          <BrandMark />
          <div>
            <h1 className="text-sm font-semibold">{labels.nav.chat}</h1>
            <p className="text-xs text-muted-foreground">{t.sourceHint}</p>
          </div>
        </div>
      </header>

      {/* Messages */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 py-6 flex flex-col gap-6">
          {messages.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-4 text-center text-muted-foreground sm:py-16">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-border/60 bg-muted/40 mb-5">
                <MessageSquare className="h-6 w-6 text-muted-foreground" />
              </div>
              <h2 className="mb-2 text-2xl font-bold tracking-tight text-foreground sm:text-3xl">{t.welcome}</h2>
              <p className="mb-6 max-w-sm text-sm text-muted-foreground">{t.welcomeHint}</p>
              <div className="grid w-full max-w-lg grid-cols-1 gap-2 sm:grid-cols-2">
                <button
                  type="button"
                  onClick={onFindSchemes}
                  className="flex min-h-11 items-center gap-2 rounded-xl border border-primary/30 bg-primary/5 px-3 py-2 text-left text-xs font-medium text-primary transition-colors hover:bg-primary/10"
                >
                  <Target className="h-4 w-4 shrink-0" aria-hidden="true" />
                  {labels.submit}
                </button>
                {t.suggestions.map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => handleSend(s)}
                    className="min-h-11 rounded-xl border border-border/60 bg-background px-3 py-2 text-left text-xs text-muted-foreground transition-colors hover:border-primary/30 hover:bg-muted/40 hover:text-foreground"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={cn('flex w-full', msg.type === 'user' ? 'justify-end' : 'justify-start')}
              >
                {msg.type === 'saarthi' ? (
                  <div className="w-full">
                    <AnswerCard content={msg} language={language} />
                  </div>
                ) : (
                  <div className="max-w-[80%] break-words bg-primary text-primary-foreground px-4 py-2.5 rounded-2xl rounded-br-sm text-sm leading-relaxed shadow-sm">
                    {msg.text}
                  </div>
                )}
              </div>
            ))
          )}

          {isTyping && (
            <div className="flex justify-start">
              <div className="flex items-center gap-1.5 px-4 py-3 rounded-2xl rounded-bl-sm border border-border/60 bg-muted/40">
                <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground animate-bounce [animation-delay:-0.3s]" />
                <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground animate-bounce [animation-delay:-0.15s]" />
                <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground animate-bounce" />
              </div>
            </div>
          )}
          <div ref={chatEndRef} />
        </div>
      </div>

      <div className="chat-composer border-t border-border/60 bg-background/95 px-4 pt-3 backdrop-blur-sm sm:px-6">
        <div className="mx-auto max-w-3xl">
          {micError && <p role="status" className="mb-2 text-xs text-muted-foreground">{t.micError}</p>}
          <div className="flex items-center gap-2 rounded-xl border border-border/60 bg-background p-1.5 shadow-sm">
            <input
              type="text"
              className="min-h-11 min-w-0 flex-1 rounded-lg bg-transparent px-2 text-base text-foreground placeholder:text-muted-foreground md:text-sm"
              placeholder={t.placeholder}
              aria-label={t.placeholder}
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing && handleSend()}
            />
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={toggleRecording}
                disabled={!SpeechRecognition}
                aria-label={micLabel}
                title={micLabel}
                className={cn(
                  'flex h-11 w-11 shrink-0 items-center justify-center rounded-lg transition-colors disabled:cursor-not-allowed disabled:opacity-50',
                  isRecording
                    ? 'animate-pulse bg-red-100 text-red-500'
                    : 'text-muted-foreground enabled:hover:bg-muted/60 enabled:hover:text-foreground',
                )}
              >
                {isRecording ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>
              <Button
                type="button"
                onClick={() => handleSend()}
                disabled={!inputText.trim()}
                aria-label={t.send}
                className="h-11 w-11 rounded-lg px-0"
              >
                <Send className="h-4 w-4" />
              </Button>
            </div>
          </div>
          <p className="mt-2 text-center text-[10px] text-muted-foreground">{t.disclaimer}</p>
        </div>
      </div>
    </div>
  )
}

export default ChatInterface
