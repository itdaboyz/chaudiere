"""Référence des économies quand elle reprend un planning fait de consignes personnalisées."""

from types import SimpleNamespace

from app import planner as P
from app.controller import Controller
from app.db import DB

PRESETS = [
    {"id": "confort", "name": "Confort", "temp": 20.0, "color": "#0F766E"},
    {"id": "eco", "name": "Éco", "temp": 18.0, "color": "#60A5FA"},
    {"id": "matin-ab12", "name": "Matin", "temp": 20.5, "color": "#F59E0B"},
]
WEEK = {str(d): [{"start": "00:00", "preset": "eco"}, {"start": "06:00", "preset": "matin-ab12"},
                 {"start": "08:00", "preset": "eco"}] for d in range(7)}


def ctl(tmp_path) -> Controller:
    db = DB(tmp_path / "t.db")
    db.set_setting("presets", PRESETS)
    db.set_setting("week", WEEK)
    db.set_setting("baseline_week", WEEK)  # cas d'une base créée avant la sauvegarde des consignes
    return Controller(SimpleNamespace(on=lambda cb: None), db, None)


def test_baseline_with_custom_presets(tmp_path):
    c = ctl(tmp_path)
    plan = c.baseline_plan()
    assert plan.days[0][1].preset["temp"] == 20.5


def test_baseline_with_deleted_preset_falls_back(tmp_path):
    c = ctl(tmp_path)
    c.db.set_setting("presets", PRESETS[:2])
    assert c.baseline_plan().week == P.Plan(P.DEFAULT_PRESETS, P.DEFAULT_WEEK).week
