# 🎯 Saarthi — Presentation Slide Content
> **LinguaVerse: Multilingual Generative AI Hackathon**
> Built by Arnav Shrivastava & Kunal Krishna

---

## SLIDE 1 — Title Slide

**Headline:** SAARTHI
**Subheadline:** Your AI Guide to Government Schemes
**Tagline:** Multilingual · Omnichannel · Grounded in Truth
**Visual:** Saarthi logo (hexagonal S icon) centered on a clean gradient background (blue → violet)

**Badge strip (bottom):**
- 🌐 10+ Indian Languages
- 📱 Web · WhatsApp · Voice
- 🤖 Powered by GPT-4o + RAG

---

## SLIDE 2 — The Problem We're Solving

**Headline:** India Has 500+ Government Schemes. Most Citizens Can't Access Them.

**3-Column Layout:**

| 🌍 Language Barrier | 📄 Complexity | ⚠️ Scam Risk |
|---|---|---|
| Schemes documented only in formal Hindi/English | Dense legal & policy language | Fake forwards about "free money" from govt spread on WhatsApp |
| 776 million Indians speak no English | Rural citizens can't parse eligibility criteria | Citizens lose money and trust |
| Dozens of Indic scripts with no digital support | Bureaucratic jargon makes eligibility checks impossible | No easy way to verify if a claim is real |

**Bottom stat bar:**
> 💡 *"Only 14% of eligible farmers actively claim their PM-KISAN benefits due to awareness gaps"* — NITI Aayog

---

## SLIDE 3 — Introducing Saarthi

**Headline:** Saarthi bridges the gap between citizens and the government

**Center visual:** A spoke diagram with "SAARTHI" at the center, three spokes pointing to:
- 💻 **Web Dashboard** — Modern React UI
- 📱 **WhatsApp Bot** — For smartphone users
- 📞 **Voice Helpline** — For feature phone users

**Tagline below:**
> One backend. Three channels. Zero friction.

**Key differentiator callout box:**
> Saarthi is not just a chatbot — it's a **fact-grounded, multilingual, omnichannel civic AI** that works on the platforms citizens already use.

---

## SLIDE 4 — Feature #1: RAG-Powered Q&A Chat

**Headline:** Ask Anything About Government Schemes — In Your Language

**Split layout:**
**Left (How it works):**
1. User types question in any Indian language
2. Backend retrieves relevant chunks from official PDF corpus using **FAISS vector search**
3. GPT-4o synthesizes a **plain-language answer** with source citations
4. Response delivered in the user's selected language

**Right (Tech stack box):**
```
📚 Source PDFs: PM-KISAN, PMFBY, PMAYG,
                KCC, PM KUSUM, Soil Health Card

🔍 Embedding Model: OpenAI text-embedding
🗃️ Vector DB: FAISS (in-memory, fast)
🤖 LLM: GPT-4o (reasoning + simplification)
🌐 Languages: Hindi, Tamil, Telugu, Bengali,
              Marathi, Kannada, Gujarati,
              Punjabi, Malayalam, English
```

**Bottom callout:**
> Sources (filename + page number) are always shown — no hallucination without grounding.

---

## SLIDE 5 — Feature #2: Personalised Scheme Recommender

**Headline:** "Which Government Schemes Am I Eligible For?"

**Visual: 4-Step Wizard Flow**

```
Step 1           Step 2          Step 3           Step 4
Occupation   →   State      →   Annual Income  →  Land / Age
(Farmer,         (All India      (₹0 – ₹5L+)      (Acres)
 Student,         or state-
 MSME, etc.)      specific)
                                                      ↓
                                              🎯 Matched Schemes
```

**3-Layer Engine diagram (below):**

| Layer | What It Does |
|---|---|
| **Rule Engine** | Hard-coded eligibility filter (income, occupation, land size) |
| **RAG Enrichment** | Fetches real scheme details from official PDF corpus |
| **GPT-4o Synthesis** | Writes description, benefits, how-to-apply in plain language |
| **Batch Translation** | Translates all results to the user's language in one API call |

**Result example card (visual mockup):**
> **PM-KISAN** ✅ Eligible
> Benefit: ₹6,000/year in 3 installments
> How to Apply: Visit nearest CSC, bring Aadhaar + bank details

---

## SLIDE 6 — Feature #3: Fraud & Scam Detector

**Headline:** Is That WhatsApp Forward Real or Fake?

**Left: The Problem**
> "सरकार दे रही है ₹50,000 किसानों को, आज ही क्लिक करें!"
> *(The government is giving ₹50,000 to farmers, click now!)*

**Right: Saarthi's 3-Layer Verdict Engine**

```
Layer 1: Scam Signature Check
  ↓ (Flags OTP requests, "free" money, chain forwards)

Layer 2: RAG Fact-Check
  ↓ (Compares claim against official PDF documents)
     "PM-KISAN actual amount: ₹6,000/year"

Layer 3: GPT-4o Structured Reasoning
  ↓ Returns:
     {
       verdict: "Fake",
       confidence: 0.95,
       reasoning: "Official amount is only ₹6,000",
       official_details: "Ref: PM-KISAN Guidelines, Pg 3"
     }
```

**Verdict card visual:**
- 🔴 FAKE — Confidence: 95%
- Verdict read aloud via Text-to-Speech
- Available in all 10 Indian languages

---

## SLIDE 7 — Omnichannel Access

**Headline:** Saarthi Meets Citizens Where They Are

**3-column layout:**

### 💻 Web Dashboard
- Modern React + Vite UI
- RAG Chat, Scheme Wizard, Scam Detector
- Drag-and-drop PDF upload
- Mic dictation (speech-to-text)
- TTS playback for results
- Supports all Indic scripts (Noto Sans fonts)

