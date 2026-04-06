# 🎤 Saarthi — Presenter Script
> **LinguaVerse: Multilingual Generative AI Hackathon**
> Full spoken script — timed for a ~10 minute demo presentation
> Each slide has a [timing estimate] and exact words to speak

---

## 📌 HOW TO USE THIS SCRIPT

- **[brackets]** = stage directions, do this but don't say it
- **Bold text** = emphasis, say slowly or with energy
- *Italic text* = softer, conversational delivery
- `code style` = technical terms, speak clearly
- ⏱️ = time target per slide

---

---

## SLIDE 1 — Title Slide
⏱️ *~30 seconds*

[Take a breath. Smile. Look at the audience before you start.]

*"Good [morning/afternoon], everyone."*

**"My name is [your name], and this is Saarthi."**

*"Saarthi is a word in Hindi — it means 'charioteer.' A trusted guide who helps you navigate difficult terrain."*

*"Today, we're going to show you how we built an AI that guides everyday Indian citizens through one of the most confusing terrains there is — the world of government schemes, legal documents, and policy papers."*

**"And we built it so it works for a farmer calling from a feature phone in rural Rajasthan, not just for someone with a laptop in Bangalore."**

[Pause. Let that land.]

---

## SLIDE 2 — The Problem
⏱️ *~60 seconds*

*"Let me set the scene."*

**"India has over 500 central government schemes. There are hundreds more at the state level."**

*"PM-KISAN, PMFBY, PMAYG, PM KUSUM, KCC — these acronyms are everywhere. But here's the harsh reality:"*

**"Most eligible citizens don't know they exist. And even those who do can't navigate the eligibility criteria."**

*"Why? Three reasons."*

*"First — language. Scheme documents are written in formal Hindi or English. India has over 22 scheduled languages and hundreds of dialects. A Bengali farmer, a Tamil laborer, a Punjabi senior citizen — they're locked out before they even start."*

**"Second — complexity. These are legal, bureaucratic documents. Full of jargon. Try reading the PM-KISAN Operational Guidelines. Even educated people struggle."**

*"Third — and this one is dangerous — scams. WhatsApp forwards promising 'the government is giving ₹2 lakh free' spread like wildfire. Citizens click links, share Aadhaar numbers, lose money. There's no easy way to verify truth from fiction."*

**"That is the problem Saarthi solves."**

---

## SLIDE 3 — Introducing Saarthi
⏱️ *~45 seconds*

*"So what is Saarthi, exactly?"*

**"Saarthi is a multilingual, omnichannel AI assistant — built specifically for Indian citizens."**

*"It does three things:"*

*"One — it answers questions about government schemes in simple language, in any Indian language you choose."*

*"Two — it recommends which schemes you're personally eligible for, based on your profile."*

*"Three — it verifies whether a message about a government scheme is real or a scam."*

**"And it does all of this across three channels — a web dashboard, WhatsApp, and a voice helpline."**

*"One FastAPI backend. Three access points. Designed so that no matter how technical — or non-technical — someone is, they can get help."*

[Click to show the spoke diagram]

---

## SLIDE 4 — Feature #1: RAG Chat
⏱️ *~75 seconds*

*"Let's start with the core engine — the RAG-powered chat."*

**"RAG stands for Retrieval Augmented Generation. It's a technique where, instead of asking an AI to answer from memory, you first retrieve the most relevant official documents, and then ask it to answer based on those."**

*"Here's why that matters in our context. A plain GPT-4o can hallucinate. It might say PM-KISAN gives ₹10,000 a year. The real number is ₹6,000. That's dangerous misinformation for a citizen who's making decisions based on it."*

**"With our RAG pipeline — the AI only answers from official government PDFs we've loaded into the system. We have PM-KISAN guidelines, PMFBY, PMAYG, PM KUSUM, Soil Health Card, Kisan Credit Card — all loaded into a FAISS vector database."**

