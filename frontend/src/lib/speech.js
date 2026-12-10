// Read text aloud. Uses a voice built into the device when it has one for the
// language (free, instant); otherwise asks the backend for MP3 audio. Most
// desktop browsers ship English voices only, so Indian languages need the backend.
import { useCallback, useEffect, useRef, useState } from 'react'
import { API_BASE_URL } from '@/lib/api'
import { SPEECH_LANGUAGES } from '@/lib/translations'

const BROWSER_CHUNK = 180 // Chrome stops long utterances after ~15 seconds
const SERVER_CHUNK = 1200 // the backend accepts up to 1500 characters per request

let generation = 0 // bumped on every new speak/stop; older playbacks end themselves
let currentAudio = null
let currentAbort = null

const normalize = (lang) => (lang || '').replace('_', '-').toLowerCase()

function loadVoices() {
  const speech = window.speechSynthesis
  const voices = speech.getVoices()
  if (voices.length) return Promise.resolve(voices)
  return new Promise((resolve) => {
    const done = () => resolve(speech.getVoices())
    speech.addEventListener('voiceschanged', done, { once: true })
    setTimeout(done, 1000)
  })
}

async function findBrowserVoice(langCode) {
  if (!('speechSynthesis' in window)) return null
  const want = normalize(langCode)
  const base = want.split('-')[0]
  const voices = await loadVoices()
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

function speakWithBrowser(chunks, voice, myGeneration) {
  const speech = window.speechSynthesis
  return new Promise((resolve, reject) => {
    let index = 0
    const next = () => {
      if (myGeneration !== generation || index >= chunks.length) return resolve()
      const utterance = new SpeechSynthesisUtterance(chunks[index++])
      utterance.voice = voice
      utterance.lang = voice.lang
      utterance.rate = 0.95
      utterance.onend = next
      utterance.onerror = (e) => (e.error === 'interrupted' || e.error === 'canceled' ? resolve() : reject(new Error(e.error)))
      speech.speak(utterance)
    }
    next()
  })
}

async function fetchAudio(text, language, signal) {
  const response = await fetch(`${API_BASE_URL}/tts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, language }),
    signal,
  })
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    throw new Error(typeof data?.detail === 'string' ? data.detail : 'Reading aloud is not available right now.')
  }
  return URL.createObjectURL(await response.blob())
}

function play(url, myGeneration) {
  return new Promise((resolve, reject) => {
    if (myGeneration !== generation) return resolve()
    const audio = new Audio(url)
    currentAudio = audio
    audio.onended = () => resolve()
    audio.onpause = () => resolve() // stopSpeaking() pauses it
    audio.onerror = () => reject(new Error('Could not play the audio.'))
    audio.play().catch(reject)
  })
}

async function speakWithServer(chunks, language, myGeneration) {
  const abort = new AbortController()
  currentAbort = abort
  const urls = []
  try {
    let pending = fetchAudio(chunks[0], language, abort.signal)
    for (let i = 0; i < chunks.length; i++) {
      const url = await pending
      urls.push(url)
      // Fetch the next piece while this one plays.
      pending = i + 1 < chunks.length ? fetchAudio(chunks[i + 1], language, abort.signal) : null
      pending?.catch(() => {}) // surfaced when awaited
      await play(url, myGeneration)
      if (myGeneration !== generation) break
    }
  } catch (e) {
    if (e.name !== 'AbortError' && myGeneration === generation) throw e
  } finally {
    urls.forEach((u) => URL.revokeObjectURL(u))
  }
}

export function stopSpeaking() {
  generation++
  if ('speechSynthesis' in window) window.speechSynthesis.cancel()
  currentAbort?.abort()
  currentAbort = null
  if (currentAudio) {
    currentAudio.pause()
    currentAudio = null
  }
}

// Resolves when reading finishes or is stopped; rejects with a user-facing message.
export async function speak(text, language) {
  stopSpeaking()
  const myGeneration = generation
  const clean = speakable(text)
  if (!clean) return
  const langCode = SPEECH_LANGUAGES[language] || SPEECH_LANGUAGES.English
  const voice = await findBrowserVoice(langCode)
  if (myGeneration !== generation) return
  if (voice) return speakWithBrowser(splitText(clean, BROWSER_CHUNK), voice, myGeneration)
  return speakWithServer(splitText(clean, SERVER_CHUNK), language, myGeneration)
}

// Listen/Stop button state for one piece of text.
export function useSpeaker() {
  const [speaking, setSpeaking] = useState(false)
  const [error, setError] = useState(null)
  const speakingRef = useRef(false)

  useEffect(() => () => {
    if (speakingRef.current) stopSpeaking() // card removed while it was reading
  }, [])

  const toggle = useCallback(async (text, language) => {
    if (speakingRef.current) {
      stopSpeaking()
      return
    }
    setError(null)
    speakingRef.current = true
    setSpeaking(true)
    try {
      await speak(text, language)
    } catch (e) {
      setError(e.message || 'Reading aloud is not available right now.')
    } finally {
      speakingRef.current = false
      setSpeaking(false)
    }
  }, [])

  return { speaking, error, toggle }
}
