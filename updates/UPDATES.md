# Saarthi — Code Updates & Feature Documentation

> A full technical explainer of every change made to the Saarthi codebase, how each feature works, and how the parts fit together across all 3 platforms: **Website, WhatsApp Bot, and Voice Call API**.

---

## Table of Contents

1. [Platform Overview](#1-platform-overview--how-the-three-channels-connect)
2. [Feature: Personalised Scheme Recommender](#2-feature-personalised-scheme-recommender)
3. [Feature: Fraud / Scam Detector](#3-feature-fraud--scam-detector)
4. [Feature: Scam Detector V2 — Web Enhancements](#4-feature-scam-detector-v2--web-enhancements)
5. [Fix: Regional Language Rendering (? marks)](#5-fix-regional-language-rendering--marks)
6. [Platform Status Checklist](#6-platform-status-checklist)
7. [Files Changed Summary](#7-files-changed-summary)

---

## 1. Platform Overview — How the Three Channels Connect

Saarthi runs on **one shared backend** (`backend/main.py`) powered by FastAPI. This backend exposes API endpoints that all three platforms call into:

```
┌────────────────┐    HTTP POST     ┌──────────────────────────┐
│  Website (React) │ ─────────────► │  FastAPI Backend :8000   │
└────────────────┘                  │                          │
                                    │  /chat       → RAG chat  │
┌────────────────┐    Twilio Hook   │  /recommend  → schemes   │
│  WhatsApp Bot  │ ─────────────► │  /verify     → scam check│
└────────────────┘                  │  /voice-*    → TwiML XML │
                                    │  /whatsapp   → TwiML XML │
┌────────────────┐    Twilio Voice  │  /upload     → file RAG  │
│  Voice Call API│ ─────────────► └──────────────────────────┘
└────────────────┘
```

The backend uses **OpenAI GPT-4o** for AI reasoning, and a **FAISS vector database** (built from PDFs in the `/data` folder) as the source of truth for government-scheme fact-checking.

---

## 2. Feature: Personalised Scheme Recommender

### What it does
A user answers 4 profiling questions (Occupation → State → Income → Age/Land). Saarthi then recommends matching government schemes from a pool of 22 eligible schemes, enriched with details from official PDFs where possible.

### Core Logic

**File: `backend/scheme_recommender.py`**

#### Step 1 — Rule-based Eligibility Filter
The `_scheme_matches(scheme, profile)` function checks if a user's profile satisfies the hardcoded eligibility rules for each scheme (e.g., income cap, occupation type, land size).

```python
# If occupation is None or user matches → eligible
if criteria.get("occupations") and profile["occupation"] not in criteria["occupations"]:
    return False
```

#### Step 2 — RAG Enrichment (Optional, Preferred)
For each matched scheme, the system runs a similarity search in the FAISS vector database:
```python
docs = vector_db.similarity_search(f"{scheme['name']} government scheme India", k=4)
```
If real PDF content is found, GPT-4o extracts better, up-to-date details (description, benefit, how_to_apply) from it.

#### Step 3 — Hardcoded Fallback
If no PDF document is found for a scheme (or the AI says `NULL`), the system falls back to polished hardcoded data for all 22 schemes, guaranteeing a non-empty response.

#### Step 4 — Batch Translation
If the user is not using English, all scheme descriptions/benefits are translated in **one single GPT-4o batch call** with `ensure_ascii=False` to preserve all Indic Unicode characters:
```python
prompt = f"Translate the following JSON array... into {language}."
```

### How it's connected to each platform

| Platform | Trigger | Endpoint |
|---|---|---|
| **Website** | User completes 4-step wizard in `SchemeRecommender.jsx` | `POST /recommend` |
| **WhatsApp** | User sends "recommend", "योजना", "திட்டம்" etc. in any of 10 languages | Internal `whatsapp_recommend_state` state machine |
| **Voice Call** | User says "recommend" or language equivalent | `/voice-answer` endpoint, TwiML response |

---

## 3. Feature: Fraud / Scam Detector

### What it does
Checks whether a claim about a government scheme is authentic or a scam. It works by comparing the claim against official government data stored in the RAG database.

### Core Logic

**File: `backend/scheme_recommender.py` → `verify_scheme_message()`**

The logic runs in 3 layers:

1. **Scam Signature Detection** — Immediately flags messages containing red flags like:
   - Requests for OTP / Aadhar / personal money
   - "Free" money beyond official amounts
   - WhatsApp chain-forward patterns

2. **RAG Fact-Check** — Searches the official PDF database for facts related to the claim and uses GPT-4o to reason about it:
   ```
   "Is the claim that PM-KISAN gives ₹50,000/year consistent with official documents?"
   → No. Official amount is ₹6,000/yr.
   ```

3. **LLM Reasoning** — GPT-4o returns a structured JSON response:
   ```json
   { "verdict": "Fake", "confidence": 0.95, "reasoning": "...", "official_details": "..." }
   ```

### How it's connected to each platform

| Platform | Trigger | Behaviour |
|---|---|---|
| **Website** | Text typed or PDF uploaded in Scam Detector tab | `POST /verify` → returns verdict card |
| **WhatsApp (text)** | Any message containing scam indicators | Auto-verified when text is processed |
| **WhatsApp (image)** | User sends an image/screenshot | GPT-4o Vision extracts text via OCR → then verified |
| **WhatsApp (PDF)** | User sends a PDF document | PDF text extracted → **verified BEFORE adding to RAG database** |
| **Voice Call** | User describes a suspicious scheme | `/voice-answer` endpoint runs `verify_scheme_message` on transcribed text |

### PDF Verification Gate (Critical Security Feature)
When a PDF is sent on WhatsApp or uploaded on the website:
```
PDF received → Parse text → verify_scheme_message() →
  ├── Fake/Suspicious → DELETE the file from disk ❌ (prevents data poisoning)
  └── Authentic       → Keep the file + re-index RAG ✅
```

---

## 4. Feature: Scam Detector V2 — Web Enhancements

### 4.1 PDF Document Upload

**Files changed:** `frontend/src/components/ScamDetector.jsx`, `backend/main.py`

**How it works:**
- A Drag & Drop zone is shown when no text is typed
- The file is sent to `/verify` as multipart form data: `formData.append('file', file)`
- The backend uses `PyPDFLoader` to read the PDF text, then passes it to `verify_scheme_message()`
- If **Authentic** → file is kept in `/data` and RAG re-indexed
- If **Fake/Suspicious** → file is deleted from disk immediately

```python
# backend/main.py — /verify endpoint
if file and file.filename.endswith(".pdf"):
    loader = PyPDFLoader(file_path)
    docs = loader.load()
    content_to_verify = " ".join([d.page_content for d in docs])[:4000]
```

### 4.2 Voice Mic Dictation

**File changed:** `frontend/src/components/ScamDetector.jsx`

**How it works:**
- A microphone button is embedded inside the text area (bottom-right corner)
- Uses the browser's native `webkitSpeechRecognition` / `SpeechRecognition` API
- Language is mapped from UI selection to BCP-47 format:
  ```js
  const langMap = { Hindi: 'hi-IN', Tamil: 'ta-IN', Punjabi: 'pa-IN', ... }
  recognition.lang = langMap[language] || 'en-IN'
  ```
- Interim results append to the text field in real-time
- Works in all 10 languages — the user just speaks and the text fills automatically

### 4.3 Text-to-Speech (Listen) Button

**File changed:** `frontend/src/components/ScamDetector.jsx`

**How it works:**
- A `Volume2` icon button appears in the top-right corner of the verdict card
- Clicking it calls `window.speechSynthesis.speak(utterance)` with the verdict + reasoning
- The `utterance.lang` is set to the current UI language's BCP-47 code:
  ```js
  utterance.lang = getLanguageCode(language) // e.g. 'ml-IN' for Malayalam
  ```
- Clicking again stops the playback (calls `speechSynthesis.cancel()`)

### 4.4 Full 10-Language Translations

**File changed:** `frontend/src/lib/translations.js`

All new UI keys (uploadPdf, micStart, micStop, listen, readingPdf, clearBtn, verifyBtn) are now translated across all 10 languages:
`English, Hindi, Tamil, Telugu, Bengali, Marathi, Kannada, Gujarati, Punjabi, Malayalam`

The translation structure ensures that if any key is missing, the component falls back to English:
```js
const t = TRANSLATIONS[language]?.scamDetector || TRANSLATIONS.English.scamDetector
```

---

## 5. Fix: Regional Language Rendering (? marks)

### Root Cause
The `Inter` typeface (primary UI font) loaded from Google Fonts **does not support Indic scripts**. When the browser encounters a Gujarati, Punjabi (Gurmukhi), or Malayalam character that Inter can't render, it shows `?` (replacement character).

### Fix Applied

**File: `frontend/src/index.css`**
Added Google Fonts imports for all 8 Indic Noto Sans families:
```css
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;500;600;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Gujarati:wght@400;500;600;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Gurmukhi:wght@400;500;600;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Malayalam:wght@400;500;600;700&display=swap');
/* + Tamil, Telugu, Bengali, Kannada */
```

**File: `frontend/tailwind.config.js`**
Updated the `font-sans` stack to use Noto Sans Indic fonts as automatic fallbacks:
```js
sans: ['Inter', 'Noto Sans Devanagari', 'Noto Sans Gujarati', 'Noto Sans Gurmukhi', 'Noto Sans Malayalam', ... , 'sans-serif']
```

**How this fixes the problem:**
The browser reads fonts left-to-right in the stack. For any character that Inter (Latin) cannot render, the browser automatically falls back to `Noto Sans Devanagari` (Marathi/Hindi), then `Noto Sans Gujarati`, then `Noto Sans Gurmukhi` (Punjabi), etc. The fonts themselves are loaded lazily — they only download the subset your script actually uses.

---

## 6. Platform Status Checklist

### Website (http://localhost:5173)
- [x] Chat interface — RAG-powered chatbot in 10 languages
- [x] Find My Schemes wizard — 4 steps, results in any language
- [x] Scheme cards with TTS "Listen" button
- [x] Scam Detector with text input
- [x] Scam Detector — PDF upload + verification gate
- [x] Scam Detector — Voice mic dictation
- [x] Scam Detector — Listen (TTS) for verdict
- [x] 10-language support across all features
- [x] Indic script fonts (Gujarati, Punjabi, Malayalam — no more ? marks)

### WhatsApp Bot (via Twilio webhook)
- [x] RAG-powered chat responses (any text)
- [x] Image/screenshot handling (OCR via GPT-4o Vision)
- [x] PDF receiving — verified before adding to RAG
- [x] Scheme recommendation flow (state machine, 4 questions)
- [x] Scam detection on incoming messages
- [x] Auto language detection from message language
- [x] 10-language responses

### Voice Call API (via Twilio TwiML)
- [x] Welcome greeting + main menu
- [x] RAG-powered answer engine
- [x] Scheme recommendation by voice
- [x] Language-appropriate Polly voices
- [x] Scam detection on transcribed voice input
- [x] WhatsApp follow-up message after call

---

## 7. Files Changed Summary

### Backend (`backend/`)

| File | Change |
|---|---|
| `main.py` | Added `/verify` endpoint with PDF support, WhatsApp PDF gate, image OCR, voice scam detection |
| `scheme_recommender.py` | Added `verify_scheme_message()` function with 3-layer fact-checking engine |

### Frontend (`frontend/src/`)

| File | Change |
|---|---|
| `components/ScamDetector.jsx` | Added PDF upload, Mic recording, TTS Listen button |
| `components/SchemeRecommender.jsx` | 4-step wizard UI for scheme profiling |
| `components/SchemeCard.jsx` | Scheme result card with TTS |
| `components/ChatInterface.jsx` | "Find my schemes" shortcut, API endpoint fix |
| `App.jsx` | Added ScamDetector + SchemeRecommender navigation |
| `lib/translations.js` | Full 10-language map including all V2 scam detector keys |
| `index.css` | Added Noto Sans Indic font imports for rendering fix |
| `tailwind.config.js` | Updated `font-sans` stack with Noto Sans fallbacks |
