"""Unit tests (pytest) for the scoring rule in score.py.  Run with:  python -m pytest test.py -q

Every test uses a fixed "today" (TODAY below), so the results never change over time.
"""
from datetime import date, timedelta

from score import is_valid, score_row

TODAY = date(2026, 12, 4)   # the fixed "today" used by every test


def row(days_ago=0, industry="retail", country="France", website="https://x.com"):
    """Helper: builds one lead. The signal_date is `days_ago` days before TODAY
    (a negative number means a date in the future). By default the lead has no
    bonus industry and no bonus country, so only the field being tested matters."""
    return {"company": "X", "country": country, "industry": industry,
            "signal_date": (TODAY - timedelta(days=days_ago)).isoformat(), "website": website}


# TEST 1: everything matches -> 40 (recent) + 30 (industry) + 30 (country) = 100
def test_max_score_recent_target_industry_and_country():
    assert score_row(row(5, "fintech", "UAE"), TODAY) == 100


# TEST 2: the +40 and +20 recency bonuses do NOT add together
def test_recency_buckets_are_exclusive():
    assert score_row(row(45), TODAY) == 20    # 31-90 days old: +20 only (not +60)
    assert score_row(row(200), TODAY) == 0    # older than 90 days: nothing


# TEST 3 (EDGE CASE): the exact boundary days, 30/31 and 90/91
def test_boundaries_30_and_90_days_inclusive():
    assert score_row(row(30), TODAY) == 40    # exactly 30 days still counts as "within 30"
    assert score_row(row(31), TODAY) == 20    # one day later drops to +20
    assert score_row(row(90), TODAY) == 20    # exactly 90 days still counts as "within 90"
    assert score_row(row(91), TODAY) == 0     # one day later drops to 0


# TEST 4 (EDGE CASE): rows that must be dropped before scoring
def test_edge_case_future_date_and_missing_website_dropped():
    assert not is_valid(row(-1), TODAY)                 # tomorrow -> future -> dropped
    assert is_valid(row(0), TODAY)                      # today is NOT the future -> kept
    assert not is_valid(row(1, website=""), TODAY)      # empty website -> dropped
    assert not is_valid(row(1, website="   "), TODAY)   # only spaces -> also dropped


# TEST 5: capital letters and extra spaces in the data don't matter
def test_case_and_whitespace_insensitive_matching():
    # old signal (0) + industry "  Fintech " (+30) + country "saudi arabia" (+30) = 60
    assert score_row(row(200, "  Fintech ", "saudi arabia"), TODAY) == 60
