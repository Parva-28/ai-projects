# Project 1 (RAG): a GitHub code map

Reads every `.py` file in a repo, links files by their imports (files are nodes, imports are edges), draws the map, and answers questions by sending the AI the best-matching files plus the files they import.

## How `codemap.py` works

1. **Scan:** reads every `.py` file with Python's `ast` module and records its functions, classes, docstrings and imports.
2. **Map:** turns imports into links between files. Relative imports, absolute imports of the repo's own packages, and `from . import module` all count; `os`, `json` and other outside libraries don't.
3. **Draw:** saves the map as `codemap.png` (bigger dots = imported by more files).
4. **Retrieve:** ranks files with BM25 keyword scoring over each file's path, names and docstrings, then adds files the top two import or are imported by.
5. **Ask:** sends those files to the model and asks it to answer from them only, naming the file and function.
   Long files are cut down to their opening plus the functions that best match the question (up to 8,000
   characters each), so a function deep inside a big file still reaches the model. A question word matches a
   code word it starts or is the start of ("authorization" finds `rebuild_auth`), and a matching function that
   doesn't fully fit is sent cut short, marked as cut, rather than left out.

## Run (from the `ai-projects` folder)

```powershell
git clone --depth 1 https://github.com/psf/requests
python project1_codemap/codemap.py build requests/src/requests
```

Writes `codemap.json` and `codemap.png` here (first run: 19 files, 73 import links). Open the PNG: bigger dots are files many others import.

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

- Files picked for the redirects question (first run): plain `sessions.py, auth.py, status_codes.py`; with the map it adds `exceptions.py, models.py, api.py`
- Answer quality: at first only the first 6,000 characters of each file were sent, which cut off
  `resolve_redirects` in `sessions.py`, so the AI said the files didn't hold the answer. After switching to
  sending the functions that match the question, it explained `resolve_redirects`, `get_redirect_target`
  and the `TooManyRedirects` limit correctly (model: gemini-3.5-flash-lite).
