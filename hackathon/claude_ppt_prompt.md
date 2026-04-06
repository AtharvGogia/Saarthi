# 🤖 Claude Prompt — Generate Saarthi Hackathon PPT

> **Instructions for use:**
> Copy everything in the "PROMPT" section below and paste it directly into Claude (claude.ai or Claude API).
> Claude will generate a complete, structured PowerPoint outline or an artifact you can take into Google Slides / PowerPoint.
> For best results, use **Claude Sonnet** or **Claude Opus**.

---

## PROMPT

---

I need you to create a complete, visually rich PowerPoint presentation for a **hackathon project called Saarthi**. This is for the **LinguaVerse: Multilingual Generative AI Hackathon**. The goal is to WIN, so the design and content need to be exceptional.

Here is the full project context:

---

### PROJECT OVERVIEW

**Saarthi** (meaning "charioteer" / trusted guide in Hindi) is a **multilingual, omnichannel AI assistant** that helps Indian citizens — especially rural and low-literacy citizens — do three things:
1. **Ask questions** about government schemes and get simple, grounded answers
2. **Get personalised scheme recommendations** based on their profile (occupation, income, age, land size)
3. **Detect scams** — verify whether a WhatsApp message or document about a government scheme is real or fake

It works across **three channels**:
- 💻 A React web dashboard (chat, scheme wizard, scam detector)
- 📱 WhatsApp (via Twilio — handles text, images/OCR, PDFs)
- 📞 Voice helpline (via Twilio Voice — speak your question, get spoken answer)

---

### CORE FEATURES

#### 1. RAG-Powered Q&A Chat
- Official government PDFs loaded into a **FAISS vector database** (PM-KISAN, PMFBY, PMAYG, PM KUSUM, Soil Health Card, KCC)
- Semantic similarity search retrieves relevant chunks
- GPT-4o synthesizes a plain-language answer with source citation (filename + page)
- Works in 10 Indian languages: Hindi, Tamil, Telugu, Bengali, Marathi, Kannada, Gujarati, Punjabi, Malayalam, English

#### 2. Personalised Scheme Recommender
- 4-step wizard: Occupation → State → Annual Income → Land Size & Age
- Rule-based eligibility filter across 22 government schemes
- RAG enrichment: queries FAISS for each matched scheme for real scheme details
- Hardcoded fallback if no PDF found (never returns empty)
- Batch translation in one GPT-4o call if user language is not English
- Works on Web (wizard UI), WhatsApp (state-machine conversation), Voice (simplified)

#### 3. Fraud / Scam Detector
- **3-layer reasoning engine:**
  - Layer 1: Scam signature detection (OTP requests, unrealistic amounts, chain-forward patterns)
  - Layer 2: RAG fact-check (compares claim against official PDF corpus)
  - Layer 3: GPT-4o structured JSON verdict: `{ verdict: "Fake/Authentic/Suspicious", confidence, reasoning, official_details }`
- On Web: text input, drag-and-drop PDF, mic dictation (browser Speech API), TTS "Listen" playback
- On WhatsApp: text auto-checked, images OCR'd via GPT-4o Vision then checked, PDFs extracted and verified
- On Voice: scam check on transcribed speech input

#### 4. PDF Verification Gate (Security)
- Any uploaded PDF is scam-checked BEFORE it enters the FAISS knowledge base
- Fake/Suspicious → file deleted immediately (prevents data poisoning)
- Authentic → file kept, FAISS re-indexed

#### 5. Indic Script Rendering
- Default Inter font fails for Gujarati, Punjabi, Malayalam, etc.
- Noto Sans variants loaded for all 8 Indic scripts
- Tailwind font-sans stack falls back automatically

---

### TECH STACK
- **Backend:** FastAPI, Python, LangChain, FAISS (CPU), OpenAI GPT-4o, Twilio (WhatsApp + Voice), PyPDFLoader
- **Frontend:** React, Vite, TailwindCSS, Radix UI, Lucide Icons
- **AI:** OpenAI GPT-4o (chat, vision, embeddings), text-embedding for RAG
- **Channels:** Twilio WhatsApp webhook, Twilio TwiML Voice, Amazon Polly voices

---

### ARCHITECTURE

