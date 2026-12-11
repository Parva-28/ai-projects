import json

import pytest

import evals
from llm import LLMError

QUESTION = {"question": "Where are cookies merged?", "files": ["cookies.py"], "must_mention": ["merge_cookies"]}


def test_the_shipped_questions_file_is_valid():
    questions = evals.load_questions()

    assert len(questions) == 20
    assert len({q["question"] for q in questions}) == 20


@pytest.mark.parametrize("content", [
    "not json",
    "[]",
    json.dumps([{"question": "q", "files": [], "must_mention": ["x"]}]),
    json.dumps([{"question": "q", "files": ["a.py"]}]),
])
def test_load_questions_rejects_broken_files(tmp_path, content):
    path = tmp_path / "questions.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(evals.EvalError):
        evals.load_questions(path)


def test_expected_file_matches_whole_names_and_paths_only():
    assert evals.found_expected_file(["certs.py"], ["src/requests/certs.py"])
    assert not evals.found_expected_file(["certs.py"], ["mycerts.py"])


def test_mentions_are_case_insensitive():
    assert evals.mentions_expected_name(["merge_cookies"], "It calls MERGE_COOKIES.")
    assert not evals.mentions_expected_name(["merge_cookies"], "It merges cookies.")


def test_retrieval_is_scored_separately_for_plain_and_graph():
    def fake_retrieve(question, use_graph):
        return ["sessions.py", "cookies.py"] if use_graph else ["sessions.py"]

    rows = evals.run_retrieval([QUESTION], fake_retrieve)

    assert [(row["mode"], row["pass"]) for row in rows] == [("plain", False), ("graph", True)]


def test_answer_test_keeps_results_when_the_model_stops_responding():
    answers = iter([(["cookies.py"], "See merge_cookies in cookies.py")])

    def fake_ask(question):
        try:
            return next(answers)
        except StopIteration:
            raise LLMError("rate limit") from None

    rows = evals.run_answers([QUESTION, QUESTION], fake_ask, delay=0)

    assert len(rows) == 1 and rows[0]["pass"] is True
