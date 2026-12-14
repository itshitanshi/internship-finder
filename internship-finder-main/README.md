# Internship Finder

Finds currently open internships that fit a student's skills, from live sources, and ranks them with evidence. Built for the TinyFish × GDG Build Day (Bounty 1).

## What it does

- Three search modes: **Discover for me**, **My target companies**, and **Hybrid** (the default).
- Discovers sources at run time with TinySearch. No companies or results are hardcoded.
- Reads postings with TinyFetch. TinyAgent is used only for pages that need a real browser, such as script-rendered pages, filters or pagination.
- Prefers the employer's own careers page or the applicant tracking system it links to over job boards. Every source link is kept.
- Extracts location, work mode, duration, stipend, eligibility (with the posting's exact wording), deadline and required skills. Anything missing is reported as `not stated` and never guessed.
- Merges duplicate cross-posted roles into one result, keeping every link.
- Scores each role from 0 to 100 and shows the matched skills, missing skills and the reasons for the score.
- Re-opens shortlisted links at run time and labels each one open, closed or unverified.
- Reports failed sources, login walls and CAPTCHAs. These are never bypassed.
- Exports to CSV, JSON and an `.ics` calendar of deadlines. Includes a resume gap analysis.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env    # then paste your key from agent.tinyfish.ai/api-keys
streamlit run app.py
```

Requires Python 3.10+. The API key stays in `.env`, which is git-ignored.

## How it works

| Stage | Module | TinyFish |
|---|---|---|
| 1. Input and profile | `finder/profile.py`, `finder/skills.py` | none |
| 2. Discovery | `finder/discover.py` | Search |
| 3. Extraction | `finder/extract.py` | Fetch, then Agent as a fallback |
| 4. Normalisation | `finder/normalize.py` | none |
| 5. Ranking | `finder/rank.py` | none |
| 6. Verification | `finder/verify.py` | Fetch |
| 7. Presentation and export | `app.py`, `ui/`, `finder/export.py` | none |

### Keeping costs down

- Search and Fetch are free within the daily allowance and do most of the work.
- Agent runs are capped per search with a sidebar slider (default 5). A run that would go over the cap is skipped and reported, never retried silently.
- Every Search, Fetch and Agent result is cached on disk (`.cache/`, 1-hour TTL), so the same page is never processed twice.
- Concurrency is bounded at 3 Fetch batches and 2 Agent runs. Every call has a timeout, and only transient errors are retried.

### Scoring (0–100)

- **Skills (50):** share of the posting's required skills you have. Synonyms are matched, for example scikit-learn counts as machine learning.
- **Role fit (20):** how well the title and description match your preferred roles and domains.
- **Preferences (20):** location, work mode, minimum duration and minimum stipend. These lower the score but never hide a role.
- **Eligibility (10):** batch year and final-year restrictions, judged against your graduation year.

The total is weighted by how confident the system is that the listing really is an internship. Closed roles sink to the bottom.

## Interface

- A guided three-step search: search mode, then skills, then preferences.
- While a search runs, a crowd of grey figures lights up in blue code as postings are found, with a live log of every search and fetch.
- Results appear as a web map. You sit at the centre, and every role found floats around you. Stronger matches sit closer, and weaker ones fade and blur.
- Click a card to open its file: every extracted field, the eligibility text as written, matched and missing skills, and all source links.
- Each role carries a signal: **Live** (open and re-checked at run time), **Fading** (closes within 7 days), **Lost** (closed) or **No signal** (the link couldn't be re-checked).
- Motion respects the reduced-motion setting, and every card can be reached with the keyboard.

## Tests

```bash
pytest -q
```

Offline tests cover date and field parsing, the no-invented-values rule, synonym matching, de-duplication, different profiles producing different rankings, and pipeline wiring through a fake TinyFish client.

`python cli.py` runs one live hybrid search in the terminal and saves `last_run.json`.

## Limitations

- Field extraction from Fetch text uses rules. Unusual page layouts may show `not stated` even when the information is on the page. The Agent fallback covers script-rendered pages, within the budget.
- Results labelled unverified could not be re-opened at verification time.
- All information is time-stamped and informational. Confirm details on the official page before applying.

## Responsible use

The app is read-only. It never logs in, applies, or bypasses CAPTCHAs. It stores no personal data beyond the current session, and from pasted resume text it keeps only job-relevant skills.
