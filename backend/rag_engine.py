"""Chat answers grounded in the verified scheme records and the official documents.

Per question:
1. Rewrite it into a standalone English search query and spot which schemes it
   is about (one small LLM call; handles any language and follow-ups like "this").
2. Retrieve document passages for that query, preferring the spotted schemes.
3. Answer only from the verified record facts and those passages. If they do not
   cover the question, say so and point to a CSC or helpline. The model is never
   asked to answer from its own memory.
"""
import json
import os
import re
from pathlib import Path

from build_index import ROOT, _doc_urls, build, load_saved
from llm import clean_output, make_answer_llm, make_llm

STRUCTURED_DIR = ROOT / "data" / "structured"
# Records whose documents live in a differently named folder under data/schemes.
RECORD_FOLDER = {"ignoaps": "nsap", "widow_pension": "nsap"}
NOT_FOUND = "[NOT_FOUND]"
NO_SEARCH_MESSAGE = "I could not search the official documents right now. Please try again in a moment."
MAX_SCHEMES_PER_QUESTION = 3

REWRITE_PROMPT = """You prepare search queries for a helpdesk about Indian government welfare schemes.

Known schemes (id: name):
{scheme_list}

Conversation so far:
{chat_history}

Latest user message (may be in any Indian language or Hinglish):
{question}

If the latest message replies to something Saarthi just asked (for example it gives the user's job, age, land or income), it is about the SAME scheme as before: write the query as an eligibility question for that scheme, e.g. "Is a government school teacher eligible for PM-KISAN?".

Return ONLY a JSON object, no other text:
{{"query": "<the latest message as one standalone English search query; replace words like 'this' or 'it' with the scheme or topic from the conversation>",
  "schemes": [<ids from the list above that the message is about, most relevant first; [] if none or unclear>],
  "follow_up": <true if the message continues the scheme already being discussed (answers Saarthi's question, adds personal details, asks "what if..."); false if it starts a new topic>}}"""

ANSWER_PROMPT = """You are Saarthi, a kind and patient helper for rural citizens of India who want to understand government schemes. The person may be a farmer, a daily-wage worker or someone with little formal education.

FACTS YOU MAY USE (nothing else):
Verified scheme facts:
{record_facts}

Passages from official documents:
{context}

Conversation so far:
{chat_history}

Question: {question}

Rules:
1. Use ONLY the facts and passages above. Never add amounts, dates, limits or rules from your own memory. Copy numbers exactly as written.
2. Eligibility questions ("can I get...", "am I eligible...", "will I get..."): answer them from the eligibility facts, exclusions and benefits above. Compare what the user has told you (see the conversation) with each condition. Tell them which conditions they already meet, then ask only for the missing ones, one or two at a time. Say clearly "you look eligible" or "you are not eligible because..." only once you have the facts. A condition the documents do not mention is not a reason to refuse.
3. Only if the facts and passages say NOTHING about what was asked (wrong scheme, or a detail that is simply not there), start your reply with {not_found} and then, in {language}, say briefly that you could not find this in the official documents and suggest asking at the nearest Common Service Centre (CSC), bank or the scheme helpline if one is listed above.
   If the message is only a greeting, thanks or small talk with no question about a scheme, also start your reply with {not_found}, then reply warmly in one or two short sentences in {language} and say you can help with questions about government schemes. However, a message that answers Saarthi's previous question or gives personal details (age, land, income, occupation, state, family) is NOT small talk — even if it starts with thanks, ji, or ok — and must be answered normally with no {not_found} marker.
4. Use very simple, everyday words and short sentences. No jargon. Warm and respectful tone.
5. Give application steps (Step 1, Step 2...) only when the user wants to apply or is eligible.
6. Answer in {language}.

Answer in {language}:"""


def _history_text(chat_history: list | None, turns: int = 6) -> str:
    lines = []
    for msg in (chat_history or [])[-turns:]:
        role = "User" if msg["type"] == "user" else "Saarthi"
        lines.append(f"{role}: {msg['text'][:600]}")
    return "\n".join(lines) or "(none)"


def _strip_marker(answer: str) -> str:
    return answer.replace(NOT_FOUND, "").strip()


def _marker_prefix_length(text: str) -> int:
    """Length of the longest end of `text` that could be the start of NOT_FOUND."""
    for size in range(min(len(NOT_FOUND) - 1, len(text)), 0, -1):
        if NOT_FOUND.startswith(text[-size:]):
            return size
    return 0


