"""Project 4 (Evals): score the Project 1 code map on questions with known answers.

Usage (from this folder):
    python evals.py retrieval   # free, no AI: did retrieval fetch the right file? (plain vs map)
    python evals.py answers     # uses the AI: does the answer name the right function or class?

Build the Project 1 map first. To test your own repo, rebuild the map on it and
replace questions.json with your own questions (same fields).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any, Callable

EVAL_DIR = Path(__file__).resolve().parent
ROOT = EVAL_DIR.parent
sys.path.insert(0, str(ROOT / "project1_codemap"))
sys.path.insert(0, str(ROOT))

import codemap  # noqa: E402
from llm import LLMError  # noqa: E402

QUESTIONS_PATH = EVAL_DIR / "questions.json"
SECONDS_BETWEEN_QUESTIONS = 4  # stays under the free tier's per-minute limit
ANSWER_CHARS = 500
MODES = (("plain", False, "Plain keyword RAG"), ("graph", True, "GraphRAG (map)"))


class EvalError(RuntimeError):
    """A problem with the questions file, with a message for the user."""


def load_questions(path: Path = QUESTIONS_PATH) -> list[dict[str, Any]]:
    """Read and check the questions: each needs a question, expected files and words to mention."""
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvalError(f"Could not read {path.name}: {exc}") from exc
    if not isinstance(items, list) or not items:
        raise EvalError(f"{path.name} must be a non-empty list of questions.")
    for number, item in enumerate(items, 1):
        ok = (isinstance(item, dict) and isinstance(item.get("question"), str) and item["question"].strip()
              and all(isinstance(item.get(key), list) and item[key] and all(isinstance(v, str) for v in item[key])
                      for key in ("files", "must_mention")))
        if not ok:
            raise EvalError(f"Question {number} in {path.name} needs 'question', 'files' and 'must_mention'.")
    return items


def found_expected_file(expected: list[str], retrieved: list[str]) -> bool:
    """True when any retrieved path is, or ends with, one of the expected files."""
    return any(path == want or path.endswith("/" + want) for want in expected for path in retrieved)


def mentions_expected_name(must_mention: list[str], answer: str) -> bool:
    lowered = answer.lower()
    return any(name.lower() in lowered for name in must_mention)


def run_retrieval(questions: list[dict[str, Any]], retrieve: Callable[..., list[str]]) -> list[dict[str, Any]]:
    rows = []
    for mode, use_graph, _ in MODES:
        for number, item in enumerate(questions, 1):
            got = retrieve(item["question"], use_graph=use_graph)
            rows.append({"mode": mode, "n": number, "question": item["question"],
                         "expected": " or ".join(item["files"]), "retrieved": " ".join(got),
                         "pass": found_expected_file(item["files"], got)})
    return rows


def run_answers(questions: list[dict[str, Any]], ask: Callable[[str], tuple[list[str], str]],
                delay: float = SECONDS_BETWEEN_QUESTIONS) -> list[dict[str, Any]]:
    """Ask every question; stops early (keeping the rows so far) if the model can't be reached."""
    rows = []
    for number, item in enumerate(questions, 1):
        try:
            files, answer = ask(item["question"])
        except LLMError as exc:
            print(f"Stopped at Q{number:02d}: {exc}")
            break
        passed = mentions_expected_name(item["must_mention"], answer)
        print(f"Q{number:02d} {'PASS' if passed else 'FAIL'}  {item['question']}", flush=True)
        rows.append({"n": number, "question": item["question"], "must_mention": " or ".join(item["must_mention"]),
                     "files_used": " ".join(files), "pass": passed,
                     "answer": " ".join(answer.split())[:ANSWER_CHARS]})
        if number < len(questions):
            time.sleep(delay)
    return rows


def save_csv(rows: list[dict[str, Any]], name: str) -> None:
    if not rows:
        return
    with (EVAL_DIR / name).open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Saved {name}")


def report_retrieval(rows: list[dict[str, Any]], total: int) -> None:
    for mode, _, label in MODES:
        hits = sum(row["pass"] for row in rows if row["mode"] == mode)
        print(f"{label:<18}: {hits}/{total} questions found the right file")
    save_csv(rows, "retrieval_results.csv")
    for row in rows:
        if not row["pass"]:
            print(f"  missed Q{row['n']} ({row['mode']}): {row['question']}\n"
                  f"      needed {row['expected']}, got {row['retrieved'] or 'nothing'}")


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser =argparse.ArgumentParser(description="Score the Project 1 code map.")
    parser.add_argument("test", choices=["retrieval", "answers"])
    args = parser.parse_args(argv)
    try:
        questions = load_questions()
        data = codemap.load_map()
    except (EvalError, codemap.CodeMapError) as exc:
        sys.exit(f"Error: {exc}")

    if args.test == "retrieval":
        rows = run_retrieval(questions, lambda q, use_graph: codemap.retrieve(q, use_graph, data))
        report_retrieval(rows, len(questions))
        return
    rows = run_answers(questions, codemap.ask)
    print(f"\nScore: {sum(row['pass'] for row in rows)}/{len(questions)}"
          + ("" if len(rows) == len(questions) else f" (only {len(rows)} answered)"))
    save_csv(rows, "answer_results.csv")


if __name__ == "__main__":
    main()
