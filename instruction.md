# How to run each task

## Setup (once)

Requires Python 3.8 or newer (tested on 3.13).

```
pip install -r requirements.txt
```

`requirements.txt` only contains `pytest`, which is used by Task 1's tests. Nothing else is needed: `score.py` and `fetch_titles.py` use only Python's standard library.

Each task has its own folder. The commands below start with `cd task1` or `cd task2`, but they also work from the main folder if you add the folder name, for example `python task1/score.py`. On Mac or Linux, type `python3` and `pip3` if `python` and `pip` are not found.

## Files at a glance

| Task | Files | What they are |
|---|---|---|
| 1 | `task1/leads.csv` | Sample input: 24 leads (company, country, industry, signal_date, website) |
| 1 | `task1/score.py` | Reads the CSV, drops bad rows, scores the rest, writes `scored.json`, prints the top 5 |
| 1 | `task1/scored.json` | Output of `score.py` (highest score first). Created again each time you run the script |
| 1 | `task1/test.py` | pytest unit tests for the scoring rule |
| 1 | `pytest.ini` (main folder) | Settings so that `python -m pytest` finds `task1/test.py` |
| 2 | `task2/fetch_titles.py` | Fetches the `<title>` of 10 URLs at the same time and prints a JSON list |
| 3 | `task3/README.md` | Written design (under 400 words): flow diagram, prompt, accuracy checks, unsure cases, cost, failure risk |

## Task 1: Score leads (folder `task1`)

Run the script:

```
cd task1
python score.py
```

What happens: it reads `leads.csv`, drops rows with no website or a future `signal_date`, scores each row, writes `scored.json`, and prints the top 5.

Scoring rule (maximum 100):
- +40 if the signal is within the last 30 days, otherwise +20 if within 90 days (these do not add together)
- +30 if the industry is automotive, real_estate, luxury or fintech
- +30 if the country is UAE, UK, USA or Saudi Arabia

Options (all optional):

```
python score.py --today 2026-12-04     # pretend today is this date (same results as when the data was created)
python score.py --input leads.csv --output scored.json
```

The recency bonus depends on today's date, so scores change as time passes. Use `--today 2026-12-04` for the original results.

Run the tests (from the main folder or from `task1`):

```
python -m pytest
```

You should see `5 passed`. The tests use a fixed date, so they never change over time. The test file is `test.py`, and the `pytest.ini` in the main folder tells pytest to look for it.

## Task 2: Fetch page titles (folder `task2`)

Run with the 10 built-in URLs (includes one that does not exist, a 404 page, and a slow one):

```
cd task2
python fetch_titles.py
```

Options (all optional):

```
python fetch_titles.py --timeout 3                           # seconds allowed per URL (default 5)
python fetch_titles.py https://www.python.org https://nope.invalid   # your own URLs
```

Output is a JSON list. Each item is `{"url", "title", "error", "ms"}`. `title` is `null` when something went wrong, and `error` is `null` when it worked. All URLs run at the same time, each with a hard time limit, and one failure never stops the others. It needs an internet connection.

Expected result with the built-in list: 7 URLs return a title, and 3 return an error on purpose: a domain that does not exist, a page that gives HTTP 404, and a page that takes 10 seconds (it times out after 5). The whole run takes about 5 seconds, set by the slow URL.

Results can vary by machine and network. For example, a site may fail with a certificate error on a computer with outdated certificates. That is recorded as that URL's `error`.

## Task 3: LLM application design (folder `task3`)

Nothing to run. Open `task3/README.md`. The diagram is written in Mermaid, which GitHub shows as a picture automatically. In a plain text editor you will see the diagram as text.