def _parse_json(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except ValueError:
        return {}


def _load_records() -> dict[str, dict]:
    records = {}
    for path in sorted(STRUCTURED_DIR.glob("*.json")):
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
            records[rec["id"]] = rec
        except (OSError, ValueError, KeyError) as e:
            print(f"Skipping structured record {path.name}: {e}")
    return records


def _field_items(value) -> list[dict]:
    if isinstance(value, list):
        return [v for v in value if isinstance(v, dict) and v.get("value") not in (None, "", [])]
    if isinstance(value, dict) and value.get("value") not in (None, "", []):
        return [value]
    return []


class RagEngine:
    def __init__(self):
        self.vector_db = None
        self.llm = make_answer_llm()
        self.rewriter = make_llm(temperature=0.0, max_tokens=200)
        self.records = _load_records()
        self.urls = {Path(p).name: v.get("url") for p, v in _doc_urls().items()}
        self.scheme_list = "\n".join(
            f"{rid}: {r.get('name', rid)} ({r.get('full_name', '')})" for rid, r in self.records.items()
        )

    # -- startup ---------------------------------------------------------------
    def load_documents(self) -> bool:
        """INDEX_LOAD_ONLY=1 (production): load the shipped index and fail fast if it is
        missing. Otherwise build or refresh it from data/schemes first."""
        if os.getenv("INDEX_LOAD_ONLY") == "1":
            self.vector_db = load_saved()
            return True
        try:
            self.vector_db = build(verbose=True)
            return True
        except Exception as e:
            print(f"Search index unavailable: {e}")
            return False

    # -- helpers ---------------------------------------------------------------
    def _run(self, llm, template: str, **values) -> str:
        return clean_output(llm.invoke(template.format(**values)).content)

    def _rewrite(self, question: str, history: str) -> tuple[str, list[str], bool]:
        try:
            out = _parse_json(self._run(
                self.rewriter, REWRITE_PROMPT,
                scheme_list=self.scheme_list, chat_history=history, question=question,
            ))
        except Exception as e:
            print(f"Query rewrite failed: {e}")
            out = {}
        query = out.get("query") if isinstance(out.get("query"), str) and out["query"].strip() else question
        schemes = [s for s in out.get("schemes", []) if isinstance(s, str) and s in self.records]
        return query.strip(), schemes[:MAX_SCHEMES_PER_QUESTION], out.get("follow_up") is True

    def _retrieve(self, query: str, scheme_ids: list[str], k: int = 6):
        hits = self.vector_db.similarity_search(query, k=24)
        if not scheme_ids:
            return hits[:k]
        folders = {RECORD_FOLDER.get(s, s) for s in scheme_ids}
        preferred = [d for d in hits if d.metadata.get("scheme") in folders]
        others = [d for d in hits if d.metadata.get("scheme") not in folders]
        return (preferred + others[: max(0, 2 - len(preferred))])[:k] if preferred else hits[:k]

    def _record_facts(self, scheme_ids: list[str]) -> tuple[str, list[dict]]:
        blocks, citations = [], []
        for sid in scheme_ids:
            rec = self.records[sid]
            lines = [f"## {rec.get('name', sid)} — {rec.get('full_name', '')}"]
            if rec.get("status") and rec["status"] != "active":
                lines.append(f"Status: {rec['status']}")
            for field, value in rec.get("fields", {}).items():
                for item in _field_items(value):
                    page = f" p.{item['page']}" if item.get("page") else ""
                    lines.append(f"- {field.replace('_', ' ')}: {item['value']} (source: {item.get('doc')}{page})")
                    if field in ("summary", "benefit", "who_is_eligible") and item.get("doc"):
                        citations.append({
                            "filename": item["doc"],
                            "page": item.get("page"),
                            "snippet": (item.get("quote") or "")[:200].replace("\n", " "),
                            "url": self.urls.get(item["doc"]),
                        })
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks) or "(none)", citations

    def _prepare(self, question: str, language: str, chat_history: list | None) -> dict:
        """Everything before the answer call: rewrite, facts and retrieval.
        `prompt` is None when there is nothing to answer from."""
        history = _history_text(chat_history)
        search_query, scheme_ids, follow_up = self._rewrite(question, history)
        # A follow-up ("I am a teacher", "what if my pension is 8000?") is checked
        # against the scheme already being discussed, and only that scheme: extra
        # schemes in the context distract the model from the conditions that matter.
        previous = next((m.get("schemes") for m in reversed(chat_history or [])
                         if m.get("type") == "saarthi" and m.get("schemes")), [])
        if follow_up and previous and previous[0] in self.records:
            # Keep at most one newly named scheme, so "OK, and the old-age pension?"
            # still reaches IGNOAPS while the earlier scheme stays in view.
            scheme_ids = [previous[0]] + [s for s in scheme_ids if s != previous[0]][:1]
        record_facts, citations = self._record_facts(scheme_ids)

        docs = []
        if self.vector_db is not None:
            try:
                docs = self._retrieve(search_query, scheme_ids)
            except Exception as e:
                print(f"Search failed: {e}")
        context = "\n\n".join(
            f"[{d.metadata.get('filename')}"
            + (f" p.{d.metadata['page']}" if d.metadata.get("page") else "")
            + f"]\n{d.page_content}"
            for d in docs
        ) or "(none)"

        prompt = None
        if record_facts != "(none)" or docs:
            prompt = ANSWER_PROMPT.format(
                record_facts=record_facts, context=context, chat_history=history,
                question=question, language=language, not_found=NOT_FOUND,
            )
        return {"prompt": prompt, "schemes": scheme_ids, "citations": citations, "docs": docs}

    @staticmethod
    def _sources(citations: list[dict], docs: list) -> list[dict]:
        sources, seen = [], set()
        for item in citations + [
            {
                "filename": d.metadata.get("filename") or "Official document",
                "page": d.metadata.get("page"),
                "snippet": d.page_content[:200].strip().replace("\n", " "),
                "url": d.metadata.get("url"),
            }
            for d in docs
        ]:
            key = (item["filename"], item["page"])
            if key not in seen:
                seen.add(key)
                sources.append(item)
        return sources[:6]

    # -- main entries -----------------------------------------------------------
    def query(self, question: str, language: str = "English", chat_history: list | None = None) -> dict:
        prepared = self._prepare(question, language, chat_history)
        if prepared["prompt"] is None:
            return {"answer": NO_SEARCH_MESSAGE, "sources": [], "grounded": False}

        try:
            answer = clean_output(self.llm.invoke(prepared["prompt"]).content)
        except Exception as e:
            print(f"Answer generation failed: {e}")
            return {
                "answer": "I could not process your question right now. Please try again in a moment.",
                "sources": [], "grounded": False,
            }

        scheme_ids = prepared["schemes"]
        if NOT_FOUND in answer:
            return {"answer": _strip_marker(answer), "sources": [], "grounded": False,
                    "schemes": scheme_ids}
        sources = self._sources(prepared["citations"], prepared["docs"])
        return {"answer": answer, "sources": sources, "grounded": True, "schemes": scheme_ids}

    def query_stream(self, question: str, language: str = "English", chat_history: list | None = None):
        """Same answer as query(), as events: one `sources`, any number of `delta`,
        then one `done`. Raises if the model call fails or returns nothing.

        `grounded` is only known at the end, so the sources sent first must be shown
        only if `done` says the answer is grounded."""
        prepared = self._prepare(question, language, chat_history)
        if prepared["prompt"] is None:
            yield {"type": "sources", "sources": [], "schemes": []}
            yield {"type": "done", "answer": NO_SEARCH_MESSAGE, "grounded": False}
            return

        yield {"type": "sources", "sources": self._sources(prepared["citations"], prepared["docs"]),
               "schemes": prepared["schemes"]}

        full, sent, not_found = "", 0, False
        deltas = self.llm.stream(prepared["prompt"])
        try:
            for delta in deltas:
                full += delta
                if not_found:
                    continue
                text = full.lstrip()
                if NOT_FOUND in text:
                    not_found = True
                    continue
                # Hold back an ending that may turn out to be the start of the marker,
                # and trailing spaces so the deltas add up to the final answer.
                ready = text[:len(text) - _marker_prefix_length(text)].rstrip()
                if len(ready) > sent:
                    yield {"type": "delta", "text": ready[sent:]}
                    sent = len(ready)
        finally:
            deltas.close()

        answer = full.strip()
        if not_found:
            yield {"type": "done", "answer": _strip_marker(answer), "grounded": False}
            return
        if not answer:
            raise RuntimeError("The model returned an empty answer.")
        if len(answer) > sent:  # held back in case it was the marker; it was not
            yield {"type": "delta", "text": answer[sent:]}
        yield {"type": "done", "answer": answer, "grounded": True}


rag_engine = RagEngine()
