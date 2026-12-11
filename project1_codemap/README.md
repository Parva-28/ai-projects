# Project 1 (RAG): a GitHub code map

Reads every `.py` file in a repo, links files by their imports (files are nodes, imports are edges), draws the map, and answers questions by sending the AI the best-matching files plus the files they import.

## Add

- `codemap.py`: guide section **Project 1 (RAG): a GitHub code map**

## Run (from the `ai-projects` folder)

```powershell
git clone --depth 1 https://github.com/psf/requests
python project1_codemap/codemap.py build requests/src/requests
```

Writes `codemap.json` and `codemap.png` here. Open the PNG: bigger dots are files many others import.

See which files it would pick, without an AI call (free):

```powershell
python project1_codemap/codemap.py files "How does requests follow redirects?" --no-graph
python project1_codemap/codemap.py files "How does requests follow redirects?"
```

Ask the AI (needs `GEMINI_API_KEY` and `llm.py`):

```powershell
python project1_codemap/codemap.py ask "How does requests follow redirects?"
```

## Make it yours

Run `build` on a Python repo you know and ask questions about it.

## My notes

- Files picked with and without the graph:
- Answer quality:
