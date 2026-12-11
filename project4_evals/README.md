# Project 4 (Evals): a 20-question test

Scores the Project 1 code map with a number instead of a feeling:

- **Retrieval test** (free, no AI call): did it fetch the file that holds the answer? Runs plain keyword RAG and the graph version side by side.
- **Answer test** (uses the AI): does the answer name the right function or class?

## Files

- `questions.json`: 20 questions about `requests`, asked the way a newcomer would (no function names in them). Each lists the file(s) that hold the answer (`files`) and the names a correct answer must mention (`must_mention`). Every answer was checked against the `requests` source.
- `evals.py`: runs the tests and saves the results.

Build the Project 1 map first; `evals.py` imports `codemap.py` and reads its map.

## Run

```powershell
cd project4_evals
python evals.py retrieval
python evals.py answers
```

Results are saved to `retrieval_results.csv` and `answer_results.csv`. The answer test waits between questions to stay under the free tier's per-minute limit.

## Rules for yourself

- Write questions the way a new teammate would ask them, without the function name in them.
- Check each expected file and function by reading the code.
- Change one thing at a time, rerun, and keep the change only if the score goes up.

## My scores

- Retrieval (first run, `requests` at commit 76dfda3): 17/20 plain, 20/20 graph
- Answers (model `gemini-3.5-flash-lite`): 19/20 on the first run, 20/20 now. Full answers from the
  latest run are in `answer_results.csv`.
  - First run: missed Q01. `rebuild_auth` wasn't sent, because "Authorization" in the question didn't
    match "auth" in its name. Fixed by letting a word match one it starts or is the start of.
  - Second run: Q01 passed, Q03 failed (19/20). `_encode_params` never fit in what was left of the
    `models.py` allowance after two bigger matching functions. Fixed by sending the start of a function
    that doesn't fit, marked as cut, instead of skipping it.
  - Third run: 20/20.
- Missed questions and why: plain keyword search missed Q5 (file size of an upload), Q8 (choosing a transport adapter) and Q12 (`no_proxy`). In each case the question's words matched a neighbouring file best (`adapters.py` instead of `sessions.py`, for example), and the map pulled the right file in as a neighbour.
