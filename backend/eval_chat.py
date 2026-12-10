"""Live evaluation of the chat against a running server (calls real models).

    python backend/eval_chat.py                      # all cases, http://localhost:8000
    python backend/eval_chat.py --only hi_ ta_       # cases whose id contains these
    python backend/eval_chat.py --stream             # use /chat/stream instead of /chat
    python backend/eval_chat.py --strict-xfail       # known gaps count as failures

Cases live in tests/chat_cases.json. Exits 1 if any case fails.
The server allows 8 chat requests a minute and 60 an hour per IP, so keep the
default delay; a second full run within the hour may be rate limited.
"""
import argparse
import json
import re
import sys
import time
import unicodedata
import uuid
from pathlib import Path

import requests

CASES = Path(__file__).resolve().parents[1] / "tests" / "chat_cases.json"
RATE_LIMIT_WAIT = 61


def normalise(text: str) -> str:
    """NFC, lower case, native-script digits as 0-9, no commas inside numbers."""
    text = unicodedata.normalize("NFC", text or "")
    text = "".join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in text)
    return re.sub(r"(?<=\d),(?=\d)", "", text).casefold()


def mentions(answer: str, needle: str) -> bool:
    """`answer` must already be normalised. Numbers match whole: 3 is not in 2023 or 1.3."""
    needle = normalise(needle)
    start = r"(?<!\d)(?<!\d\.)" if needle[:1].isdigit() else ""
    end = r"(?!\.?\d)" if needle[-1:].isdigit() else ""
    return re.search(start + re.escape(needle) + end, answer) is not None


def check(turn: dict, reply: dict) -> list[str]:
    """Reasons the reply does not meet the turn's expectations (empty = pass)."""
    problems = []
    answer = normalise(reply.get("answer"))
    if not answer:
        return ["empty answer"]
    if "grounded" in turn and reply.get("grounded") is not turn["grounded"]:
        problems.append(f"grounded={reply.get('grounded')}, expected {turn['grounded']}")
    if turn.get("schemes"):
        got = reply.get("schemes")
        if got is None:
            problems.append("response has no 'schemes' field")
        elif missing := [s for s in turn["schemes"] if s not in got]:
            problems.append(f"schemes {got} missing {missing}")
    for group in turn.get("mentions", []):
        if not any(mentions(answer, word) for word in group):
            problems.append(f"answer mentions none of {group}")
    for word in turn.get("not_mentions", []):
        if mentions(answer, word):
            problems.append(f"answer must not mention {word!r}")
    if turn.get("refuses") and reply.get("grounded") is not False:
        if not any(mentions(answer, phrase) for phrase in turn["refuses"]):
            problems.append("did not refuse (grounded=true and no refusal phrase)")
    return problems


def read_stream(response: requests.Response) -> dict:
    reply = {}
    for line in response.iter_lines():
        if not line.startswith(b"data:"):
            continue
        event = json.loads(line[5:].decode("utf-8"))
        if event["type"] == "sources":
            reply["schemes"] = event.get("schemes")
        elif event["type"] == "done":
            reply.update(answer=event.get("answer"), grounded=event.get("grounded"))
        elif event["type"] == "error":
            raise RuntimeError(f"stream error: {event.get('message')}")
    if "answer" not in reply:
        raise RuntimeError("stream ended without a 'done' event")
    return reply


def ask(args, message: str, language: str, session_id: str) -> dict:
    url = args.base_url.rstrip("/") + ("/chat/stream" if args.stream else "/chat")
    # (None, value) makes requests send plain multipart form fields, encoded as UTF-8.
    fields = {"message": (None, message), "language": (None, language), "session_id": (None, session_id)}
    for attempt in (1, 2):
        with requests.post(url, files=fields, timeout=args.timeout, stream=args.stream) as response:
            if response.status_code in (429, 503) and attempt == 1:
                wait = RATE_LIMIT_WAIT if response.status_code == 429 else max(args.delay, 10)
                print(f"  HTTP {response.status_code}, retrying in {wait:.0f}s...", flush=True)
                time.sleep(wait)
                continue
            if response.status_code != 200:
                raise RuntimeError(f"HTTP {response.status_code}: {response.text[:200]}")
            if args.stream:
                return read_stream(response)
            body = response.json()
            return {"answer": body.get("saarthi_response"), "grounded": body.get("grounded"),
                    "schemes": body.get("schemes")}


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://localhost:8000", help="server address (default: %(default)s)")
    parser.add_argument("--delay", type=float, default=8, help="seconds between requests (default: %(default)s)")
    parser.add_argument("--timeout", type=float, default=180, help="seconds per request (default: %(default)s)")
    parser.add_argument("--cases", type=Path, default=CASES, help="cases file (default: tests/chat_cases.json)")
    parser.add_argument("--only", nargs="+", metavar="TEXT", help="run cases whose id contains any of these")
    parser.add_argument("--stream", action="store_true", help="use /chat/stream (server-sent events) instead of /chat")
    parser.add_argument("--strict-xfail", action="store_true", help="expected failures fail the run")
    parser.add_argument("--verbose", action="store_true", help="print every answer")
    return parser.parse_args()


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))["cases"]
    if args.only:
        cases = [c for c in cases if any(text in c["id"] for text in args.only)]
    if not cases:
        print("No cases selected.")
        return 1

    run, rows, first = uuid.uuid4().hex[:8], [], True
    for case in cases:
        # New session per case and per run: the server keeps history between requests.
        session_id = f"eval-{run}-{case['id']}"[:64]
        for number, turn in enumerate(case["turns"], 1):
            if not first:
                time.sleep(args.delay)
            first = False
            name = case["id"] + (f" [{number}]" if len(case["turns"]) > 1 else "")
            print(f"- {name}", flush=True)
            try:
                reply = ask(args, turn["message"], case["language"], session_id)
                problems = check(turn, reply)
            except requests.ConnectionError as error:
                print(f"Cannot reach {args.base_url}: {error}")
                return 1
            except (requests.RequestException, RuntimeError, ValueError) as error:
                reply, problems = {}, [str(error)]
            if args.verbose or problems:
                print(f"    Q: {turn['message']}\n    A: {(reply.get('answer') or '')[:500]}")
            if case.get("xfail"):
                status = "XFAIL" if problems else "XPASS"
            else:
                status = "FAIL" if problems else "PASS"
            rows.append((status, name, case["language"], "; ".join(problems)))

    width = max(len(row[1]) for row in rows)
    print(f"\n{'RESULT':<7} {'CASE':<{width}} {'LANGUAGE':<10} DETAILS")
    for status, name, language, details in rows:
        print(f"{status:<7} {name:<{width}} {language:<10} {details}")
    counts = {s: sum(row[0] == s for row in rows) for s in ("PASS", "FAIL", "XFAIL", "XPASS")}
    print("\n" + ", ".join(f"{n} {s}" for s, n in counts.items()))
    return 1 if counts["FAIL"] or (args.strict_xfail and counts["XFAIL"]) else 0


if __name__ == "__main__":
    sys.exit(main())