*"When you ask a question, the system does a semantic similarity search — finds the most relevant document chunks —then GPT-4o synthesizes a plain-language answer from those chunks."*

**"And crucially — it always cites the source. Filename and page number. So the citizen can verify, and so can anyone checking the output."**

*"This works in 10 Indian languages — Hindi, Tamil, Telugu, Bengali, Marathi, Kannada, Gujarati, Punjabi, Malayalam, and English."*

[Pause.]

*"If the user is asking in Hindi, they get an answer in Hindi. If they're asking in Tamil, they get Tamil. The model detects or respects the selected language."*

---

## SLIDE 5 — Feature #2: Scheme Recommender
⏱️ *~90 seconds*

*"Now the second feature — the personalised scheme recommender."*

**"The most common question people have is: 'Which schemes am I eligible for?' It's not a question you can answer by Googling. You'd have to read 20 different scheme documents and check criteria manually."**

*"Saarthi automates this."*

[Walk through the wizard steps]

*"On the web dashboard, there's a 4-step wizard. Step one — what's your occupation? Farmer, student, MSME owner, laborer, senior citizen. Step two — state. Step three — annual income. Step four — land size and age."*

**"Once you answer those four questions, a 3-layer engine kicks in."**

*"Layer one is a rule-based engine. We've hardcoded the eligibility criteria for 22 government schemes. Income caps, occupation requirements, minimum land size. The system filters schemes instantly — this is fast and deterministic."*

*"Layer two is RAG enrichment. For each matched scheme, we query the vector database — what do the actual official PDFs say about this scheme? GPT-4o reads those chunks and writes up the scheme description, the benefits, and how-to-apply — in plain language."*

*"Layer three — if no PDFs are found for a scheme, we have a curated hardcoded fallback. So the user always gets a result, never empty hands."*

**"And then — if the user chose Hindi or Tamil or any other language — all results are translated in a single batch GPT-4o call. One round trip. Fast. And it preserves Indic Unicode characters correctly."**

*"The result is a set of scheme cards, each showing: the scheme name, what the benefit is, and step-by-step how to apply. On the web app, you can even click 'Learn More' and it pre-fills the chat with a follow-up question."*

---

## SLIDE 6 — Feature #3: Scam Detector
⏱️ *~90 seconds*

[Pause before this slide. This is dramatic.]

*"Now the feature I'm personally most proud of."*

**"The Fraud and Scam Detector."**

*"This is a real problem. Not a hypothetical one."*

**"Every day, crores of Indians receive WhatsApp messages like: 'The government is giving ₹50,000 to all farmers — apply now by clicking this link.' Or: 'Send your Aadhaar number to receive your MGNREGA payment.' These messages destroy lives."**

*"We built Saarthi's scam detector to fight this."*

[Walk through the 3 layers]

**"Layer one is scam signature detection. Pattern matching on red flags — requests for OTP, Aadhaar, direct money transfers, unrealistic benefit amounts, chain-forward language. If we see those, we flag immediately."**

*"Layer two is RAG fact-checking. We search our official PDF corpus for facts relevant to the claim. If a message says PM-KISAN gives ₹50,000 a year, we find the actual PM-KISAN guidelines in our vector database, which say ₹6,000. We put that in front of GPT-4o."*

**"Layer three is structured LLM reasoning. GPT-4o returns a JSON response with: a verdict — Authentic, Fake, or Suspicious — a confidence score, a plain-language reasoning, and an official reference."**

*"The verdict card is shown in the user's language. And — this is a feature I love — you can click 'Listen' and it reads the entire verdict aloud, in your language, using the browser's text-to-speech engine."*

**"This feature works across all three channels. Text on the web. Images on WhatsApp — we OCR the image with GPT-4o Vision and then scam-check the extracted text. PDFs on WhatsApp get extracted and checked. And voice callers can describe a suspicious scheme they heard about."**

---

## SLIDE 7 — Omnichannel Access
⏱️ *~60 seconds*

*"Let me zoom out and talk about access for a moment — because this is central to what we built."*

