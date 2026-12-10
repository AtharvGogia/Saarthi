"""Light checks of rag_engine behaviour that needs no model, index or network."""
import copy
import importlib
from types import SimpleNamespace

import pytest


@pytest.fixture(scope="module")
def rag():
    try:
        return importlib.import_module("rag_engine")
    except Exception as error:  # the module builds its engine at import time
        pytest.skip(f"rag_engine cannot be imported: {error!r}")


class FakeModel:
    def __init__(self, reply):
        self.reply = reply

    def invoke(self, prompt):
        return SimpleNamespace(content=self.reply)

    def stream(self, prompt):
        yield from (self.reply[i:i + 3] for i in range(0, len(self.reply), 3))


def engine(rag, answer, schemes='["pm_kisan"]'):
    # A copy of the module's engine: building new model clients takes seconds each.
    instance = copy.copy(rag.rag_engine)
    instance.vector_db = None
    instance.llm = FakeModel(answer)
    instance.rewriter = FakeModel('{"query": "pm kisan", "schemes": %s, "follow_up": false}' % schemes)
    return instance


def test_not_found_marker_makes_answer_ungrounded(rag):
    result = engine(rag, f"{rag.NOT_FOUND} Please ask at a CSC.").query("anything")
    assert result["grounded"] is False
    assert result["sources"] == []
    assert rag.NOT_FOUND not in result["answer"]
    assert "CSC" in result["answer"]


def test_normal_answer_is_grounded_and_cites_the_record(rag):
    result = engine(rag, "You get ₹6,000 a year.").query("anything")
    assert result["grounded"] is True
    assert result["schemes"] == ["pm_kisan"]
    assert result["sources"]


def test_scheme_ids_the_model_invents_are_dropped(rag):
    result = engine(rag, "x", schemes='["made_up", "kcc"]').query("anything")
    assert result["schemes"] == ["kcc"]


def test_nothing_to_answer_from_is_not_grounded(rag):
    result = engine(rag, "must not be used", schemes="[]").query("anything")
    assert result["grounded"] is False
    assert result["answer"] != "must not be used"


def test_stream_never_shows_the_not_found_marker(rag):
    instance = engine(rag, f"{rag.NOT_FOUND} Please ask at a CSC.")
    if not hasattr(instance, "query_stream"):
        pytest.skip("no query_stream")
    events = list(instance.query_stream("anything"))
    assert events[-1]["type"] == "done"
    assert events[-1]["grounded"] is False
    shown = "".join(e.get("text", "") for e in events) + events[-1]["answer"]
    assert "NOT_FOUND" not in shown


def test_record_folders_match_the_citation_checker(rag):
    from verify_structured import SOURCE_FOLDERS

    assert rag.RECORD_FOLDER == SOURCE_FOLDERS
