"""Score sales leads from leads.csv and write scored.json.

Usage: python score.py [--input leads.csv] [--output scored.json] [--today YYYY-MM-DD]
"""
import argparse
import csv
import json
import sys
from datetime import date, datetime

TARGET_INDUSTRIES = {"automotive", "real_estate", "luxury", "fintech"}
TARGET_COUNTRIES = {"uae", "uk", "usa", "saudi arabia"}


def _norm(value):
    return (value or "").strip().lower()


def parse_date(value):
    """Return a date, or None if missing/unparseable."""
    try:
        return datetime.strptime((value or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def is_valid(row, today):
    """A row is kept only if it has a website and a non-future, parseable signal_date."""
    if not (row.get("website") or "").strip():
        return False
    signal = parse_date(row.get("signal_date"))
    return signal is not None and signal <= today


def score_row(row, today):
    """Scoring rule. Recency buckets are exclusive (<=30 days: 40, <=90 days: 20)."""
    signal = parse_date(row.get("signal_date"))
    score = 0
    if signal is not None:
        age = (today - signal).days
        if 0 <= age <= 30:
            score += 40
        elif 30 < age <= 90:
            score += 20
    if _norm(row.get("industry")).replace(" ", "_") in TARGET_INDUSTRIES:
        score += 30
    if _norm(row.get("country")) in TARGET_COUNTRIES:
        score += 30
    return score


def load_and_score(path, today):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    kept = [r for r in rows if is_valid(r, today)]
    scored = [{**r, "score": score_row(r, today)} for r in kept]
    scored.sort(key=lambda r: (-r["score"], r["company"]))  # stable, deterministic ties
    return scored, len(rows) - len(kept)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--input", default="leads.csv")
    p.add_argument("--output", default="scored.json")
    p.add_argument("--today", type=date.fromisoformat, default=date.today(),
                   help="reference date (default: today); useful for reproducible runs")
    args = p.parse_args(argv)

    scored, dropped = load_and_score(args.input, args.today)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(scored, f, indent=2, ensure_ascii=False)

    print(f"Kept {len(scored)} rows, dropped {dropped} (no website / future / bad date). Top 5:")
    for r in scored[:5]:
        print(f"  {r['score']:>3}  {r['company']} ({r['country']}, {r['industry']}, {r['signal_date']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
