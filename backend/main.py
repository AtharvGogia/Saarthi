import os
from contextlib import asynccontextmanager
from collections import OrderedDict

import uvicorn
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Form, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()

from rag_engine import rag_engine  # noqa: E402  (needs the .env values loaded first)
from scheme_recommender import recommend_schemes  # noqa: E402
from security import (  # noqa: E402
    BUSY_MESSAGE, BodySizeLimitMiddleware, acquire_chat_slot, chat_guard, check_language,
    check_message, clean_session_id, recommend_guard, release_chat_slot,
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
        }
    except Exception as e:
        print(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail="Could not answer right now. Please try again.")
    finally:
        release_chat_slot()


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), reload=True)
