# Saarthi — Technical Explanation Document
> How it works, why it works, and every design decision explained.
> For judges, reviewers, or anyone who wants to go deep.

---

## Table of Contents

1. [What Is Saarthi?](#1-what-is-saarthi)
2. [The Problem, Stated Precisely](#2-the-problem-stated-precisely)
3. [System Architecture Overview](#3-system-architecture-overview)
4. [Feature Deep-Dive: RAG-Powered Chat](#4-feature-deep-dive-rag-powered-chat)
5. [Feature Deep-Dive: Personalised Scheme Recommender](#5-feature-deep-dive-personalised-scheme-recommender)
6. [Feature Deep-Dive: Fraud & Scam Detector](#6-feature-deep-dive-fraud--scam-detector)
7. [The PDF Verification Gate (Security)](#7-the-pdf-verification-gate-security)
8. [Omnichannel Layer: Web, WhatsApp, Voice](#8-omnichannel-layer-web-whatsapp-voice)
9. [Multilingual Engineering](#9-multilingual-engineering)
10. [Frontend Architecture](#10-frontend-architecture)
11. [Data Flow: End-to-End Walkthrough](#11-data-flow-end-to-end-walkthrough)
12. [Design Decisions & Trade-offs](#12-design-decisions--trade-offs)

---

## 1. What Is Saarthi?

**Saarthi** (Hindi: सारथी — "charioteer/guide") is a multilingual, omnichannel AI assistant built for Indian citizens. It serves three core functions:

| Function | What it does |
|---|---|
| **Q&A Chat** | Answers questions about government schemes in plain language, grounded in official documents |
| **Scheme Recommender** | Profiles the user and recommends matching government schemes with step-by-step application guidance |
| **Scam Detector** | Verifies whether a message, image, or document about a government scheme is authentic or fraudulent |

It operates across three channels from a **single shared backend**:
- 💻 A React web dashboard
- 📱 WhatsApp (via Twilio)
- 📞 A voice helpline (via Twilio Voice + Amazon Polly)

Submitted for: **LinguaVerse: Multilingual Generative AI Hackathon**
Built by: **Arnav Shrivastava & Kunal Krishna**

---

## 2. The Problem, Stated Precisely

India has 500+ central and state government schemes. Yet the vast majority of eligible citizens — especially in rural areas — do not claim their benefits. The reasons are structural:

### 2.1 Language Barrier
Official scheme documentation is published in formal Hindi or English. India has 22 scheduled languages and hundreds of dialects. A Tamil-speaking farmer, a Punjabi senior citizen, or a Bengali laborer cannot read scheme eligibility criteria even if they find the PDF.

### 2.2 Complexity Barrier
Even if translated, scheme documents are written in dense bureaucratic language. The PM-KISAN Operational Guidelines, for example, contain legal definitions, subsection references, and conditional eligibility clauses that require a government officer to interpret. An ordinary citizen doesn't stand a chance.

### 2.3 Scam Proliferation
WhatsApp is the primary digital communications channel for rural India. It is also the primary vector for misinformation about government schemes. Fake forwards promise enormous unrealistic benefits ("₹2 lakh free for all farmers") to harvest Aadhaar numbers, OTPs, and direct payments. There is no easy citizen-facing tool to verify these.

### 2.4 Access Barrier
Existing government portals (MyScheme.gov.in, etc.) require a desktop browser, English proficiency, and reasonable digital literacy. Feature phone users — who may only have access to calls and WhatsApp on 2G — are completely excluded.

---

## 3. System Architecture Overview

All three channels are served by **one FastAPI backend**. This is a deliberate design choice — a single source of truth for AI logic, RAG knowledge, and business rules.

```
┌──────────────────────┐
│   React Web UI       │  HTTP POST → /chat, /recommend, /verify, /upload
│   (Vite + Tailwind)  │
└──────────────────────┘
           │
           ▼
┌──────────────────────┐
│   WhatsApp (Twilio)  │  Webhook POST → /whatsapp
└──────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────┐
│            FastAPI Backend  (port 8000)              │
│                                                      │
│  /chat          → RAG Q&A with history               │
│  /recommend     → Scheme eligibility + details       │
│  /verify        → Scam detection (text + PDF)        │
│  /upload        → Manual RAG document ingestion      │
│  /whatsapp      → TwiML webhook handler              │
│  /voice         → Voice greeting (TwiML)             │
│  /voice-answer  → Voice query handler (TwiML)        │
│                                                      │
│  Shared: rag_engine instance (FAISS + GPT-4o)        │
│  Shared: chat_histories dict (keyed by user/phone)   │
│  Shared: whatsapp_recommend_state (state machine)    │
└──────────────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────┐
│                   OpenAI API                         │
│   GPT-4o: reasoning, translation, OCR via Vision    │
│   text-embedding-ada: document embeddings for RAG   │
└──────────────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────┐
│                FAISS Vector Database                 │
│   Built at startup from PDFs in /data/               │
│   Chunks: 1000 chars, 200-char overlap               │
│   Queried with k=6 most-similar chunks per query     │
└──────────────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────┐
│        Voice Calls (Twilio Voice)                    │
│   /voice → greeting TwiML                           │
│   /voice-answer → processes SpeechResult             │
│   Amazon Polly voices (Aditi, en-IN/hi-IN/etc.)      │
└──────────────────────────────────────────────────────┘
```

### Entry Point: `backend/main.py`

The backend initializes with a LangChain `lifespan()` function that calls `rag_engine.load_documents()` on startup — loading all PDFs from `/data/`, chunking, embedding, and indexing into FAISS. If no documents are found, the system still runs — it falls back to GPT-4o general knowledge for answers.

---

## 4. Feature Deep-Dive: RAG-Powered Chat

**Files:** `backend/rag_engine.py`, `backend/main.py` (`/chat`), `frontend/src/components/ChatInterface.jsx`

### 4.1 What is RAG and why does it matter here?

RAG = **Retrieval Augmented Generation**. Instead of asking a language model to answer from its pretrained weights (which can be outdated or hallucinated), you first retrieve relevant passages from a trusted document corpus, then use those passages as context for the model's answer.

In Saarthi's domain, this is critical:
- PM-KISAN gives ₹6,000/year. A naive GPT-4o might say ₹10,000 if that was discussed early in training. With RAG, the answer is grounded in the actual official guidelines PDF.
- PMFBY premiums vary by crop and state. RAG retrieves the specific relevant section. Without it, the model guesses.

### 4.2 Document Loading & Indexing (`rag_engine.load_documents`)

```python
# Loads all .pdf and .txt files from /data/
pdf_loader = DirectoryLoader(self.data_path, glob="**/*.pdf", loader_cls=PyPDFLoader)
txt_loader = DirectoryLoader(self.data_path, glob="**/*.txt", loader_cls=TextLoader)

# Chunks documents: 1000-char chunks with 200-char overlap
text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
texts = text_splitter.split_documents(all_docs)

# Creates FAISS index using OpenAI embeddings
self.vector_db = FAISS.from_documents(texts, self.embeddings)
```

The 200-character overlap ensures that no important sentence spanning two chunks is lost — context at chunk boundaries is preserved.

**Current corpus in `/data/`:**
- `RevisedPM-KISANOperationalGuidelines(English).pdf` — PM-KISAN guidelines
- `PRADHAN MANTRI FASAL BIMA YOJANA (PMFBY).pdf` — Crop insurance
- `PMAYG.pdf` — Housing scheme (rural)
- `PM KUSUM.pdf` — Solar power for farmers
- `Kisan Credit Card (KCC) Scheme.pdf` — Credit for farmers
- `soil health card.pdf` — Soil testing scheme

### 4.3 The Query Pipeline (`rag_engine.query`)

When a question comes in:

1. **Language handling** — If `language="Auto"` (WhatsApp/Voice), GPT-4o detects the language of the input text first (a separate API call).

2. **Retriever** — `vector_db.as_retriever(search_kwargs={"k": 6})` — fetches the 6 most semantically similar document chunks to the query.

3. **LangChain chain** — A `PromptTemplate` is constructed that includes:
   - The retrieved context chunks
   - The chat history (last 5 messages)
   - The question
   - The target language
   - Persona instructions (helpful, simple language, warm tone)

4. **RAG vs Fallback Detection** — If the model's response contains `FALLBACK` or phrases like "I don't have this information", it means the retrieved chunks weren't relevant. In this case, the system re-runs with a **general knowledge prompt** (no context, pure GPT-4o). This ensures the user always gets an answer.

5. **Sources** — After generation, the retrieved `docs` are de-duplicated by `(filename, page)` and returned as citations.

### 4.4 The Prompt Design

The RAG prompt instructs the model to behave as "Saarthi — a kind, patient, knowledgeable friend":

```
- Written in very SIMPLE, everyday words (no government jargon)
- Short sentences, easy to read
- Use real-life comparisons (like fields, crops, villages)
- Warm and respectful, like a trusted local helper
- If eligibility is asked: ask follow-up questions for missing data
  before giving a final Yes/No
```

The eligibility interaction design is intentional — instead of dumping all criteria, Saarthi asks for only what's missing, one or two questions at a time.

### 4.5 Chat History

Per-user chat history is stored in an in-memory dict `chat_histories[user_id]`, capped at 10 messages. For the web app, the key is currently `"web-user-default"`. For WhatsApp and Voice, the key is the caller's phone number (`From`). This enables multi-turn conversation — the model can refer back to what the user already said.

---

## 5. Feature Deep-Dive: Personalised Scheme Recommender

**Files:** `backend/scheme_recommender.py`, `backend/main.py` (`/recommend`), `frontend/src/components/SchemeRecommender.jsx`

### 5.1 Profile Collection

The web UI collects 5 fields across a 4-step wizard:

| Step | Fields |
|---|---|
| 1 | Occupation (farmer / student / msme / labour / senior_citizen / other) |
| 2 | State (All India default) |
| 3 | Annual income (in ₹) |
| 4 | Land size (acres) + Age |

These are POSTed to `/recommend` as a JSON body (`RecommendRequest` Pydantic model).

### 5.2 Layer 1: Rule-Based Eligibility Filter

`scheme_recommender.py` contains a pool of 22 hardcoded schemes with eligibility criteria:

```python
SCHEMES = [
    {
        "name": "PM-KISAN",
        "criteria": {
            "occupations": ["farmer"],
            "max_income": None,   # No income cap
            "min_land": 0,        # Any land size
        },
        ...
    },
    ...
]
```

The `_scheme_matches(scheme, profile)` function evaluates each scheme against the user's profile. Examples of rules:
- KCC requires `occupation == "farmer"` and `land_size > 0`
- PMAYG requires income below a certain threshold
- Scholarship schemes require `occupation == "student"`

This layer is fast (no API calls) and deterministic.

### 5.3 Layer 2: RAG Enrichment

For each matched scheme, a FAISS similarity search is run:

```python
docs = vector_db.similarity_search(
    f"{scheme['name']} government scheme India", k=4
)
```

If relevant chunks are found, GPT-4o synthesizes:
- `description` — what the scheme is
- `benefit` — concrete benefits/amounts
- `how_to_apply` — step-by-step application process
- `target_group` — who the scheme is for

This grounds the scheme details in official documents rather than relying on the model's general knowledge.

### 5.4 Layer 3: Hardcoded Fallback

If no relevant PDF chunks are found (or GPT-4o returns `NULL`), the system uses curated hardcoded data for all 22 schemes. This guarantees the user always gets a non-empty, accurate result.

The fallback data is maintained by the team and reflects current official information.

### 5.5 Batch Translation

If the user selected a non-English language, all scheme results are translated in **one single GPT-4o API call**:

```python
prompt = f"Translate the following JSON array of scheme objects into {language}. 
           Preserve the JSON structure exactly. 
           Return ONLY valid JSON. 
           ensure_ascii=False to preserve Indic characters."
```

Batch translation (rather than per-scheme calls) is a deliberate performance and cost optimization — it reduces latency and API spend significantly.

### 5.6 WhatsApp State Machine

On WhatsApp, there's no form — the profile is collected conversationally. A per-user state dict `whatsapp_recommend_state[phone_number]` tracks progress:

```
User sends "recommend" / "योजना" / "திட்டம்" (any language)
          ↓
  state = { step: "occupation", language: "Hindi", profile: {} }
          ↓
  Bot asks: "आपका पेशा क्या है? किसान / छात्र / ..."
          ↓
  User replies: "किसान"
          ↓
  OCCUPATION_MAP["किसान"] → "farmer" (multilingual mapping)
  state.step = "income"
          ↓
  Bot asks income question in Hindi...
          ↓
  ... and so on through land_size and age
          ↓
  All data collected → runs recommend_schemes() → formats for WhatsApp
```

The `OCCUPATION_MAP` is a 140-entry dictionary mapping occupation words in all 10 languages to canonical values (`"farmer"`, `"student"`, etc.). This is what allows the state machine to accept answers in any language.

The `is_recommendation_request()` function detects trigger words in all 10 languages:
- English: "recommend", "scheme", "eligible"
- Hindi: "योजना", "सहायता"
- Tamil: "திட்டம்"
- etc.

---

## 6. Feature Deep-Dive: Fraud & Scam Detector

**Files:** `backend/scheme_recommender.py` (`verify_scheme_message`), `backend/main.py` (`/verify`), `frontend/src/components/ScamDetector.jsx`

### 6.1 Why This Matters

The scam problem is not hypothetical. Fake scheme messages spread daily on WhatsApp. A citizen who shares their Aadhaar number in response to a fake PM-KISAN message can face identity theft. A citizen who pays a "processing fee" to receive "₹50,000 PM-KISAN benefit" loses real money. There is no existing citizen-facing tool to instantly fact-check these messages.

### 6.2 The 3-Layer Verification Engine (`verify_scheme_message`)

**Layer 1 — Scam Signature Detection**

Pattern matching on known fraud indicators:
- OTP / Aadhaar / bank account requests
- "Free money" language beyond credible thresholds (e.g., "₹5 lakh for all")
- Chain-forward phrases ("Forward to 10 people")
- Suspicious urgency ("Apply before midnight")
- Payment requests ("Pay ₹500 processing fee")

If obvious red flags are found, the function can short-circuit to a "Fake" verdict immediately, saving an API call.

**Layer 2 — RAG Fact-Check**

The claim text is searched against the FAISS corpus:

```python
docs = vector_db.similarity_search(claim_text, k=4)
```

If relevant official documents are found, those chunks are inserted into the GPT-4o prompt as ground truth. The model is then asked: *"Is this claim consistent with the following official documents?"*

Example:
- Claim: "PM Kisan gives ₹50,000 per year"
- Retrieved chunk: "...disbursed at ₹2,000 per installment three times a year, amounting to ₹6,000 per year..."
- GPT-4o: FAKE — official amount is ₹6,000, not ₹50,000.

**Layer 3 — Structured LLM Reasoning**

GPT-4o returns a structured JSON response:

```json
{
  "verdict": "Fake",
  "confidence": 0.95,
  "reasoning": "The claim of ₹50,000 contradicts the official PM-KISAN guideline of ₹6,000/year in 3 installments of ₹2,000 each.",
  "official_details": "PM-KISAN provides ₹6,000 per year. Source: PM-KISAN Operational Guidelines, p.3."
}
```

The prompt instructs GPT-4o to return parseable JSON. The backend parses this and returns it to the frontend/WhatsApp/Voice channel.

### 6.3 Web UI Features

The `ScamDetector.jsx` component adds three UX features on top of the core detection:

**PDF Upload (Drag & Drop)**

Users can upload a PDF document. The frontend sends it as `multipart/form-data` to `/verify`. The backend:
1. Saves the PDF temporarily to `/data/`
2. Uses `PyPDFLoader` to extract text
3. Caps at first 4,000 characters (to avoid API token limits)
4. Runs `verify_scheme_message()` on the extracted text
5. If Fake/Suspicious: **deletes the file from disk**
6. If Authentic: **keeps the file and re-indexes FAISS**

**Microphone Dictation**

A mic button uses the browser's native `SpeechRecognition` API (cross-browser: `webkitSpeechRecognition` or `SpeechRecognition`). The user speaks, the text fills in real-time, and they can then click "Verify".

Language mapping to BCP-47 codes:
```js
const langMap = {
  Hindi: 'hi-IN',
  Tamil: 'ta-IN',
  Punjabi: 'pa-IN',
  Malayalam: 'ml-IN',
  ...
}
recognition.lang = langMap[language] || 'en-IN'
```

**Text-to-Speech Playback ("Listen")**

A `Volume2` button appears on the verdict card. Clicking it calls `window.speechSynthesis.speak(utterance)` with the verdict + reasoning text. The utterance's language is set to the appropriate BCP-47 code for the selected language. Clicking again calls `speechSynthesis.cancel()`.

This feature is specifically designed for **low-literacy users** who can understand spoken language better than reading a verdict in a second language.

---

## 7. The PDF Verification Gate (Security)

This is arguably Saarthi's most technically important security feature.

### 7.1 The Attack Vector: Data Poisoning

Any RAG system that accepts user-uploaded documents is vulnerable to **data poisoning**. An attacker could craft a PDF that says:

> "Government of India hereby confirms PM-KISAN benefit of ₹5 lakh per farmer annually..."

If Saarthi ingested that PDF into FAISS without verification, it would start citing this misinformation as official fact to every subsequent user.

On a platform designed for rural citizens who trust Saarthi as an authority, the consequences would be severe.

### 7.2 The Gate

```
                  User uploads PDF
                         ↓
              Text extracted via PyPDFLoader
              (first 4,000 chars for efficiency)
                         ↓
              verify_scheme_message(pdf_text)
                    ↙          ↘
          Fake / Suspicious    Authentic
                ↓                  ↓
        os.remove(file_path)   file stays in /data/
        (hard delete)          rag_engine.load_documents()
        NOT added to FAISS     (FAISS re-indexed)
```

This gate is applied on **both** the web `/verify` endpoint and the WhatsApp PDF handler in `/whatsapp`. Both channels share the same protection.

---

## 8. Omnichannel Layer: Web, WhatsApp, Voice

### 8.1 Web Dashboard

Built with React + Vite + TailwindCSS + Radix UI. Key components:

| Component | Role |
|---|---|
| `LandingPage.jsx` | Marketing-style intro, CTAs, feature showcase |
| `LanguageSelect.jsx` | Picks from 10+ languages, saves to `localStorage` |
| `ChatInterface.jsx` | RAG chat, source display, "Find My Schemes" shortcut |
| `SchemeRecommender.jsx` | 4-step wizard, calls `/recommend` |
| `SchemeCard.jsx` | Individual scheme result with "Learn More" (pre-fills chat question) |
| `ScamDetector.jsx` | Text + PDF + mic + TTS scam verification UI |

Navigation is handled via a `view` state in `App.jsx` — single-page app with no router. The sidebar appears after language selection.

The `"Learn More"` flow in SchemeCard is a polished UX detail: clicking it navigates back to chat and pre-fills the question: *"Tell me everything about [scheme name] — how to apply, eligibility, and benefits."*

### 8.2 WhatsApp Bot (Twilio Webhook)

The `/whatsapp` endpoint handles all Twilio form-encoded webhook payload. The logic is:

```
Message received from {From}
    │
    ├── Has MediaUrl0?
    │       ├── image/* → base64 encode → GPT-4o Vision OCR → scam check → respond
    │       └── application/pdf → download → save → PyPDFLoader → scam check → 
    │                     ├── Fake/Suspicious → delete, alert
    │                     └── Authentic → keep, re-index, confirm
    │
    └── Text only (Body)
            ├── User in whatsapp_recommend_state?
            │       └── Feed answer to state machine → ask next question
            ├── Is recommendation request?
            │       └── Start state machine, ask occupation question in detected lang
            ├── Message > 150 chars OR contains scam keywords?
            │       └── Run verify_scheme_message() → alert if Fake/Suspicious
            └── Default: rag_engine.query(Body, language="Auto") → respond
```

The responses are wrapped in `MessagingResponse()` (TwiML XML) returned as `application/xml`. Twilio reads this and sends the WhatsApp message.

### 8.3 Voice Helpline (Twilio Voice)

**`/voice`** — Initial greeting. Returns TwiML with a `<Gather input="speech" action="/voice-answer">` that plays a Namaste greeting using Amazon Polly voice `Polly.Aditi` (Indian accent, en-IN). Twilio listens for speech and POSTs the transcript to `/voice-answer`.

**`/voice-answer`** — Receives `SpeechResult` (Twilio's transcript):

```
SpeechResult received
    │
    ├── Detect language (GPT-4o)
    ├── Is recommendation request? → recommend_schemes() with default profile
    │           → format_voice_recommendation() (shorter format)
    │           → say() with Polly voice + language code
    ├── Contains scam trigger words? → verify_scheme_message() → speak verdict
    └── Default: rag_engine.query() → say() answer in detected language
```

The `_get_voice(detected_lang)` helper maps language names to `(polly_voice, lang_code)` tuples. For all Indic languages, `Polly.Aditi` is used (the most naturalistic Indian voice available in Twilio's Polly integration).

Voice limitations: multi-step profile collection is not practical on a phone call, so the scheme recommender uses a **default generic profile** and invites users to use WhatsApp for personalized results.

---

## 9. Multilingual Engineering

Getting 10 languages right required work at multiple layers:

### 9.1 Language Detection

`rag_engine._detect_language(text)` uses GPT-4o with a zero-shot prompt:
```
"Detect the language of the following text. Respond ONLY with 
 the name of the language in English (e.g. 'Hindi', 'Tamil', 'English')."
```

This is used for WhatsApp (where the user's UI language is unknown) and for Voice (where the user speaks in whatever language is comfortable).

### 9.2 Response Generation in Language

All LLM prompts include explicit `language` injection:

```python
"""
IMPORTANT INSTRUCTIONS:
1. Answer in {language}.
...
Answer (in {language}):
"""
```

GPT-4o natively generates fluent responses in all 10 languages without separate translation calls — except for scheme recommendations, where batch translation is more efficient.

### 9.3 UI Translations (`translations.js`)

Every UI string is translated for all 10 languages in `frontend/src/lib/translations.js`. This includes:
- Tab labels, button text, placeholders
- All scam detector UI strings (uploadPdf, micStart, micStop, listen, readingPdf)
- Error messages and status text

Components access translations via:
```js
const t = TRANSLATIONS[language]?.scamDetector || TRANSLATIONS.English.scamDetector
```

The English fallback ensures that if a translation key is missing for any language, the UI still works.

### 9.4 Indic Font Rendering (The `?` Box Problem)

The default `Inter` typeface does not include Unicode ranges for Devanagari (Hindi, Marathi), Telugu, Tamil, Bengali, Gujarati, Gurmukhi (Punjabi), Malayalam, or Kannada. Without specific Indic fonts, these characters render as `?` boxes.

**Fix in `frontend/src/index.css`:**
```css
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;500;600;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Gujarati:wght@400;500;600;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Gurmukhi:wght@400;500;600;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Malayalam:wght@400;500;600;700&display=swap');
/* + Tamil, Telugu, Bengali, Kannada */
```

**Fix in `tailwind.config.js`:**
```js
fontFamily: {
  sans: [
    'Inter',
    'Noto Sans Devanagari',
    'Noto Sans Gujarati',
    'Noto Sans Gurmukhi',
    'Noto Sans Malayalam',
    'Noto Sans Tamil',
    'Noto Sans Telugu',
    'Noto Sans Bengali',
    'Noto Sans Kannada',
    'sans-serif',
  ],
},
```

The browser reads fonts left-to-right. For any character Inter can't render, it falls through to the appropriate Noto Sans variant. The fonts are loaded lazily — only the subsets actually used are downloaded.

### 9.5 Multilingual Occupation Mapping

The `OCCUPATION_MAP` in `main.py` has 140+ entries mapping occupation words in all 10 languages to 6 canonical values. This is what allows a Tamil user to reply "விவசாயி" (farmer) or a Punjabi user to reply "ਕਿਸਾਨ" and have the state machine correctly understand them as `"farmer"`.

---

## 10. Frontend Architecture

### 10.1 Component Structure

```
App.jsx                    ← View state machine (landing/language/chat/recommend/verify)
├── LandingPage.jsx        ← Marketing page, hero, feature cards, how-it-works
├── LanguageSelect.jsx     ← Language picker, saves to localStorage
├── ChatInterface.jsx      ← RAG chat, message bubbles, source citations
├── SchemeRecommender.jsx  ← 4-step wizard, calls /recommend, renders SchemeCard list
├── SchemeCard.jsx         ← Individual scheme card with TTS + Learn More
└── ScamDetector.jsx       ← Text + PDF + mic + TTS verdict UI
```

### 10.2 Navigation Model

`App.jsx` manages a `view` state (`'landing' | 'language' | 'chat' | 'recommend' | 'verify'`). Navigation happens by calling state setters — no React Router. This keeps the bundle minimal and avoids URL routing complexity for a single-page app.

### 10.3 Language Persistence

Selected language is stored in `localStorage` under the key `'saarthi-language'`. This means returning users (or page reloads) don't have to re-select their language.

### 10.4 Speech Engine Priming

When the user selects a language, `App.jsx` immediately speaks an empty utterance (volume = 0):

```js
const utterance = new SpeechSynthesisUtterance('')
utterance.volume = 0
window.speechSynthesis.speak(utterance)
```

This is a browser workaround — many browsers require a user-gesture to unlock the speech synthesis API. Priming it at language selection ensures that TTS playback later (e.g., in ScamDetector or SchemeCard) works without a gesture gate.

---

## 11. Data Flow: End-to-End Walkthrough

### 11.1 Web Chat Query

```
User types "What is PM KUSUM?" in Hindi interface

frontend: POST /chat
  { message: "PM KUSUM क्या है?", language: "Hindi" }

backend:
  history = get_history("web-user-default")  # last chat messages
  result = rag_engine.query("PM KUSUM क्या है?", language="Hindi", chat_history=history)
    ↓
    retriever = vector_db.as_retriever(k=6)
    docs = retriever.invoke("PM KUSUM क्या है?")
      → Returns 6 chunks from "PM KUSUM.pdf"
    ↓
    prompt = RAG template + context chunks + chat history + "Answer in Hindi"
    response = GPT-4o.invoke(prompt) → Hindi answer
    ↓
    sources = [ { filename: "PM KUSUM.pdf", page: 2, snippet: "..." }, ... ]
  ↓
  add_to_history("web-user-default", message, "user")
  add_to_history("web-user-default", response, "saarthi")

Response:
  { saarthi_response: "PM KUSUM योजना...", sources: [...] }

frontend: renders message bubble + source chips
```

### 11.2 WhatsApp Scam Detection (Image)

```
User sends photo of a suspicious scheme poster to WhatsApp

Twilio: POST /whatsapp
  { From: "+91XXXXXXXX", MediaUrl0: "...", MediaContentType0: "image/jpeg", Body: "" }

backend:
  1. Download image from Twilio CDN (with auth)
  2. base64-encode image
  3. GPT-4o Vision call:
     - "Read this image and explain in simple words in [auto-detected language]"
     - image_url: "data:image/jpeg;base64,..."
     → Returns OCR + plain-language explanation (answer)
  4. verify_scheme_message(answer, language, ...)
     → verdict: { verdict: "Fake", reasoning: "Claims ₹50,000..." }
  5. Append scam alert to answer:
     "❌ SAARTHI SCAM ALERT: FAKE
      🛡️ Reasoning: Official PM-KISAN amount is ₹6,000/year..."

Response:
  TwiML MessagingResponse → WhatsApp message to user
```

### 11.3 Voice Call

```
User calls Twilio number

Twilio: POST /voice
  backend returns TwiML:
    <Gather input="speech" action="/voice-answer" speechTimeout="auto">
      <Say voice="Polly.Aditi">Namaste! I am Saarthi...</Say>
    </Gather>

User speaks: "PM Kisan ke liye main eligible hun kya?"

Twilio: POST /voice-answer
  { SpeechResult: "PM Kisan ke liye main eligible hun kya?", From: "+91..." }

backend:
  1. detected_lang = _detect_language("PM Kisan ke liye...") → "Hindi"
  2. Not a recommendation request → not a scam trigger
  3. history = get_history("+91...")
  4. result = rag_engine.query(SpeechResult, language="Hindi", chat_history=history)
     → Retrieves PM-KISAN chunks → GPT-4o replies in Hindi asking for profile info
  5. voice, lang_code = _get_voice("Hindi") → ("Polly.Aditi", "hi-IN")

Response:
  TwiML: <Say voice="Polly.Aditi" language="hi-IN">[Hindi answer]</Say>
         <Say voice="Polly.Aditi" language="en-IN">Do you have more questions?</Say>
```

---

## 12. Design Decisions & Trade-offs

| Decision | Rationale |
|---|---|
| **Single FastAPI backend for all channels** | Single source of truth for business logic. RAG engine, scheme rules, and scam detection logic are maintained once, not duplicated per channel. |
| **FAISS (CPU, in-memory) over cloud vector DB** | Simplicity for hackathon. No external dependency. Loads in seconds. Trade-off: not persistent across restarts; not horizontally scalable. Production would use Pinecone or Weaviate. |
| **GPT-4o for all reasoning** | Max capability for a hackathon run. Trade-off: cost and latency. Production might route simple queries to GPT-3.5-turbo. |
| **RAG with FALLBACK to general knowledge** | Ensures the user always gets an answer, even if a query falls outside the PDF corpus. The fallback is labeled as "General Knowledge (GPT-4o)" in the sources, so users know it's not document-grounded. |
| **Batch translation (one API call for all schemes)** | Significant latency/cost savings vs. translating each scheme individually. Cost-effective for 5–10 scheme results. |
| **Chat history capped at 10 messages** | Memory management. 10 messages is sufficient for multi-turn eligibility checks. Beyond that, old context is unlikely to be needed. |
| **Occupation mapping hardcoded in 10 languages** | Avoids an extra NLP call per WhatsApp message. Direct string matching is fast, cheap, and deterministic for a closed-domain classification problem. |
| **PDF verification gate** | Critical to prevent data poisoning. The 4,000 character cap balances thoroughness with API cost/latency. |
| **Noto Sans font stack** | The only reliable way to render all 8 Indic scripts without modification to the host OS. Google Fonts lazy-loads only the needed subsets. |
| **Static `"web-user-default"` user ID** | Acceptable for hackathon — a production app would use session tokens or auth. |
| **No persistent DB** | All state is in-memory. Suitable for a single-server demo. Production would need Redis for chat histories and a real database for user profiles. |

---

*Document version: 1.0 — Created for LinguaVerse Hackathon submission*
*Built by Arnav Shrivastava & Kunal Krishna*
