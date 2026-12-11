# Project 4 (Evals): a 20-question test

Scores the Project 1 code map with a number instead of a feeling:

- **Retrieval test** (free, no AI call): did it fetch the file that holds the answer? Runs plain keyword RAG and the graph version side by side.
- **Answer test** (uses the AI): does the answer name the right function or class?

## Add

- `questions.json`: guide section **Step 1: Write 20 questions with known answers**
- `evals.py`: guide section **Step 2: The test script**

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

- Retrieval: __/20 plain, __/20 graph
- Answers: __/20
- Missed questions and why:
