# AI Projects

Four small Python projects, each teaching one AI skill, built by following
[4 AI Projects: Step-by-Step Build Guide](https://shivaniaistack.notion.site/4-AI-Projects-Step-by-Step-Build-Guide-e851339614c882cd8935817a4498ef4c).

The code here is an independent implementation of the guide's four designs, not a copy of its code.
File names and commands match the guide, so its steps work as written.

| # | Folder | What it builds | Skill | Main file(s) |
|---|--------|----------------|-------|--------------|
| 1 | [project1_codemap](project1_codemap) | An import map of a Python repo, plus an AI that answers questions using it | RAG, GraphRAG | `codemap.py` |
| 2 | [project2_agent](project2_agent) | An agent that searches the web and saves internships with their last dates to a CSV | AI agents, tool calling | `internship_agent.py` |
| 3 | [project3_mcp](project3_mcp) | An MCP server with GitHub issue tools, plus a client that ranks what to fix first | MCP | `github_issues_server.py`, `ask_issues.py` |
| 4 | [project4_evals](project4_evals) | A 20-question test that scores Project 1 | Evals | `evals.py`, `questions.json` |

Each project folder has its own README with what its code does and the commands to run.
`llm.py` in this folder is the one place the model is set up; every project calls it.

## Setup (once, Windows PowerShell)

1. Install Python 3.10 or newer (the `mcp` library needs 3.10+; the guide was tested on 3.12):

   ```powershell
   winget install Python.Python.3.12
   ```

2. Get a free Gemini API key at <https://aistudio.google.com/api-keys>.
3. From this folder, create the virtual environment and install the packages:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

   If PowerShell refuses to run `Activate.ps1`, run
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

4. Save your key, then open a new terminal so it is picked up:

   ```powershell
   setx GEMINI_API_KEY "your-key"
   ```

5. Optional: to use another OpenAI-compatible API, set `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY`
   (see the top of `llm.py`). The default model is `gemini-4-hydrogen`.

Free-tier notes: Google may use what you send on the free tier to improve its products, so don't send private or company code. If you hit a rate limit, wait a minute or set `LLM_MODEL` to a lighter model.

Keys stay in environment variables, never in files in this repo.

## Tests

The tests need no API key and no network:

```powershell
python -m pytest tests
```

## Progress

- [ ] Setup: Python, `.venv`, `GEMINI_API_KEY`
- [ ] Project 1: code map built, `files` and `ask` tried
- [ ] Project 2: agent run, dates checked on the official pages
- [ ] Project 3: MCP server and client run on a public repo
- [ ] Project 4: retrieval and answer tests run
- [ ] Repeat Projects 1 + 4 on a repo of my own

## Results

Fill these in with your own runs; don't copy anyone else's numbers.

- Retrieval: 17/20 plain keyword, 20/20 with the graph (first run, `requests` at commit 76dfda3, 11 Dec 2026)
- Answers: 20/20 (model `gemini-3.5-flash-lite`, 11 Dec 2026), up from 19/20 on the first run
- Questions it still misses, and why: none on the latest run. Q03 was unreliable before the last change
  (it passed 2 of 4 tries), so one perfect run is a good sign, not a guarantee.
- Changes I tried, and how the score moved:
  1. Sending the functions that match the question instead of each file's first 6,000 characters. This
     fixed the redirect answer in Project 1 and came before the first answer run: 19/20, missing Q01.
  2. Letting a question word match a code word it starts or is the start of ("authorization" and
     `rebuild_auth`). Q01 passed, but Q03 failed: still 19/20. Q03 had failed 2 of 3 extra tries even
     before this change, because `_encode_params` never fit in `models.py`'s allowance.
  3. Sending the start of a matching function that doesn't fit, marked as cut, instead of skipping it.
     `_encode_params` now reaches the AI; Q03 passed 3 of 3 extra tries and the full run scored 20/20.
