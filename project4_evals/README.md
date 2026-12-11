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
- Answers (first run, model `gemini-3.5-flash-lite`): 19/20. The one miss is Q01: retrieval found
  `sessions.py`, but `rebuild_auth` and `should_strip_auth` were not among the functions sent, because
  "Authorization" in the question doesn't match "auth" in their names. The model then said the files
  didn't contain the answer, which is the honest reply. Full answers are in `answer_results.csv`.
- Missed questions and why: plain keyword search missed Q5 (file size of an upload), Q8 (choosing a transport adapter) and Q12 (`no_proxy`). In each case the question's words matched a neighbouring file best (`adapters.py` instead of `sessions.py`, for example), and the map pulled the right file in as a neighbour.
