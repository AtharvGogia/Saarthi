import json
import os
from contextlib import asynccontextmanager
from collections import OrderedDict

import uvicorn
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel
from starlette.concurrency import iterate_in_threadpool

load_dotenv()

from rag_engine import rag_engine  # noqa: E402  (needs the .env values loaded first)
from scheme_recommender import recommend_schemes  # noqa: E402
import tts  # noqa: E402
from security import (  # noqa: E402
    BUSY_MESSAGE, BodySizeLimitMiddleware, acquire_chat_slot, acquire_tts_slot, chat_guard,
    check_language, check_message, clean_session_id, client_ip, recommend_guard,
    release_chat_slot, release_tts_slot, tts_guard,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Loads data/index/ (built by `python backend/build_index.py`); rebuilds only if stale.
    if rag_engine.load_documents():
        print(f"Index ready: {len(rag_engine.vector_db.docstore._dict)} chunks, "
              f"{len(rag_engine.records)} verified scheme records.")
    else:
        print("Search index unavailable. Run sync_sources.py, then build_index.py.")
    yield


app = FastAPI(
    title="Saarthi API",
    description="Multilingual guide to Indian government schemes",
    lifespan=lifespan,
)

# Comma-separated list of frontend origins, e.g. "https://saarthi.example.in".
_origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
app.add_middleware(BodySizeLimitMiddleware)

# ---------------------------------------------------------------------------
# Chat history, kept in memory per browser session (lost on restart).
# ---------------------------------------------------------------------------
MAX_SESSIONS = 5000
MAX_TURNS = 10
chat_histories: "OrderedDict[str, list[dict]]" = OrderedDict()


def get_history(session_id: str) -> list[dict]:
    history = chat_histories.pop(session_id, [])
    chat_histories[session_id] = history  # mark as most recently used
    while len(chat_histories) > MAX_SESSIONS:
        chat_histories.popitem(last=False)
    return history


def add_to_history(session_id: str, text: str, role: str, schemes: list[str] | None = None) -> None:
    history = get_history(session_id)
    history.append({"type": role, "text": text, "schemes": schemes or []})
    del history[:-MAX_TURNS]


@app.get("/")
async def root():
    return {"message": "Welcome to Saarthi API"}


@app.get("/health")
async def health():
    return {"status": "ok", "documents_loaded": rag_engine.vector_db is not None}


class RecommendRequest(BaseModel):
    occupation: str
    income: float = 0
    state: str = "All India"
    land_size: float = 0
    age: int = 25
    gender: str | None = None
    bpl: bool | None = None
    language: str = "English"


@app.post("/recommend", dependencies=[Depends(recommend_guard)])
async def recommend(req: RecommendRequest):
    """Personalised multilingual scheme recommendation."""
    req.language = check_language(req.language)
    try:
        profile = {
            "occupation": req.occupation.lower().strip(),
            "income": req.income,
            "state": req.state,
            "land_size": req.land_size,
            "age": req.age,
            "gender": req.gender,
            "bpl": req.bpl,
        }
        schemes = await run_in_threadpool(recommend_schemes, profile, req.language)
        return {
            "schemes": schemes,
            "count": len(schemes),
            "language": req.language,
            "profile_summary": (
                f"{req.occupation.title()}, {req.state}, "
                f"land: {req.land_size}ac, income: ₹{int(req.income):,}, age: {req.age}"
            ),
        }
    except Exception as e:
        print(f"Recommend error: {e}")
        raise HTTPException(status_code=500, detail="Could not build recommendations. Please try again.")


class TTSRequest(BaseModel):
    text: str
    language: str = "English"


@app.post("/tts", dependencies=[Depends(tts_guard)])
async def text_to_speech(req: TTSRequest, request: Request):
    """MP3 of a short text, for browsers without a voice for the language."""
    text = tts.normalize_text(req.text)
    if not text:
        raise HTTPException(status_code=400, detail="Nothing to read.")
    if len(text) > tts.MAX_TTS_CHARS or len(text.encode("utf-8")) > tts.MAX_TTS_BYTES:
        raise HTTPException(status_code=413, detail="Text is too long to read in one go.")
    if not acquire_tts_slot():
        raise HTTPException(status_code=503, detail=BUSY_MESSAGE)
    try:
        audio = await run_in_threadpool(
            tts.synthesize, text, check_language(req.language), client_ip(request),
        )
    except tts.TTSUnavailable as e:
        print(f"TTS unavailable: {e}")
        raise HTTPException(status_code=503, detail="Reading aloud is not available right now.")
    finally:
        release_tts_slot()
    return Response(content=audio, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=3600"})


@app.post("/chat", dependencies=[Depends(chat_guard)])
async def chat(
    message: str = Form(...),
    language: str = Form("English"),
    session_id: str = Form("anonymous"),
):
    message = check_message(message)
    language = check_language(language)
    session_id = clean_session_id(session_id)
    if not acquire_chat_slot():
        raise HTTPException(status_code=503, detail=BUSY_MESSAGE)
    try:
        history = list(get_history(session_id))
        result = await run_in_threadpool(rag_engine.query, message, language=language, chat_history=history)
        add_to_history(session_id, message, "user")
        add_to_history(session_id, result["answer"], "saarthi", result.get("schemes"))
        return {
            "user_message": message,
            "language": language,
            "saarthi_response": result["answer"],
            "sources": result.get("sources", []),
            "grounded": result.get("grounded", False),
            "schemes": result.get("schemes", []),
        }
    except Exception as e:
        print(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail="Could not answer right now. Please try again.")
    finally:
        release_chat_slot()


class _CleanupStreamingResponse(StreamingResponse):
    """Runs `cleanup` when the response ends. The body generator's own `finally`
    does not run if the client leaves before the first event is requested."""

    def __init__(self, content, cleanup, **kwargs):
        super().__init__(content, **kwargs)
        self.cleanup = cleanup

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.cleanup()


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@app.post("/chat/stream", dependencies=[Depends(chat_guard)])
async def chat_stream(
    message: str = Form(...),
    language: str = Form("English"),
    session_id: str = Form("anonymous"),
):
    """Same as /chat, sent as server-sent events while the answer is written."""
    message = check_message(message)
    language = check_language(language)
    session_id = clean_session_id(session_id)
    if not acquire_chat_slot():
        raise HTTPException(status_code=503, detail=BUSY_MESSAGE)

    events = None
    holding_slot = True

    def cleanup():  # safe to call twice; the slot is released exactly once
        nonlocal holding_slot
        if holding_slot:
            holding_slot = False
            try:
                if events is not None:
                    try:
                        events.close()  # stops the model call if the client left
                    except ValueError:
                        pass  # still running in its worker thread; it is dropped after its next chunk
            finally:
                release_chat_slot()

    async def body():
        schemes = []
        try:
            async for event in iterate_in_threadpool(events):
                if event["type"] == "sources":
                    schemes = event["schemes"]
                elif event["type"] == "done":
                    add_to_history(session_id, message, "user")
                    add_to_history(session_id, event["answer"], "saarthi", schemes)
                yield _sse(event)
        except Exception as e:
            print(f"Chat stream error: {e}")
            yield _sse({"type": "error", "message": "Could not answer right now. Please try again."})
        finally:
            cleanup()

    try:
        history = list(get_history(session_id))
        events = rag_engine.query_stream(message, language=language, chat_history=history)
        return _CleanupStreamingResponse(
            body(), cleanup, media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    except Exception as e:
        cleanup()
        print(f"Chat stream error: {e}")
        raise HTTPException(status_code=500, detail="Could not answer right now. Please try again.")


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), reload=True)
