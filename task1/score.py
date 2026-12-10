"""Score sales leads from leads.csv and write scored.json.

HOW THE PROGRAM FLOWS (top to bottom):
    main()
      -> load_and_score()      reads the CSV, drops bad rows, scores the rest, sorts
           -> is_valid()       STEP 2 of the task: decides if a row is kept or dropped
           -> score_row()      STEP 3 of the task: calculates the score for one row
      -> writes scored.json    STEP 4: output file, highest score first
      -> prints top 5          STEP 4: console output

Usage: python score.py [--input leads.csv] [--output scored.json] [--today YYYY-MM-DD]
"""
import argparse
import csv
import json
import sys
from datetime import date, datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Settings: the lists from the task. Stored in lowercase so matching ignores case.
# ---------------------------------------------------------------------------
TARGET_INDUSTRIES = {"automotive", "real_estate", "luxury", "fintech"}  # each earns +30
TARGET_COUNTRIES = {"uae", "uk", "usa", "saudi arabia"}                 # each earns +30


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _norm(value):
    """Clean a text value for comparing: None -> "", trim spaces, lowercase.
    So "  Fintech " and "fintech" are treated as the same thing."""
    return (value or "").strip().lower()


def parse_date(value):
    """Turn text like "2026-11-29" into a date. Returns None if it is empty or not a valid date."""
    try:
        return datetime.strptime((value or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# STEP 2: drop bad rows
# ---------------------------------------------------------------------------
def is_valid(row, today):
    """Return True to KEEP the row, False to DROP it.
    Dropped when: the website is empty (or only spaces), the signal_date is in the
    future, or the date can't be read at all."""
    if not (row.get("website") or "").strip():
        return False                      # no website -> drop
    signal = parse_date(row.get("signal_date"))
    return signal is not None and signal <= today   # future or unreadable date -> drop


# ---------------------------------------------------------------------------
# STEP 3: the scoring rule (maximum possible = 40 + 30 + 30 = 100)
# ---------------------------------------------------------------------------
def score_row(row, today):
    """Calculate the score for one row."""
    signal = parse_date(row.get("signal_date"))
    score = 0

    # Recency: how many days ago was the signal?
    # The two bonuses do NOT add up: a signal 10 days old gets +40 (not +60).
    if signal is not None:
        age = (today - signal).days
        if 0 <= age <= 30:
            score += 40                   # within the last 30 days
        elif 30 < age <= 90:
            score += 20                   # 31 to 90 days ago

    # Industry bonus (also accepts "real estate" with a space)
    if _norm(row.get("industry")).replace(" ", "_") in TARGET_INDUSTRIES:
        score += 30

    # Country bonus
    if _norm(row.get("country")) in TARGET_COUNTRIES:
        score += 30

    return score


# ---------------------------------------------------------------------------
# STEPS 1-3 combined: read the file, drop, score, sort
# ---------------------------------------------------------------------------
def load_and_score(path, today):
    """Returns (list of scored rows, how many rows were dropped)."""
    # STEP 1: read the CSV. Each row becomes a dict like {"company": ..., "country": ...}
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    # STEP 2: keep only valid rows
    kept = [r for r in rows if is_valid(r, today)]

    # STEP 3: add a "score" field to every kept row
    scored = [{**r, "score": score_row(r, today)} for r in kept]

    # STEP 4 (sorting): highest score first; equal scores are ordered by company name
    scored.sort(key=lambda r: (-r["score"], r["company"]))

    return scored, len(rows) - len(kept)


# ---------------------------------------------------------------------------
# Entry point: runs when you type `python score.py`
# ---------------------------------------------------------------------------
def main(argv=None):
    # Command-line options. All optional; the defaults work as-is.
    # The default files are looked up next to this script, so it works from any folder.
    here = Path(__file__).resolve().parent
    p = argparse.ArgumentParser()
    p.add_argument("--input", default=str(here / "leads.csv"))
    p.add_argument("--output", default=str(here / "scored.json"))
    # "today" is used to calculate how old each signal is. Pass --today 2026-12-04
    # to get the same results as when the sample data was created.
    p.add_argument("--today", type=date.fromisoformat, default=date.today(),
                   help="reference date (default: today); useful for reproducible runs")
    args = p.parse_args(argv)

    scored, dropped = load_and_score(args.input, args.today)

    # STEP 4: write scored.json (already sorted, highest first)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(scored, f, indent=2, ensure_ascii=False)

    # STEP 4: print the top 5 to the screen
    print(f"Kept {len(scored)} rows, dropped {dropped} (no website / future / bad date). Top 5:")
    for r in scored[:5]:
        print(f"  {r['score']:>3}  {r['company']} ({r['country']}, {r['industry']}, {r['signal_date']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