*"The web dashboard is powerful. It's got all the features. But it assumes you have a laptop or a decent smartphone and internet. That's not most of India."*

**"So we built the WhatsApp bot."**

*"WhatsApp has 500 million users in India. Farmers in villages use it. Senior citizens use it. It doesn't require downloading anything new. You can send text, photos, or PDFs — and Saarthi handles all of them. It auto-detects the language from your message. It runs the scheme recommender through a step-by-step conversation. It checks documents for scams before explaining them."*

**"And then we built the voice helpline."**

*"This is for feature phone users — people who don't even have a smartphone. They call a number. They speak their question in their language. Twilio transcribes their speech. Saarthi runs the query through the RAG engine. And it speaks the answer back — in their language, using Amazon Polly's localized voices."*

*"No app. No internet browser. Just a phone call."*

**"That's what omnichannel means for us — it's not a marketing term. It's the difference between a product that helps 1,000 people and one that helps 100 million."**

---

## SLIDE 8 — PDF Verification Gate
⏱️ *~45 seconds*

*"Quick technical note on a security feature we're really proud of."*

**"When a PDF is uploaded — whether through the web app or sent via WhatsApp — Saarthi doesn't just blindly ingest it into the knowledge base. That would be a massive vulnerability."**

*"Imagine a scammer crafting a PDF that says 'PM-KISAN gives ₹1 lakh per year — verified by Government of India.' If Saarthi blindly added that to its knowledge base, it would start telling citizens that misinformation as fact."*

**"We call this a data poisoning attack. And we built a gate against it."**

*"Every PDF goes through the scam detector first. If the verdict is Fake or Suspicious, the file is immediately deleted from disk — never added to the corpus. If it's Authentic, it's kept and the FAISS index is re-loaded."*

*"This is not something most chatbots think about. We did."*

---

## SLIDE 9 — Technical Architecture
⏱️ *~45 seconds*

[Point to the diagram as you speak]

*"Here's the full picture."*

*"Single FastAPI backend on port 8000. Three frontend surfaces — the React web UI, the Twilio WhatsApp webhook, and the Twilio Voice TwiML endpoints. All of them hit the same backend."*

*"The backend has a shared RAG engine instance — FAISS vector database, built from our official PDF corpus. Queries go through LangChain, embeddings from OpenAI, reasoning from GPT-4o."*

**"The frontend is React + Vite + TailwindCSS. We use Radix UI primitives for accessibility. We paid special attention to font rendering — we import Noto Sans variants for all 8 Indic scripts, so Gujarati, Punjabi, Malayalam — they all render correctly, no question marks."**

*"Ngrok tunnels the backend during development for Twilio webhooks."*

*"It's a clean, monorepo-style setup. Backend and frontend are separate concerns. Channels are plug-and-play through the API."*

---

## SLIDE 10 — Live Demo
⏱️ *~90 seconds (actual demo time)*

[This section is live — use the script as a guide, not a word-for-word read]

**"Alright — let me show you this in action."**

*"I'm going to go through the three main features quickly."*

[Open browser. Navigate to localhost:5173]

*"This is the Saarthi web dashboard. When you first land, you pick your language."*

[Select Hindi]

*"I'm going to pick Hindi, because I want to show you Indic script rendering."*

[Navigate to Chat]

*"I'll type: 'PM Kisan क्या है?' — 'What is PM Kisan?' in Hindi."*

[Wait for response]

**"Notice — the answer comes back in Hindi. It's not translated by some hack — it's generated in Hindi. And at the bottom, you can see the source document and page number it was retrieved from."**

[Navigate to Find My Schemes]

*"Now — Find My Schemes. I'll fill in: Farmer, All India, ₹1.2 lakh income, 2 acres, age 42."*

[Wait for results]

**"And here are the matched schemes — PM-KISAN, PMFBY, Soil Health Card, KCC — each with its benefit and how-to-apply steps, in Hindi."**

[Navigate to Scam Detector]

