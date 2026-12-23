import time
from datetime import datetime, timedelta

import pytest

from app.conso import Consumption, compare_weeks, day_bounds, dju, spread_hourly
from app.db import DB


def test_spread_across_hours():
    # 3 kWh entre 10h30 et 12h30 : 0,75 / 1,5 / 0,75
    t0 = 10 * 3600 + 1800
    out = spread_hourly([(t0, 0), (t0 + 7200, 3000)])
    assert out == pytest.approx({36000: 0.75, 39600: 1.5, 43200: 0.75})


def test_spread_ignores_reset_and_flat():
    out = spread_hourly([(0, 5000), (3600, 5000), (7200, 100), (10800, 1100)])
    assert out == pytest.approx({7200: 1.0})


def test_dju():
    assert dju([5.0] * 24) == 13.0
    assert dju([20.0] * 24) == 0.0
    assert dju([5.0] * 10) is None


def test_day_bounds_dst():
    a, b = day_bounds("2026-03-29")  # passage à l'heure d'été en France (si TZ=Europe/Paris)
    assert 23 * 3600 <= b - a <= 25 * 3600


def mkday(i, heat, temp, complete=True):
    return {"date": f"2026-12-{i:02d}", "heating": heat, "dhw": 3.0, "total": heat + 3, "complete": complete,
            "today": False, "temp": temp, "dju": round(18 - temp, 1), "kwh_dju": None}


def test_compare_weeks_normalises_cold():
    days = [mkday(i, 80.0, 8.0) for i in range(1, 8)] + [mkday(i, 120.0, 3.0) for i in range(8, 15)]
    c = compare_weeks(days)
    assert c["previous"]["kwh_dju"] == 8.0 and c["current"]["kwh_dju"] == 8.0
    assert c["current"]["heating_per_day"] == 120.0


def test_compare_needs_ten_full_days():
    assert compare_weeks([mkday(i, 80.0, 8.0) for i in range(1, 10)]) is None


def test_days_from_db(tmp_path):
    db = DB(tmp_path / "t.db")
    midnight = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    start = (midnight - timedelta(days=3)).timestamp()
    wh = {"heating": 0.0, "dhw": 0.0}
    t = start - 900
    while t <= time.time():
        wh["heating"] += 1000  # 4 kWh/h
        wh["dhw"] += 100
        for k, v in wh.items():
            db.add_reading(k, v, ts=t)
        db.execute("INSERT OR REPLACE INTO weather(ts, temp) VALUES (?,?)", (t // 3600 * 3600, 6.0))
        t += 900
    days = Consumption(db).days(5)
    full = [d for d in days if d["complete"]]
    assert len(full) == 3
    assert full[0]["heating"] == pytest.approx(96, abs=0.5)
    assert full[0]["dju"] == 12.0 and full[0]["kwh_dju"] == pytest.approx(8, abs=0.1)
    assert days[-1]["today"] and not days[-1]["complete"]
    det = Consumption(db).day_detail(full[0]["date"])
    assert len(det["hours"]) in (23, 24, 25)
    assert sum(h["heating"] for h in det["hours"]) == pytest.approx(96, abs=0.5)
    assert det["summary"]["date"] == full[0]["date"]


def test_spread_ignores_counter_jump():
    # 20 MWh en 15 min : impossible pour une chaudière, ignoré ; la suite est comptée.
    out = spread_hourly([(0, 0), (900, 20_000_000), (4500, 20_005_000)])
    assert sum(out.values()) == pytest.approx(5.0)


def test_days_without_consumption_are_listed(tmp_path):
    db = DB(tmp_path / "t.db")
    midnight = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    t = (midnight - timedelta(days=4)).timestamp() - 900
    wh = 0.0
    while t <= time.time():
        flat = midnight - timedelta(days=2) <= datetime.fromtimestamp(t).astimezone() < midnight - timedelta(days=1)
        if not flat:
            wh += 500
        db.add_reading("heating", wh, ts=t)
        t += 3600
    days = Consumption(db).days(6)
    zero = [d for d in days if d["date"] == (midnight - timedelta(days=2)).strftime("%Y-%m-%d")]
    assert zero and zero[0]["heating"] < 0.5 and zero[0]["complete"]  # seul le débord du relevé de minuit
    assert len(days) == 6  # du jour du 1er relevé (23 h 45) à aujourd'hui
