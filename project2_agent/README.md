# Project 2 (AI agents): an internship-finding agent

A framework-free agent loop: the model picks a tool (`web_search`, `read_page`, `save_internship`, `finish`), your code runs it, the result goes back to the model, and it repeats until `finish` or a step limit. Saved rows go to `internships.csv`.

## How `internship_agent.py` works

1. **Tools:** `web_search` (free search through `ddgs`, trying several engines), `read_page` (fetches a public page and keeps its visible text), `save_internship` (appends a row to the CSV, skipping duplicates) and `finish`.
2. **Tool descriptions:** each tool's name, purpose and parameters are sent to the model as JSON; it picks tools only from these descriptions.
3. **Loop:** the model's whole reply is kept in the conversation (Gemini needs its tool-call signatures back), each tool result goes back as a `tool` message, and `MAX_STEPS` stops a confused agent.

Safety built in: `read_page` only opens public `http(s)` addresses (not your computer or local network, even after a redirect), tools only receive the parameters they declare, and the model is told that page text is data, not instructions.

## Run (from the `ai-projects` folder)

```powershell
python project2_agent/internship_agent.py "AI/ML internships for students in India"
```

Each step prints as it runs. Open `project2_agent/internships.csv` in Excel or Google Sheets.

Free search engines rate-limit quickly. If the agent reports no search results, wait a few minutes and run it again.

## Before you apply

- Check every last date on the company's own page; models can misread a page.
- Only open public pages that don't need a login, and follow each site's terms.

## Make it yours

Change the system prompt to look for jobs, hackathons or scholarships instead.

## My notes

- Search goal used:
- What it saved, and which dates were right:
