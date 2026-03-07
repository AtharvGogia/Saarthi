# Saarthi: Omnichannel AI Guide for Citizens

**Saarthi** is a multilingual, omnichannel AI assistant designed to bridge the digital divide for citizens in India, especially those in rural areas. It explains complex government schemes, legal documents, and policy papers in simple language, recommends eligible schemes based on user profiles, and detects scams across text, images, and PDFs.

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Core Capabilities](#core-capabilities)
   - [Web Dashboard](#web-dashboard)
   - [WhatsApp Bot](#whatsapp-bot)
   - [Voice Helpline](#voice-helpline)
3. [Key Features](#key-features)
   - [RAG-Powered Question Answering](#rag-powered-question-answering)
   - [Personalised Scheme Recommender](#personalised-scheme-recommender)
   - [Fraud / Scam Detector](#fraud--scam-detector)
   - [Dynamic Knowledge Base from PDFs & Images](#dynamic-knowledge-base-from-pdfs--images)
4. [Architecture](#architecture)
   - [High-Level Diagram](#high-level-diagram)
   - [Backend (FastAPI)](#backend-fastapi)
   - [RAG Engine](#rag-engine)
   - [Scheme Recommender Logic](#scheme-recommender-logic)
   - [Scam Detector Pipeline](#scam-detector-pipeline)
   - [Frontend (React + Vite + Tailwind)](#frontend-react--vite--tailwind)
5. [Tech Stack](#tech-stack)
6. [Repository Structure](#repository-structure)
7. [Setup & Installation](#setup--installation)
   - [Prerequisites](#prerequisites)
   - [Backend Setup](#backend-setup)
   - [Frontend Setup](#frontend-setup)
   - [Running Everything Together](#running-everything-together)
8. [Configuration & Environment Variables](#configuration--environment-variables)
9. [Using the System](#using-the-system)
   - [Using the Web Dashboard](#using-the-web-dashboard)
   - [Configuring the WhatsApp Bot (Twilio)](#configuring-the-whatsapp-bot-twilio)
   - [Configuring the Voice Helpline (Twilio Voice)](#configuring-the-voice-helpline-twilio-voice)
10. [Backend API Reference](#backend-api-reference)
11. [Data & RAG Corpus](#data--rag-corpus)
12. [Development Notes](#development-notes)
13. [Limitations & Future Improvements](#limitations--future-improvements)
14. [Credits](#credits)

---

## Project Overview

Many citizens in India struggle to access and understand official government information due to:

- Language barriers (dozens of Indic languages and scripts),
- Low digital literacy,
- Complex legal/policy language,
- Proliferation of fake forwards and scams.

**Saarthi** addresses this by:

- Providing **simple, grounded explanations** of government schemes and documents.
- Recommending **personalised schemes** based on user profiles.
- Detecting and explaining **scams** in text, images, and PDFs.
- Being available across **Web**, **WhatsApp**, and **Voice** channels, powered by a single backend.

---

## Core Capabilities

### Web Dashboard

A modern, responsive React interface (Vite + Tailwind) that offers:

- Multilingual chat interface with a RAG-backed assistant.
- A **4-step “Find My Schemes”** wizard to recommend schemes.
- A **Scam Detector** tab that:
  - Accepts text for verification.
  - Supports **PDF upload**.
  - Supports **mic dictation** (speech-to-text in browser).
  - Reads verdicts aloud via **Text-to-Speech** in the selected language.

Runs locally at: `http://localhost:5173` (by default).

---

### WhatsApp Bot

A Twilio WhatsApp integration that connects citizens via a very familiar channel:

- **Text messages** trigger the RAG chat or scam checks.
- **Images/screenshots**:
  - Sent to OpenAI GPT-4o Vision for OCR + explanation.
  - Automatically run through the scam detection pipeline.
- **PDF documents**:
  - Downloaded from Twilio,
  - Text extracted via `PyPDFLoader`,
  - Verified for scams **before** being added to the knowledge base.

WhatsApp conversations are handled by the `/whatsapp` endpoint in the FastAPI backend.

---

### Voice Helpline

A Twilio Programmable Voice integration that enables phone-based access:

- Callers speak their question in natural language.
- Twilio sends transcripts to the `/voice-answer` endpoint.
- Saarthi:
  - Detects the language,
  - Answers via the RAG engine,
  - Uses a suitable **Polly voice** (via Twilio) for that language where possible.
- Also supports **scheme recommendations** and **scam detection** via voice queries.

The entrypoint for voice is `/voice` (initial greeting) and `/voice-answer` (answering logic).

---

## Key Features

### RAG-Powered Question Answering

**Goal:** Answer citizen questions about government schemes and documents in simple, grounded language.

- **Source-of-truth PDFs** are stored in the `data/` folder.
- On startup, the backend loads these documents via the `rag_engine`:
  - Creates embeddings using **OpenAI embeddings**.
  - Stores them in a **FAISS** vector database.
- Queries are processed via `rag_engine.query()`:
  1. Retrieve the most relevant document chunks.
  2. Construct a prompt for **GPT-4o**, including retrieved context.
  3. Generate a **simple-language answer**, tailored for low-literacy users.
  4. Return a list of document sources (filenames and page numbers) used.

Language can be explicitly specified or auto-detected for WhatsApp and Voice.

---

### Personalised Scheme Recommender

**Goal:** Recommend government schemes that match a user’s profile.

Backend logic lives in `backend/scheme_recommender.py` and is exposed via `/recommend` and integrated into WhatsApp/Voice flows.

**Profile fields collected:**

- Occupation (farmer, student, MSME, labour, senior citizen, other),
- Annual income,
- Land size (acres),
- Age,
- (State is currently a coarse filter, defaulting to “All India”).

**How it works:**

1. **Rule-based eligibility filter**
   - Hard-coded criteria for a pool of schemes (e.g., minimum/maximum income, occupation type, land size).
   - `_scheme_matches()` checks whether a scheme is eligible for a given profile.

2. **RAG enrichment (preferred)**
   - For each matched scheme, the engine queries the vector DB with a description like  
     “<scheme-name> government scheme India”.
   - If relevant PDF chunks are found, GPT-4o synthesizes:
     - `description`,
     - `benefit`,
     - `how_to_apply`,
     - `target_group`.

3. **Hardcoded fallback**
   - If no relevant PDF content is found, Saarthi falls back to curated/hardcoded scheme details to avoid empty results.

4. **Batch translation**
   - If the user’s language is not English, the final scheme list is translated in a **single batch GPT-4o call**.
   - Translation preserves Indic scripts (`ensure_ascii=False`).

**Channels using this feature:**

- **Web**: `SchemeRecommender.jsx` (4-step wizard → `POST /recommend`).
- **WhatsApp**: Step-by-step state machine in `/whatsapp`:
  - Asks occupation → income → land size → age.
- **Voice**: For now, uses a default profile and reads out top schemes, with a prompt to use WhatsApp for detailed recommendations.

---

### Fraud / Scam Detector

**Goal:** Help citizens verify whether a claim about a government scheme is real or a scam.

Core logic: `verify_scheme_message()` in `backend/scheme_recommender.py`  
Exposed via `/verify` and integrated into WhatsApp, Voice, and Web flows.

**Three-layer reasoning:**

1. **Scam signature detection**
   - Heuristics for:
     - Requests for OTP / Aadhaar / direct money transfers,
     - Unrealistic benefits (“₹50,000 per month free”),
     - Chain-forward language and spammy patterns.
   - Quick rejection when obvious red flags are found.

2. **RAG fact-check**
   - Searches the RAG corpus for relevant official information.
   - Asks GPT-4o if the claim is consistent with official documents.
   - For example, if the message says “PM-KISAN gives ₹50,000/year”, the engine can compare against real official amounts and flag discrepancies.

3. **Structured LLM reasoning**
   - GPT-4o returns JSON-like fields, e.g.:
     - `verdict`: `"Authentic" | "Fake" | "Suspicious"`,
     - `confidence`: numeric probability,
     - `reasoning`: explanation for the verdict,
     - `official_details`: brief factual reference from documents.

**Channels:**

- **Web (Scam Detector tab)**:
  - Sends text or uploaded PDFs to `/verify`.
  - Shows verdict card, reasoning, and optionally TTS playback.
- **WhatsApp text**:
  - Longer / suspicious-looking forwards are auto-checked.
- **WhatsApp image/PDF**:
  - Images → OCR via GPT-4o Vision → scam check.
  - PDFs → text extraction via `PyPDFLoader` → scam check.
- **Voice**:
  - Voice messages containing words like “fake”, “real”, “scam”, etc., are auto-checked.

#### PDF Verification Gate (Security)

For both Web and WhatsApp:

- **If a PDF is `Fake` or `Suspicious`**:
  - The uploaded file is deleted from disk.
  - It is **not** added to the RAG corpus.
- **If a PDF is `Authentic`**:
  - It is kept in the `data/` folder.
  - `rag_engine.load_documents()` is called to re-index documents with FAISS.

This protects the system from data poisoning by malicious documents.

---

### Dynamic Knowledge Base from PDFs & Images

Saarthi’s knowledge is not static:

- Users can **upload PDFs** through:
  - The Web Scam Detector (which doubles as an ingestion path),
  - WhatsApp (PDF uploads),
  - `/upload` endpoint (direct API ingest).
- Users can send **images** (e.g., photos of posters or circulars):
  - Images are sent through GPT-4o Vision for OCR + summarisation.
  - The summary can be used as a basis for scam checking and explanation.

The RAG engine automatically reloads documents after successful authenticated ingestion.

---

## Architecture

### High-Level Diagram

All three channels connect into a single FastAPI backend:

```text
┌────────────────┐    HTTP (Web)     ┌──────────────────────────┐
│  React Website │ ────────────────► │  FastAPI Backend :8000   │
└────────────────┘                   │                          │
                                     │  /chat       → RAG chat  │
┌────────────────┐  Twilio WhatsApp  │  /recommend  → schemes   │
│ WhatsApp (Twilio) ───────────────► │  /verify     → scam check│
└────────────────┘                   │  /upload    → RAG ingest │
                                     │  /whatsapp  → TwiML resp │
┌────────────────┐  Twilio Voice     │  /voice-*   → TwiML resp │
│ Voice Calls    ────────────────►   └──────────────────────────┘
└────────────────┘

        │
        ▼
   OpenAI GPT-4o + Embeddings
        │
        ▼
      FAISS Vector DB
     (PDF corpus in /data)
```

---

### Backend (FastAPI)

**Entry file:** `backend/main.py`

Key responsibilities:

- Application lifespan:
  - `lifespan()` loads documents into the RAG engine at startup.
- CORS and common middleware (for frontend access).
- Shared in-memory **chat histories** keyed by user (IP/phone).
- Endpoints:
  - `/` – health/welcome.
  - `/chat` – web chat with RAG and history.
  - `/recommend` – personalised scheme recommendations.
  - `/verify` – scam detection for text/PDF (Web UI).
  - `/upload` – general document upload to RAG.
  - `/whatsapp` – Twilio WhatsApp webhook.
  - `/voice` – initial voice greeting (Twilio Voice).
  - `/voice-answer` – handles speech transcripts and responds with TwiML.

It uses a single `rag_engine` instance and the `OpenAI` client (configured via `OPENAI_API_KEY`).

---

### RAG Engine

**Defined in:** `backend/rag_engine.py`

Capabilities include:

- Loading PDFs from the top-level `data/` folder.
- Creating embeddings and building a FAISS index.
- Exposing:
  - `rag_engine.load_documents()` – re-index documents.
  - `rag_engine.query(question, language, chat_history)` – answer queries with context and provide sources.
  - `rag_engine._detect_language(text)` – detect the language of an input string (used in WhatsApp/Voice flows).

---

### Scheme Recommender Logic

**Defined in:** `backend/scheme_recommender.py`

Key exported functions:

- `recommend_schemes(profile, language, llm, vector_db)`  
  Returns a list of scheme objects (name, description, benefits, how_to_apply, etc.).
- `is_recommendation_request(text)`  
  Detects whether a user message is asking for scheme recommendations.
- `format_whatsapp_recommendation(schemes, language)`  
  Formats multi-scheme output tailored for WhatsApp.
- `format_voice_recommendation(schemes, language)`  
  Shorter format for voice channel.
- `verify_scheme_message(text, language, llm, vector_db)`  
  Core scam detection logic.

The module also:

- Encodes the static scheme pool and eligibility rules.
- Handles multilingual translation for results.

---

### Scam Detector Pipeline

Orchestrated across:

- `backend/scheme_recommender.py` (`verify_scheme_message`),
- `/verify` endpoint in `backend/main.py`,
- `/whatsapp` and `/voice-answer` for automation,
- `frontend/src/components/ScamDetector.jsx` for the Web UI.

**Web flow:**

1. User types text or uploads PDF.
2. Frontend sends `FormData` to `/verify`.
3. Backend:
   - Optionally parses PDF with `PyPDFLoader`.
   - Runs `verify_scheme_message()`.
   - Deletes or retains the PDF based on verdict.
4. Frontend shows a styled verdict card with:
   - Verdict,
   - Reasoning,
   - Optional TTS “Listen” button for reading the result aloud.

---

### Frontend (React + Vite + Tailwind)

**Entry file:** `frontend/src/App.jsx`

Key components:

- `LandingPage.jsx` – marketing-style intro, call-to-action.
- `LanguageSelect.jsx` – choose from 10+ Indian languages (saved to `localStorage`).
- `ChatInterface.jsx` – main RAG chat, uses selected language.
- `SchemeRecommender.jsx` – 4-step scheme wizard.
- `SchemeCard.jsx` – displays scheme details and has a “Learn More” action that pre-fills a chat question.
- `ScamDetector.jsx` – Scam detector UI with:
  - Text input.
  - Drag-and-drop PDF upload.
  - Mic button for speech-to-text.
  - TTS playback (“Listen”) for verdict.
- `lib/translations.js` – all UI strings for 10 languages (including keys for scam detector V2).

**Styling & fonts:**

- TailwindCSS, with extended `font-sans` stack in `tailwind.config.js`.
- `index.css` imports **Noto Sans** variants for Indic scripts (Devanagari, Gujarati, Gurmukhi, Malayalam, etc.) to avoid `?` boxes and display all languages correctly.

---

## Tech Stack

- **Backend**
  - FastAPI
  - Uvicorn
  - Pydantic
  - LangChain (`langchain`, `langchain-openai`, `langchain-community`, `langchain-core`, `langchain-classic`)
  - FAISS (CPU)
  - PyPDF / PyPDF2 and `langchain_community.document_loaders.PyPDFLoader`
  - OpenAI Python SDK
  - Twilio (WhatsApp + Voice)
  - Requests
  - Scikit-learn (used by some LangChain components)

- **Frontend**
  - React
  - Vite
  - TailwindCSS
  - Radix UI primitives
  - Lucide Icons
  - `class-variance-authority`, `clsx`, `tailwind-merge`

- **AI / LLM**
  - OpenAI GPT-4o (Vision + reasoning)
  - OpenAI embeddings for RAG

- **Deployment / Tooling**
  - Ngrok (for local Twilio webhook tunneling)
  - ESLint for frontend linting

---

## Repository Structure

High-level layout:

```text
Saarthi-main/
├─ backend/
│  ├─ main.py                # FastAPI application & all endpoints
│  ├─ rag_engine.py          # RAG engine (FAISS, embeddings, query)
│  ├─ scheme_recommender.py  # Scheme matching + scam detection logic
│  ├─ requirements.txt       # Python dependencies
│  └─ ...                    # Other backend files/modules
│
├─ frontend/
│  ├─ src/
│  │  ├─ App.jsx             # React root component
│  │  ├─ index.css           # Global styles & font imports
│  │  ├─ components/
│  │  │  ├─ LandingPage.jsx
│  │  │  ├─ LanguageSelect.jsx
│  │  │  ├─ ChatInterface.jsx
│  │  │  ├─ SchemeRecommender.jsx
│  │  │  ├─ SchemeCard.jsx
│  │  │  └─ ScamDetector.jsx
│  │  └─ lib/
│  │     └─ translations.js  # UI translations for 10+ languages
│  ├─ package.json           # Frontend dependencies & scripts
│  ├─ vite.config.js
│  ├─ tailwind.config.js
│  ├─ postcss.config.js
│  └─ eslint.config.js
│
├─ data/
│  └─ *.pdf                  # Official scheme PDFs & user-verified PDFs
│
├─ updates/
│  └─ UPDATES.md             # Detailed technical change log & feature docs
│
├─ PROJECT_SUMMARY.md        # High-level summary for hackathon
└─ README.md                 # This file
```

---

## Setup & Installation

### Prerequisites

- **Python**: 3.10+ (recommended)
- **Node.js & npm**
- **OpenAI API key** (GPT-4o + embeddings access)
- **Twilio account** (for WhatsApp & Voice integration)
- **Ngrok** (or any HTTPS tunnel) for local webhook exposure during development

---

### Backend Setup

From the project root:

```bash
cd backend

# (Recommended) Create and activate a virtual environment
python -m venv venv

# On macOS / Linux:
source venv/bin/activate

# On Windows (PowerShell):
.\venv\Scripts\activate

# Install Python dependencies
pip install -r requirements.txt
```

Create a `.env` file inside `backend/` with at least:

```bash
OPENAI_API_KEY=sk-...
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

Then run the backend:

```bash
cd backend
python main.py
# FastAPI will start on http://0.0.0.0:8000
```

---

### Frontend Setup

From the project root:

```bash
cd frontend

# Install dependencies
npm install

# Start the dev server
npm run dev
# Vite dev server usually runs on http://localhost:5173
```

---

### Running Everything Together

1. Start the backend (FastAPI) on port `8000`.
2. Start the frontend (Vite) on port `5173`.
3. For Twilio integration:
   - Expose your backend with ngrok:
     ```bash
     ngrok http 8000
     ```
   - Note the forwarding URL (e.g., `https://abcd1234.ngrok.io`).
   - Configure Twilio webhooks to hit:
     - `https://abcd1234.ngrok.io/whatsapp` (WhatsApp)
     - `https://abcd1234.ngrok.io/voice` and `https://abcd1234.ngrok.io/voice-answer` (Voice)

---

## Configuration & Environment Variables

**Backend `.env` (in `backend/`)**

Required:

- `OPENAI_API_KEY` – for GPT-4o and embeddings.
- `TWILIO_ACCOUNT_SID` – for downloading media & validating webhooks.
- `TWILIO_AUTH_TOKEN` – used for fetching WhatsApp media.

Optional/implicit (depending on OpenAI/Twilio setup):

- `OPENAI_BASE_URL` – if using a proxy / alternate endpoint.
- Twilio WhatsApp sandbox configuration is done in the Twilio Console, not through env vars, but you may want:
  - `TWILIO_WHATSAPP_NUMBER`,
  - `TWILIO_VOICE_NUMBER`.

**Ports**

- Backend: `8000` (configurable via `uvicorn.run` in `main.py` if needed).
- Frontend: `5173` (configurable via Vite).

---

## Using the System

### Using the Web Dashboard

1. Open the browser at `http://localhost:5173`.
2. **Landing Page**:
   - Read the short explainer.
   - Click the “Get Started” / CTA button to proceed.
3. **Language selection**:
   - Choose from 10+ languages (Hindi, Tamil, Telugu, Bengali, Marathi, Kannada, Gujarati, Punjabi, Malayalam, English, etc.).
   - Language is saved in `localStorage` and used for chat, schemes, and scam detection UI.
4. **Chat interface**:
   - Ask any question about government schemes or rights.
   - Saarthi replies in the selected language, with context from official PDFs when possible.
5. **Find My Schemes**:
   - Navigate via sidebar → “Find My Schemes”.
   - Fill 4 steps: Occupation → State → Income → Land Size → Age.
   - Get a list of matched schemes with details and “Learn More” options.
6. **Scam Detector**:
   - Navigate via sidebar → “Scam Detector”.
   - Either:
     - Paste text (e.g., WhatsApp forward),
     - Upload a PDF,
     - Use the mic to dictate.
   - Click “Verify” to get:
     - Verdict: Authentic / Fake / Suspicious.
     - Explanation.
     - Optionally, play back the result via “Listen” (TTS).

---

### Configuring the WhatsApp Bot (Twilio)

1. In Twilio Console:
   - Set up a **WhatsApp sandbox** or a dedicated WhatsApp-enabled number.
2. Under the WhatsApp configuration:
   - Set the **Incoming Message Webhook URL** to:
     ```text
     POST https://<your-ngrok-subdomain>.ngrok.io/whatsapp
     ```
3. Save and connect your phone number to the sandbox (if using sandbox).
4. Start sending messages:
   - Ask questions directly.
   - Send images of posters / scheme circulars.
   - Send PDFs.
   - Use triggers like “recommend” or regional equivalents to start scheme recommendation flow.

---

### Configuring the Voice Helpline (Twilio Voice)

1. In Twilio Console:
   - Purchase/configure a Voice-capable phone number.
2. Under Voice configuration:
   - Set **Voice & Fax** → **A Call Comes In**:
     - Webhook URL: `https://<your-ngrok-subdomain>.ngrok.io/voice`
     - HTTP method: `POST`.
3. Call the number:
   - Listen to the greeting from Saarthi.
   - Ask your question in natural language.
   - Saarthi will answer using a suitable Polly voice and language code where possible.
   - If you mention “recommend schemes” or similar, it will reply with top schemes and invite you to use WhatsApp for a richer flow.

---

## Backend API Reference

This project is primarily intended to be consumed by the included frontend and Twilio. However, the core endpoints can be used directly.

### `GET /`

**Description:** Simple health check / welcome.

**Response:**

```json
{ "message": "Welcome to Saarthi API" }
```

---

### `POST /chat`

**Description:** General-purpose RAG chat for the web client.

**Request (form fields):**

- `message` (string, required)
- `language` (string, optional, default: `"English"`)

**Response (JSON):**

- `user_message`: original message,
- `language`: language used to answer,
- `saarthi_response`: AI answer,
- `sources`: array of `{ filename, page }` used,
- `audio_url`: reserved for future audio integration (currently `null`).

---

### `POST /recommend`

**Description:** Personalised multilingual scheme recommendation.

**Request (JSON body):**

```json
{
  "occupation": "farmer",
  "income": 150000,
  "state": "All India",
  "land_size": 2,
  "age": 40,
  "language": "Hindi"
}
```

**Response (JSON):**

- `schemes`: array of scheme objects (name, description, benefits, how_to_apply, etc.),
- `count`: number of matched schemes,
- `language`: language used for output,
- `profile_summary`: human-readable summary of the profile.

---

### `POST /verify`

**Description:** Scam Detector endpoint for text and/or PDF uploads.

**Request (form fields):**

- `text` (string, optional) – text to verify.
- `language` (string, optional, default `"English"`) – UI language for reasoning.
- `file` (optional) – PDF upload (`application/pdf`).

**Behaviour:**

- If `file` is a PDF:
  - Saved temporarily under `data/`.
  - Text extracted with `PyPDFLoader`.
  - First 4000 characters submitted to `verify_scheme_message()`.
  - If verdict is `Fake` or `Suspicious`, PDF is deleted and **not** added to RAG.
  - If verdict is `Authentic`, PDF is retained and `rag_engine.load_documents()` re-indexes.

**Response (JSON):**

Fields such as:

- `verdict`: `"Authentic" | "Fake" | "Suspicious"`,
- `confidence`: numeric,
- `reasoning`: explanation,
- `official_details`: official reference text if available.

---

### `POST /upload`

**Description:** Direct document ingestion for RAG.

**Request (form fields):**

- `file` (required) – PDF or image.
- `language` (optional) – for user-facing messages.

**Behaviour:**

- Files saved to `data/`.
- If image:
  - Sent to GPT-4o Vision, which returns a simple-language summary.
- If PDF:
  - It’s added to the corpus, and the RAG engine reloads.
- `rag_engine.load_documents()` is called to update FAISS index.

**Response (JSON):**

- `filename`,
- `language`,
- `status`: `"Success"` on success,
- `summary`: short human-readable summary of what was processed.

---

### `POST /whatsapp`

**Description:** Twilio WhatsApp webhook.  
**Not intended for direct manual calls** — Twilio posts form-encoded data.

Handles:

- Text (`Body`),
- Media (`MediaUrl0`, `MediaContentType0`),
- Manages:
  - Multi-step recommendation conversation,
  - Scam detection,
  - RAG-powered chat,
  - OCR for images and PDF verification.

---

### `POST /voice`

**Description:** Twilio Voice initial greeting endpoint.  
Returns TwiML with a `Gather` prompt for speech input.

---

### `POST /voice-answer`

**Description:** Handles Twilio’s speech transcript (`SpeechResult`) and responds with TwiML speech.

- Detects language,
- Optionally runs scheme recommendation or scam detection,
- Otherwise passes query to RAG engine and speaks back the answer.

---

## Data & RAG Corpus

- Stored under: `data/`
  - Contains official government scheme PDFs.
  - May be extended with verified user-uploaded PDFs.
- On backend startup:
  - `rag_engine.load_documents()` builds embeddings and FAISS index.
- When new **authentic** PDFs are ingested:
  - The engine is reloaded to include them.

**Warning:** Do not manually place untrusted PDFs in `data/`, as they may mislead the RAG engine. Prefer ingesting through the Scam Detector pipeline.

---

## Development Notes

- Frontend linting:
  ```bash
  cd frontend
  npm run lint
  ```
- Frontend build:
  ```bash
  npm run build
  npm run preview
  ```
- Backend reload:
  - `uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)` is used in `main.py` for auto-reload during development.

For a detailed, file-by-file change log, see `updates/UPDATES.md`.

---

## Limitations & Future Improvements

- **Data coverage**: Only PDFs inside `data/` are guaranteed as ground truth; broader policy coverage depends on GPT-4o’s pretrained knowledge.
- **State-specific schemes**: `state` is currently a coarse filter; can be extended with more granular state/district logic.
- **User identities**: Web chat currently uses a static `"web-user-default"` ID; in production, this should be replaced with proper session or auth-based identifiers.
- **Offline / low-connectivity scenarios**: Requires reliable internet for OpenAI and Twilio APIs.

---

## Credits

- Built as a submission for the **LinguaVerse: Multilingual Generative AI Hackathon**.
- Designed to democratize access to government information, schemes, and scam protection for citizens across India.

