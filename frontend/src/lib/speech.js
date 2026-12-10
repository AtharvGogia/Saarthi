// Read text aloud. Uses a voice built into the device when it has one for the
// language (free, instant); otherwise asks the backend for MP3 audio. Most
// desktop browsers ship English voices only, so Indian languages need the backend.
import { useCallback, useEffect, useRef, useState } from 'react'
import { API_BASE_URL } from '@/lib/api'
import { SPEECH_LANGUAGES } from '@/lib/translations'

const BROWSER_CHUNK = 180 // Chrome stops long utterances after ~15 seconds
const BROWSER_RESTART_DELAY = 50
const SERVER_CHUNK = 1200 // the backend accepts up to 1500 characters per request
const READ_ERROR = 'Reading aloud is not available right now.'
// A 10 ms silent PCM WAV with an audio track, used to start playback during the click.
const SILENT_AUDIO = 'data:audio/wav;base64,UklGRnQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YVAAAACAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgA=='

let generation = 0 // bumped on every new speak/stop; older playbacks end themselves
let sharedAudio = null
let currentAbort = null
let browserSpeechReadyAt = 0

const normalize = (lang) => (lang || '').replace('_', '-').toLowerCase()

function loadVoices(signal) {
  const speech = window.speechSynthesis
  const voices = speech.getVoices()
  if (voices.length) return Promise.resolve(voices)
  return new Promise((resolve) => {
    const finish = () => {
      clearTimeout(timeout)
      speech.removeEventListener('voiceschanged', finish)
      signal.removeEventListener('abort', finish)
      resolve(signal.aborted ? [] : speech.getVoices())
    }
    const timeout = setTimeout(finish, 1000)
    speech.addEventListener('voiceschanged', finish)
    signal.addEventListener('abort', finish)
  })
}

async function findBrowserVoice(langCode, signal) {
  if (!('speechSynthesis' in window)) return null
  const want = normalize(langCode)
  const base = want.split('-')[0]
  const voices = await loadVoices(signal)
  const exact = voices.filter((v) => normalize(v.lang) === want)
  // Any regional English voice reads English fine; other languages need their own voice.
  const usable = exact.length ? exact : base === 'en' ? voices.filter((v) => normalize(v.lang).startsWith('en')) : []
  return usable.find((v) => /Google|Natural|Premium|Online/.test(v.name)) || usable[0] || null
}

