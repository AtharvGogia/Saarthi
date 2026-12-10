# Saarthi

Saarthi is a multilingual guide to Indian government schemes for rural citizens. It does two things:

- **Chat:** ask a question about a scheme in English or one of nine Indian languages and get a short, simple answer drawn from official scheme documents, with the source shown.
- **Find My Schemes:** answer a few questions (occupation, state, income, age, land, gender, ration card) and get the schemes that fit you, with benefits, how to apply, documents needed and the source of every fact.

Supported languages: English, Hindi, Tamil, Telugu, Bengali, Marathi, Kannada, Gujarati, Punjabi and Malayalam. Speech input and read-aloud use the browser's built-in speech features.

Built by [Atharv Gogia](https://github.com/AtharvGogia), [Kunal Krishna](https://github.com/kunal12krishna) and [Arnav Shrivastava](https://github.com/Arnav-Shrivastava). This repository continues the original Saarthi ([kunal12krishna/Saarthi](https://github.com/kunal12krishna/Saarthi), live at [saarthi-zvd.pages.dev](https://saarthi-zvd.pages.dev/)).

---

## How it works

```
sources/manifest.yaml ─► sync_sources.py ─► data/schemes/<scheme>/*.pdf|*.txt   official documents
                                              │
                         build_index.py ◄─────┤                                  search index (data/index/)
                                              │
              data/structured/<scheme>.json ◄─┘  verified facts per scheme, each with a quote + page
              data/structured/i18n/*.json        card text translated offline (translate_records.py)

frontend (React + Vite) ──HTTP──► backend (FastAPI)
                                    ├─ /chat       facts + document search + language model
                                    ├─ /recommend  rules over the verified records (no model call)
                                    └─ /health
```

- **Documents.** `sources/manifest.yaml` lists official documents (guidelines, FAQs, government notices) for every scheme. `sync_sources.py` downloads them into `data/schemes/`, skips unchanged files and archives replaced versions in `sources/archive/`.
- **Verified records.** `data/structured/<scheme>.json` holds each scheme's eligibility rules, benefits, how to apply, documents and exclusions. Every value carries a verbatim quote and page from the source; `verify_structured.py` checks that each quote really is in the cited document. Eligibility rules are either set, marked as explicitly open, or marked as not stated in the documents. `REVIEW.md` and `REPORT.md` in that folder record how the records were reviewed.
- **Search index.** `build_index.py` splits the documents into chunks, embeds them (`baai/bge-m3` via OpenRouter by default; the same model runs locally with `EMBED_PROVIDER=local`) and saves a FAISS index to `data/index/`. Embeddings are cached by content, so a rebuild after a sync only embeds changed text. The server loads the saved index at startup in a few seconds.
- **Chat.** Each question is first rewritten into a standalone English search query and matched to the schemes it is about (follow-ups like "I am a teacher" stay on the scheme being discussed). The answer model then gets the verified facts for those schemes plus the most relevant document passages, and must answer only from them. If they do not cover the question, Saarthi says so and points to a CSC, bank or helpline; it never answers from the model's own memory.
- **Recommender.** Pure rules over the verified records. A scheme is a strong match only when a rule about *who it is for* (occupation, land ownership, gender, BPL status) fits the user; limits such as income or age can only rule a scheme out. Schemes whose documents do not say who they target are listed separately as "also worth checking". Conditions the form cannot check (for example caste category) are shown as "please confirm". Card text comes pre-translated, so there is no model call at request time.
- **Models.** Any OpenAI-compatible endpoints, set in `backend/.env`. Defaults: `nvidia/nemotron-3.5-bolt-e4b` on NVIDIA NIM for query rewriting, `deepseek/deepseek-v4.1-flash` on OpenRouter for chat answers and offline translation, `baai/bge-m3` on OpenRouter for search. A local Ollama server, a self-hosted NIM or a local embedding model (`EMBED_PROVIDER=local`) also work.

## Setup

Prerequisites: Python 3.10+, Node.js 18+, an NVIDIA NIM API key (build.nvidia.com) and an OpenRouter API key.

On Windows, run `install.bat`, check the keys in `backend/.env`, then run `start.bat`. Manually:

```bash
# Backend
cd backend
python -m venv .venv && .venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                                 # then set LLM_API_KEY and OPENROUTER_API_KEY
python sync_sources.py                               # download the scheme documents
python build_index.py                                # build the search index (about a minute)
uvicorn main:app --reload                            # http://localhost:8000

# Frontend
cd frontend
npm install
cp .env.example .env                                 # VITE_API_BASE_URL, defaults to localhost:8000
npm run dev                                          # http://localhost:5173
```

If the index is missing or out of date, the backend builds it on startup.

### Configuration

`backend/.env` (see `.env.example`)

| Variable | Purpose | Default |
|---|---|---|
| `LLM_BASE_URL` | OpenAI-compatible endpoint for query rewriting | `https://integrate.api.nvidia.com/v1` |
| `LLM_API_KEY` | API key for that endpoint | required |
| `LLM_MODEL` | Model id | `nvidia/nemotron-3.5-bolt-e4b` |
| `ANSWER_LLM_MODEL` | Model for chat answers and translation; empty = use `LLM_MODEL` | `deepseek/deepseek-v4.1-flash` |
| `ANSWER_LLM_BASE_URL` | Endpoint for the answer model | `https://openrouter.ai/api/v1` |
| `ANSWER_LLM_REASONING_EFFORT` | `minimal`, `low`, `medium` or `high` | `low` |
| `EMBED_PROVIDER` | `openrouter` or `local` | `openrouter` |
| `EMBED_MODEL` | Embedding model (changing it means rebuilding the index) | `baai/bge-m3` |
| `OPENROUTER_API_KEY` | Key for OpenRouter (answers, embeddings) | required |
| `ALLOWED_ORIGINS` | Comma-separated frontend origins for CORS | `*` |
| `PORT` | Port when run with `python main.py` | `8000` |

Abuse protection. Chat calls paid models, so it is rate limited. Limits are kept in memory, per server instance. Too many requests get `429`, and a full daily cap or a busy server gets `503`. Also set a monthly spend limit on the OpenRouter key itself.

| Variable | Purpose | Default |
|---|---|---|
| `CHAT_PER_MINUTE` / `CHAT_PER_HOUR` | Chat requests per client IP | `8` / `60` |
| `RECOMMEND_PER_MINUTE` | Recommender requests per client IP | `30` |
| `DAILY_CHAT_LIMIT` | Chat answers per day for the whole server, a ceiling on model spend | `3000` |
| `MAX_CONCURRENT_CHATS` | Model calls running at once | `8` |
| `MAX_MESSAGE_CHARS` / `MAX_BODY_BYTES` | Input size limits | `1000` / `32000` |
| `PROXY_MODE` | Where the client IP comes from: `none` (socket address), `cloudrun` (the entry Google appends to `X-Forwarded-For`; client-supplied entries are ignored) or `cloudflare` (`CF-Connecting-IP`, only when the origin is reachable through Cloudflare alone) | `none` |

`frontend/.env`

| Variable | Purpose | Default |
|---|---|---|
| `VITE_API_BASE_URL` | Backend URL | `http://localhost:8000` |

## Deployment

Live at https://saarthi.atharvgogia.in: the frontend and an `/api` proxy on a Cloudflare Worker, the backend on Google Cloud Run (Mumbai), and a weekly refresh job started by a second Worker. See [deploy/README.md](deploy/README.md) for the setup, costs and common tasks.

## Keeping the data current

```bash
python backend/sync_sources.py              # sync all documents (--only pmfby for one scheme, --dry-run to check)
python backend/build_index.py               # re-embed changed text and save the index
python backend/verify_structured.py         # check every quote in the verified records
python backend/translate_records.py         # translate new or changed card text
```

The sync uses conditional requests, so unchanged documents are not downloaded again. It exits with code 1 if any document failed, keeping the previous copy. Run it on a schedule from a machine in India; some government sites are unreliable from outside the country. To add a source, add an entry to `sources/manifest.yaml` (the file explains each field) and run the sync.

When a scheme's documents change, its record in `data/structured/` should be re-extracted and reviewed. `verify_structured.py` must pass before the records are used.

## API

### `POST /chat`

Form fields: `message`, `language` (default `English`), `session_id` (keeps a short chat history per browser tab).

```json
{
  "user_message": "...",
  "language": "Hindi",
  "saarthi_response": "...",
  "sources": [{ "filename": "pm-kisan-faq.pdf", "page": 2, "snippet": "...", "url": "https://..." }],
  "grounded": true,
  "schemes": ["pm_kisan"]
}
```

`grounded` is `false` when the documents did not cover the question. `schemes` lists the schemes the answer is about.

### `POST /chat/stream`

Same form fields as `/chat`, answered as server-sent events while the answer is written. The frontend uses this and falls back to `/chat` if the stream cannot start. One `data: <json>` line per event:

```
{"type": "sources", "sources": [...], "schemes": ["pm_kisan"]}
{"type": "delta", "text": "..."}
{"type": "done", "answer": "...", "grounded": true}
{"type": "error", "message": "..."}
```

### `POST /recommend`

JSON body (`gender` and `bpl` are optional; `bpl: null` means "don't know"):

```json
{ "occupation": "farmer", "income": 200000, "state": "Bihar", "land_size": 2, "age": 45,
  "gender": "female", "bpl": null, "language": "Hindi" }
```

Occupations: `farmer`, `fisher`, `allied` (animal husbandry, dairy and similar), `labour`, `student`, `msme`, `other`. Returns `schemes` (each with `match` = `strong` or `possible`, benefit, how to apply, documents, `needs_confirmation` and `citations`), `count` and `profile_summary`.

### `GET /health`

Returns `{ "status": "ok", "documents_loaded": true }`.

## Repository layout

```
backend/
  main.py                 API
  rag_engine.py           chat: query rewriting, retrieval, grounded answers
  scheme_recommender.py   eligibility matching over the verified records
  llm.py                  model clients (reads backend/.env)
  embeddings.py           embedding client (API or local)
  build_index.py          builds and saves the search index
  sync_sources.py         downloads official documents listed in sources/manifest.yaml
  verify_structured.py    checks the verified records against their sources
  translate_records.py    translates card text into the UI languages
frontend/src/
  App.jsx                 navigation between landing, language, chat and scheme finder
  components/             LandingPage, LanguageSelect, ChatInterface, SchemeRecommender, cards
  lib/                    translations, API settings
sources/
  manifest.yaml           official document list
  manifest.lock.json      last sync results
  archive/                replaced document versions (not indexed)
data/
  schemes/                synced documents
  structured/             verified scheme records, review notes, translations (i18n/)
  index/                  built search index (not committed)
```

## Tests

```bash
pip install -r backend/requirements-dev.txt
python -m pytest tests -q             # offline: recommender, records and quotes, translations, abuse limits
python backend/eval_chat.py           # live: multilingual chat questions against a running backend
```

`eval_chat.py` sends about 33 questions with a pause between them to stay under the chat rate limit, so it takes about five minutes. Cases are in `tests/chat_cases.json`.

## Known limitations

- The verified records were extracted with a language model, cross-checked by a second model and spot-checked by hand. Eligibility rules should still be reviewed by a person before relying on them.
- PMKVY is covered by its 4.0 guidelines; a later approval period is not yet in the sources.
- The form groups artisans and street vendors under small business, so PM Vishwakarma and PM SVANidhi are both suggested to either. Pregnancy and self-help-group membership are not asked, so PMMVY and Lakhpati Didi show these as conditions to confirm.
- Chat answers take roughly 5 to 15 seconds because the answer model reasons before replying.
- Chat history is kept in memory and is lost when the backend restarts.

## Credits

| | |
|---|---|
| [Atharv Gogia](https://github.com/AtharvGogia) | Original Saarthi; this version: verified scheme records, chat and recommender rebuild, document sync |
| [Kunal Krishna](https://github.com/kunal12krishna) | Original Saarthi |
| [Arnav Shrivastava](https://github.com/Arnav-Shrivastava) | Original Saarthi |
