import time
from datetime import datetime, timedelta

from app import tips
from app.db import DB


def seed(db, days=15, weekend_extra=True):
    """Relevés horaires : 3 kWh/h en confort (6-9 h, 17-23 h ; 9-23 h le week-end), 1 kWh/h en éco, 5 °C dehors."""
    start = (datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days)).timestamp()
    wh = 0.0
    t = start - 3600
    while t <= time.time():
        dt = datetime.fromtimestamp(t)
        we = dt.weekday() >= 5 and weekend_extra
        on = (9 <= dt.hour < 23) if we else (6 <= dt.hour < 9 or 17 <= dt.hour < 23)
        wh += 3000 if on else 1000
        db.add_reading("heating", wh, ts=t + 3600)
        db.add_reading("dhw", wh / 30, ts=t + 3600)
        db.execute("INSERT OR REPLACE INTO weather(ts, temp) VALUES (?,?)", (t // 3600 * 3600, 5.0))
        db.execute("INSERT INTO targets(ts, target, kind) VALUES (?,?,?)", (t + 60, 20.0 if on else 18.0, "planning"))
        t += 3600


def test_not_ready(tmp_path):
    db = DB(tmp_path / "t.db")
    seed(db, days=3)
    out = tips.compute(db, 0.1)
    assert out["tips"] == [] and out["days"] < out["needed"]


def test_comfort_and_weekend(tmp_path):
    db = DB(tmp_path / "t.db")
    seed(db)
    out = tips.compute(db, 0.1)
    ids = [t["id"] for t in out["tips"]]
    assert "comfort" in ids and "weekend" in ids
    we = next(t for t in out["tips"] if t["id"] == "weekend")
    assert "22 h au lieu de 23 h" in we["text"]
    # Une heure de confort (3 kWh) remplacée par une heure d'éco (1 kWh), 2 jours par semaine.
    assert we["gain"] == round(2 * 2 * 30.4 / 7 * 0.1, 1)
    assert out["total_gain"] == round(sum(t["gain"] for t in out["tips"]), 1)


def test_no_weekend_tip_when_same(tmp_path):
    db = DB(tmp_path / "t.db")
    seed(db, weekend_extra=False)
    assert "weekend" not in [t["id"] for t in tips.compute(db, 0.1)["tips"]]


def test_short_cycles_and_hidden(tmp_path):
    db = DB(tmp_path / "t.db")
    seed(db)
    out = tips.compute(db, 0.1, short_cycle={"per_hour": 9.0}, short_cycle_limit=6, hidden={"comfort": time.time()})
    ids = [t["id"] for t in out["tips"]]
    assert "short_cycles" in ids and "comfort" not in ids and out["hidden"] == ["comfort"]
    old = tips.compute(db, 0.1, hidden={"comfort": time.time() - 31 * 86400})
    assert "comfort" in [t["id"] for t in old["tips"]]