// Clean answer text for speech: no citation markers or markdown symbols.
function speakable(text) {
  return (text || '')
    .replace(/\[\d+(?:\s*,\s*\d+)*\]/g, '')
    .replace(/[*_#`>|]/g, ' ')
    .replace(/https?:\/\/\S+/g, '')
    .replace(/\s+/g, ' ')
    .trim()
}

// Split at sentence ends (including the Devanagari danda) into pieces of at most `max` characters.
export function splitText(text, max) {
  const sentences = text.match(/[^.!?।॥\n]+[.!?।॥]*\s*/g) || [text]
  const chunks = []
  let current = ''
  for (let sentence of sentences) {
    while (sentence.length > max) { // one very long sentence: break at a space
      const cut = sentence.lastIndexOf(' ', max) > max / 2 ? sentence.lastIndexOf(' ', max) : max
      if (current) { chunks.push(current.trim()); current = '' }
      chunks.push(sentence.slice(0, cut).trim())
      sentence = sentence.slice(cut)
    }
    if ((current + sentence).length > max) { chunks.push(current.trim()); current = '' }
    current += sentence
  }
  if (current.trim()) chunks.push(current.trim())
  return chunks.filter(Boolean)
}

async function speakWithBrowser(chunks, voice, abort) {
  const speech = window.speechSynthesis
  const { signal } = abort
  for (const chunk of chunks) {
    if (signal.aborted) return
    await new Promise((resolve, reject) => {
      const utterance = new SpeechSynthesisUtterance(chunk)
      utterance.voice = voice
      utterance.lang = voice.lang
      utterance.rate = 0.95
      // The abort listener also keeps the utterance alive until playback settles.
      const finish = (error) => {
        signal.removeEventListener('abort', stop)
        utterance.onend = null
        utterance.onerror = null
        if (error) reject(error)
        else resolve()
      }
      const stop = () => finish()
      utterance.onend = stop
      utterance.onerror = ({ error }) => {
        if (error === 'interrupted' || error === 'canceled') abort.abort()
        else finish(new Error(READ_ERROR))
      }
      signal.addEventListener('abort', stop)
      try {
        speech.speak(utterance)
      } catch (error) {
        finish(error)
      }
    })
  }
}

function waitForBrowserSpeech(signal) {
  const remaining = browserSpeechReadyAt - performance.now()
  if (remaining <= 0 || signal.aborted) return
  return new Promise((resolve) => {
    const finish = () => {
      clearTimeout(timer)
      signal.removeEventListener('abort', finish)
      resolve()
    }
    const timer = setTimeout(finish, remaining)
    signal.addEventListener('abort', finish, { once: true })
  })
}

async function fetchAudio(text, language, signal) {
  const response = await fetch(`${API_BASE_URL}/tts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, language }),
    signal,
  })
  if (!response.ok) throw new Error(READ_ERROR)
  return response.blob()
}

function unlockAudio(myGeneration) {
  const audio = sharedAudio ??= new Audio()
  audio.src = SILENT_AUDIO
  // Call play while the Listen click still grants playback permission on Safari.
  audio.play().then(() => {
    if (myGeneration === generation && audio.src === SILENT_AUDIO) audio.pause()
  }).catch(() => {}) // A failed unlock is surfaced if the real audio also fails.
  return audio
}

function play(audio, url, signal) {
  return new Promise((resolve, reject) => {
    const finish = (error) => {
      signal.removeEventListener('abort', stop)
      audio.onended = null
      audio.onpause = null
      audio.onerror = null
      if (error) reject(error)
      else resolve()
    }
    const stop = () => finish()
    audio.src = url
    audio.onended = stop
    audio.onpause = () => {
      if (audio.paused && !audio.ended) stopSpeaking()
    }
    audio.onerror = () => finish(new Error(READ_ERROR))
    signal.addEventListener('abort', stop)
    audio.play().catch((error) => {
      // The shared element may already belong to a newer reading.
      if (!signal.aborted) finish(error)
    })
  })
}

async function speakWithServer(chunks, language, audio, signal) {
  let pending = fetchAudio(chunks[0], language, signal)
  for (let i = 0; i < chunks.length; i++) {
    const blob = await pending
    if (signal.aborted) return
    // Fetch the next piece while this one plays. Only active audio gets an object URL.
    pending = i + 1 < chunks.length ? fetchAudio(chunks[i + 1], language, signal) : null
    pending?.catch(() => {}) // surfaced when awaited
    const url = URL.createObjectURL(blob)
    try {
      await play(audio, url, signal)
    } finally {
      if (audio.src === url) {
        audio.pause()
        audio.removeAttribute('src')
        audio.load()
      }
      URL.revokeObjectURL(url)
    }
    if (signal.aborted) return
  }
}

export function stopSpeaking() {
  generation++
  currentAbort?.abort()
  currentAbort = null
  const speech = window.speechSynthesis
  if (speech?.speaking || speech?.pending) {
    speech.cancel()
    // Some engines drop the replacement when it is queued immediately after cancel().
    browserSpeechReadyAt = performance.now() + BROWSER_RESTART_DELAY
  }
  sharedAudio?.pause()
}

// Resolves when reading finishes or is stopped; rejects with a user-facing message.
export async function speak(text, language, { signal, interrupt = true } = {}) {
  const clean = speakable(text)
  if (!clean || signal?.aborted || (!interrupt && currentAbort)) return
  stopSpeaking()
  const myGeneration = generation
  const abort = new AbortController()
  currentAbort = abort
  const name = Object.hasOwn(SPEECH_LANGUAGES, language) ? language : 'English'
  const stop = () => {
    if (myGeneration === generation) stopSpeaking()
  }
  signal?.addEventListener('abort', stop, { once: true })
  try {
    const audio = unlockAudio(myGeneration)
    const voice = await findBrowserVoice(SPEECH_LANGUAGES[name], abort.signal)
    if (myGeneration !== generation) return
    if (voice) {
      await waitForBrowserSpeech(abort.signal)
      await speakWithBrowser(splitText(clean, BROWSER_CHUNK), voice, abort)
    } else {
      await speakWithServer(splitText(clean, SERVER_CHUNK), name, audio, abort.signal)
    }
  } catch {
    if (myGeneration === generation) throw new Error(READ_ERROR)
  } finally {
    signal?.removeEventListener('abort', stop)
    abort.abort()
    if (currentAbort === abort) currentAbort = null
  }
}

// Listen/Stop button state for one piece of text.
export function useSpeaker() {
  const [speaking, setSpeaking] = useState(false)
  const [error, setError] = useState(null)
  const speakingGeneration = useRef(null)

  useEffect(() => () => {
    if (speakingGeneration.current === generation) stopSpeaking()
  }, [])

  const toggle = useCallback(async (text, language) => {
    if (speakingGeneration.current !== null) {
      if (speakingGeneration.current === generation) stopSpeaking()
      return
    }
    setError(null)
    setSpeaking(true)
    const playback = speak(text, language)
    speakingGeneration.current = generation
    try {
      await playback
    } catch {
      setError(READ_ERROR)
    } finally {
      speakingGeneration.current = null
      setSpeaking(false)
    }
  }, [])

  return { speaking, error, toggle }
}
