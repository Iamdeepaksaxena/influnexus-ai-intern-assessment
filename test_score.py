from datetime import date, timedelta

from score import is_valid, load_and_score, score_row

TODAY = date(2026, 12, 4)


def row(days_ago=0, industry="retail", country="France", website="https://x.com"):
    return {"company": "X", "country": country, "industry": industry,
            "signal_date": (TODAY - timedelta(days=days_ago)).isoformat(), "website": website}


def test_max_score_recent_target_industry_and_country():
    assert score_row(row(5, "fintech", "UAE"), TODAY) == 100


def test_recency_buckets_are_exclusive():
    assert score_row(row(45), TODAY) == 20   # 31-90 days: +20 only, not +60
    assert score_row(row(200), TODAY) == 0


def test_boundaries_30_and_90_days_inclusive():
    assert score_row(row(30), TODAY) == 40
    assert score_row(row(31), TODAY) == 20
    assert score_row(row(90), TODAY) == 20
    assert score_row(row(91), TODAY) == 0


def test_edge_case_future_date_and_missing_website_dropped():
    assert not is_valid(row(-1), TODAY)                 # tomorrow
    assert is_valid(row(0), TODAY)                      # today is fine
    assert not is_valid(row(1, website=""), TODAY)
    assert not is_valid(row(1, website="   "), TODAY)   # whitespace-only


def test_case_and_whitespace_insensitive_matching():
    assert score_row(row(200, "  Fintech ", "saudi arabia"), TODAY) == 60


def test_bad_date_is_dropped_not_crash():
    r = row(1); r["signal_date"] = "not-a-date"
    assert not is_valid(r, TODAY)


def test_load_sorts_descending(tmp_path):
    p = tmp_path / "l.csv"
    p.write_text("company,country,industry,signal_date,website\n"
                 "Low,France,retail,2020-01-01,http://a\n"
                 "High,UK,fintech,2026-12-01,http://b\n"
                 "Gone,UK,fintech,2027-01-01,http://c\n")
    scored, dropped = load_and_score(p, TODAY)
    assert [r["company"] for r in scored] == ["High", "Low"] and dropped == 1