```
React Web UI  ──HTTP──►
WhatsApp      ──Twilio──►   FastAPI Backend :8000
Voice Calls   ──Twilio──►      │
                               ├── /chat       → RAG Q&A
                               ├── /recommend  → Schemes
                               ├── /verify     → Scam check
                               ├── /upload     → RAG ingest
                               ├── /whatsapp   → TwiML
                               └── /voice*     → TwiML voice
                                       │
                              OpenAI GPT-4o + Embeddings
                                       │
                              FAISS Vector DB (PDF corpus)
```

---

### TEAM
- Arnav Shrivastava
- Kunal Krishna

---

### SLIDES TO CREATE

Please generate content for these **13 slides**:

1. **Title Slide** — "SAARTHI" with tagline and tech badges
2. **The Problem** — Language barriers, document complexity, scam proliferation
3. **Introducing Saarthi** — Solution overview, 3 channels, one backend
4. **Feature 1: RAG Chat** — How RAG works, why it beats plain chatbots, 10 languages
5. **Feature 2: Scheme Recommender** — 4-step wizard, 3-layer engine, batch translation
6. **Feature 3: Scam Detector** — 3-layer verdict system, PDF gate, multi-channel
7. **Omnichannel Access** — Web vs WhatsApp vs Voice, who benefits from each
8. **PDF Verification Gate** — Security architecture, data poisoning prevention
9. **Technical Architecture** — Full system diagram, tech stack
10. **Live Demo** — Demo flow checklist (for presenter reference)
11. **Impact & Reach** — Stats, target population, real-world scenarios
12. **Roadmap** — Near-term and longer vision
13. **Team & Closing** — Thank you + brand statement

---

### DESIGN REQUIREMENTS

Please create the slides with these design principles:

- **Color palette:** Deep navy (#0F172A) background with electric blue (#3B82F6) and violet (#7C3AED) accents. White text. Avoid generic template looks.
- **Style:** Modern tech startup / product pitch aesthetic. Think Linear, Vercel, Notion pitch decks.
- **Typography:** Bold sans-serif headlines. Clean body text. Use monospace font for code/technical content.
- **Layout variety:** Mix full-bleed visuals, 2-column layouts, timeline flows, comparison tables, and stat grids.
- **Icons:** Use emoji or described icon placeholders for visual harmony (🌾 for farmers, 🛡️ for scam detection, 🌐 for multilingual, etc.)
- **Diagrams:** For architecture and flows, use ASCII-art block diagrams or clearly described visual layouts
- **Callout boxes:** Use visually distinct callout boxes for key facts, quotes, and stats
- **Animations hint:** Note which elements could enter with fade-in or slide-in if converted to actual slides

---

### OUTPUT FORMAT

Please output slide-by-slide with:
- **Slide Title**
- **Layout description** (what visual structure to use)
- **All text content** (headlines, bullets, body text, labels)
- **Design notes** (colors, callouts, visual emphasis)
- **Speaker note** (1–2 line summary of what to say on this slide)

Make it comprehensive enough that I can copy this directly into Google Slides or PowerPoint and have a complete, professional hackathon presentation ready to go.

---

*End of prompt*

---

## 💡 TIPS FOR USING THIS PROMPT

- If Claude gives you a text outline, ask it to **"now generate this as an HTML/CSS slide deck"** to get a visual preview in the browser
- You can also say **"Create this as a Canva presentation with exact slide layouts"**
- If you want a Google Slides export, ask Claude to **"format each slide as a Google Slides JSON import"** or use the text outline to manually build slides
- For a stunning PDF version, ask Claude to **"render this as styled HTML with print-ready CSS"**

---

## 🎨 OPTIONAL: FOLLOW-UP PROMPTS

After the main generation, use any of these follow-up prompts to enhance:

**For better visuals:**
> "For slides 3, 7, and 9 — generate a detailed ASCII diagram that clearly shows the system architecture and omnichannel flow. Make it visually clean."

**For executive summary:**
> "Create a single one-page summary slide that would work as a leave-behind for judges after the presentation."

**For the demo slide:**
> "Expand slide 10 into a step-by-step demo script with exact UI actions, what to say, and what the expected output looks like."

**For a shorter version:**
> "Condense this into a 5-slide lightning round version for a 3-minute pitch."

---

*File: `hackathon/claude_ppt_prompt.md`*
*Created for: LinguaVerse Hackathon — Saarthi*
