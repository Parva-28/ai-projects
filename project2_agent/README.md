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

- Search goal used: "AI/ML internships for students in India" (model `gemini-3.5-flash-lite`, 11 Dec 2026)
- What it saved, and which dates were right: it used all 15 steps (11 searches, 2 page reads) without
  calling `finish`, and saved 2 rows, both from news articles rather than the companies' own pages:
  - Google / EduSkills / AICTE "Google AI & ML Virtual Internship 2026", last date 31 January 2026.
    That date had already passed: the agent isn't told today's date, so it can't tell an old deadline from a new one.
  - MeitY BHASHINI Division internships, last date 15 December 2026, from an India Today article.
    Still to check on the official page.
- Fix: the agent is now told today's date, and `save_internship` refuses a last date it can read that
  has already passed (dates it can't read, like "rolling", are still saved).
- Second run (same goal, from an empty list): it finished by itself after 14 steps and saved 3 internships
  from jobsii.com, each with a last date that appears on its page and is today or later:
  Zenith "Artificial Intelligence (AI)", 11 December 2026 (closes today); Pregrad "Artificial
  Intelligence (AI)", 20 Dec 2026; AllHome "AI Engineering", 09 Jan 2027 (Mumbai, in office).
  jobsii.com is a job listing site, so check each one on the company's own page before applying.