### 📱 WhatsApp Bot (Twilio)
- Send text → get RAG answers
- Send **image/photo** → GPT-4o Vision reads & explains
- Send **PDF** → extracted, scam-checked, then ingested
- 4-step scheme recommendation via conversational state machine
- **Auto language detection** from message content

### 📞 Voice Helpline (Twilio Voice)
- Call in, speak your question in any language
- Saarthi transcribes via Twilio, answers via RAG
- Response spoken back using Amazon Polly localized voices
- Scheme recommendations & scam detection by voice
- Feature-phone compatible — zero app needed

---

## SLIDE 8 — The Security Architecture: PDF Verification Gate

**Headline:** Saarthi Can't Be Poisoned by Fake Documents

**Flow diagram:**

```
User Uploads PDF (Web or WhatsApp)
        ↓
Text Extracted (PyPDFLoader)
        ↓
  verify_scheme_message()
     ↙           ↘
Fake/Suspicious   Authentic
     ↓                ↓
🗑️ DELETE file    ✅ Keep file
   immediately    + Re-index FAISS
                  + Available in RAG
```

**Callout box:**
> This prevents adversarial data poisoning — a malicious PDF forwarded on WhatsApp cannot corrupt Saarthi's knowledge base.

---

## SLIDE 9 — Technical Architecture

**Headline:** One Backend, Three Channels, One Source of Truth

**Full architecture diagram:**

```
┌──────────────┐  HTTP   ┌────────────────────────────────┐
│ React Web UI │────────►│     FastAPI Backend :8000      │
└──────────────┘         │                                │
                         │  /chat     → RAG Q&A           │
┌──────────────┐  Twilio │  /recommend → Scheme Wizard    │
│  WhatsApp    │────────►│  /verify   → Scam Detection    │
└──────────────┘  Hook   │  /upload   → RAG Ingestion     │
                         │  /whatsapp → TwiML Response    │
┌──────────────┐  Twilio │  /voice    → Voice Greeting    │
│  Voice Calls │────────►│  /voice-answer → Spoken Answer │
└──────────────┘  Voice  └────────────────────────────────┘
                                       │
                              OpenAI GPT-4o
                              + Embeddings
                                       │
                              FAISS Vector DB
                           (PDF Corpus in /data)
```

**Tech Stack badges:**
- Backend: FastAPI + Python + LangChain + FAISS
- Frontend: React + Vite + TailwindCSS + Radix UI
- AI: OpenAI GPT-4o (chat + vision + embeddings)
- Channels: Twilio (WhatsApp + Voice)
- Fonts: Noto Sans (all 10 Indic scripts)

---

## SLIDE 10 — Live Demo Flow

**Headline:** Let's See It In Action

**Demo path (shown as a numbered checklist):**

```
✅ 1. Open Saarthi Web at localhost:5173
✅ 2. Select language: Hindi (हिंदी)
✅ 3. Chat: "PM Kisan क्या है?"
       → Saarthi replies in Hindi with official details + source

✅ 4. Navigate to "Find My Schemes"
       → Fill: Farmer | All India | ₹1.2L income | 2 acres | Age 42
       → Results: PM-KISAN, PM FASAL BIMA, Soil Health Card, KCC...

✅ 5. Navigate to "Scam Detector"
       → Paste: "सरकार दे रही है ₹2 लाख PM Kisan में"
       → Verdict: 🔴 FAKE — with reasoning & TTS playback

✅ 6. WhatsApp Demo
       → Send image of a scheme notice → Saarthi OCRs and explains
```

---

## SLIDE 11 — Impact & Reach

**Headline:** Built for Bharat's 900 Million

**Stats grid:**

| Metric | Number |
|---|---|
| Indian languages supported | 10+ |
| Government schemes in knowledge base | 6 official PDFs × multiple schemes |
| Channels supported | 3 (Web, WhatsApp, Voice) |
| Eligibility rules coded | 22 schemes |
| Scam detection layers | 3 |
| Indic scripts rendered correctly | 8 (Devanagari, Tamil, Telugu, etc.) |

**Impact callout boxes:**

> 🌾 **For Farmers:** Know PM-KISAN, PMFBY, KCC eligibility in 30 seconds. In Hindi or Marathi.

> 🏠 **For Rural Citizens:** Call a helpline number. Speak in your language. Get your answer.

> 📱 **For Everyone:** Forward that suspicious WhatsApp message to Saarthi. Know the truth instantly.

---

## SLIDE 12 — What's Next / Roadmap

**Headline:** Where Saarthi Goes From Here

**2-column layout:**

**Near-Term:**
- 🗺️ State-specific scheme filtering (Rajasthan, Maharashtra, etc.)
- 🔐 Authenticated user profiles & history
- 📊 Admin dashboard for scheme coverage tracking
- 🌐 Offline-first mode for low connectivity areas

**Longer Vision:**
- 📷 Mobile app with camera-first document capture
- 🤝 Partnerships with CSC (Common Service Centers) network
- 🏛️ Direct integration with government scheme databases (DigiLocker API)
- 🔊 IVR helpline accessible from basic feature phones (no smartphone required)

---

## SLIDE 13 — Team & Closing

**Headline:** Built For India. By India.

**Team:**
- **Arnav Shrivastava** — Backend, RAG Engine, AI Integration
- **Kunal Krishna** — Frontend, WhatsApp Bot, Voice Integration

**Submission:** LinguaVerse: Multilingual Generative AI Hackathon

**Closing line:**
> Saarthi means "charioteer" — a trusted guide.
> We built it so no citizen ever has to navigate the complexity of government schemes alone.

**Tagline on final card:**
> 🇮🇳 सारथी — Your AI guide to a better tomorrow.

---

*End of Slide Content*