*"And finally — the scam detector. Let me paste a fake message: 'Government is giving ₹2 lakh under PM Kisan, click here to apply.'"*

[Click verify]

**"Verdict: Fake. Confidence: 95%. Reasoning cites the actual amount from official documents. And if I click Listen — it reads that back in Hindi."**

*"That's Saarthi."*

---

## SLIDE 11 — Impact & Reach
⏱️ *~30 seconds*

*"The numbers behind this:"*

**"10 Indian languages. 3 channels. 22 government schemes with eligibility logic. 6 official PDF sources in the knowledge base. 3 layers of scam detection. 8 Indic scripts rendered without visual glitches."**

*"The target: India's 900 million citizens who are currently underserved by digital government services."*

**"The farmer who doesn't know he's eligible for PM-KISAN. The widow who got scammed by a fake MGNREGA message. The young student who can't navigate MSME schemes in English. Saarthi is for all of them."**

---

## SLIDE 12 — Roadmap
⏱️ *~30 seconds*

*"We're submitting this as a hackathon project, but we're serious about where it can go."*

*"State-level scheme filtering. Authenticated user profiles. Admin dashboard. Offline-first mode for low connectivity."*

**"And the longer vision — a mobile app with camera-first document capture. Partnerships with the CSC network — Common Service Centers that already exist in every block of India. Direct DigiLocker API integration. An IVR helpline that works from a 2G feature phone."**

*"The foundation is built. The architecture is scalable. The need is real."*

---

## SLIDE 13 — Closing
⏱️ *~30 seconds*

[Slow down. Make eye contact.]

**"Saarthi means charioteer. A trusted guide."**

*"In the Mahabharata, Saarthi was Krishna — who guided Arjuna through the most complex moral and political terrain of his time."*

*"We built Saarthi to guide everyday Indian citizens through the complexity of government — so they can access what's rightfully theirs, in the language they speak, on the device they have."*

**"No citizen should have to navigate this alone."**

[Pause]

*"Thank you."*

[Smile. That's it.]

---

---

## 🔧 QUICK-REFERENCE: Common Questions & Answers

**Q: Why not just use a plain chatbot without RAG?**
> A: Without RAG, the LLM answers from pretrained knowledge which can be outdated or hallucinated. RAG grounds every answer in the official government documents we've loaded — with source citations. It's the difference between a rumor and a verified fact.

**Q: How do you handle languages the LLM isn't trained on well?**
> A: We rely on GPT-4o's multilingual capabilities which are very strong for Indian languages. For scheme recommendation translations, we do a single batch call with explicit language instructions, and use `ensure_ascii=False` to preserve Indic Unicode. For the frontend, we've built a full translation map (`translations.js`) for all UI text across all 10 languages — so even the buttons and labels are localized.

**Q: Can anyone poison the RAG database by uploading fake PDFs?**
> A: No — every uploaded PDF goes through the scam detector first. If it's flagged as Fake or Suspicious, it's deleted immediately and never added to the corpus. Only Authentic documents get ingested.

**Q: What happens if there's no internet / OpenAI is down?**
> A: Currently Saarthi relies on OpenAI's API. The hardcoded scheme fallback data in `scheme_recommender.py` means scheme recommendations still work partially. One of our roadmap items is an offline-compatible local LLM option.

**Q: How is this different from MyScheme.gov.in?**
> A: MyScheme is English-first, search-based, and requires digital literacy. Saarthi is conversational, fully multilingual, works on WhatsApp and voice calls, can read and verify documents, and actively detects scams. We're complementary to government efforts, not competing.

**Q: How did you handle Indic script rendering?**
> A: The default Inter font doesn't support Indic scripts. We import Noto Sans variants for all 8 Indic scripts (Devanagari, Tamil, Telugu, Bengali, Gujarati, Gurmukhi, Malayalam, Kannada) from Google Fonts. The Tailwind `font-sans` stack falls back to the appropriate Noto variant for any character Inter can't render.

---

*End of Presenter Script*
