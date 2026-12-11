# Project 2 (AI agents): an internship-finding agent

A framework-free agent loop: the model picks a tool (`web_search`, `read_page`, `save_internship`, `finish`), your code runs it, the result goes back to the model, and it repeats until `finish` or a step limit. Saved rows go to `internships.csv`.

## Add

- `internship_agent.py`: guide section **Project 2 (AI agents): an internship-finding agent**

## Run (from the `ai-projects` folder)

```powershell
python project2_agent/internship_agent.py "AI/ML internships for students in India"
```

Each step prints as it runs. Open `project2_agent/internships.csv` in Excel or Google Sheets.

## Before you apply

- Check every last date on the company's own page; models can misread a page.
- Only open public pages that don't need a login, and follow each site's terms.

## Make it yours

Change the system prompt to look for jobs, hackathons or scholarships instead.

## My notes

- Search goal used:
- What it saved, and which dates were right:
