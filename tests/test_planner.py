from datetime import datetime

import pytest

from app import planner as P

PRESETS = [
    {"id": "reveil", "name": "Réveil", "temp": 20.0},
    {"id": "soiree", "name": "Soirée", "temp": 20.5},
    {"id": "absent", "name": "Absent", "temp": 17.0},
    {"id": "nuit", "name": "Nuit", "temp": 17.5},
]
DAY = [
    {"start": "00:00", "preset": "nuit"},
    {"start": "06:00", "preset": "reveil"},
    {"start": "07:30", "preset": "absent"},
    {"start": "17:30", "preset": "soiree"},
    {"start": "22:30", "preset": "nuit"},
]
WEEK = {str(d): DAY for d in range(7)}
COLD = {"min_temp": 18.0}


def at(h, m, day=7):  # 7 déc. 2026 = lundi
    return datetime(2026, 12, day, h, m).astimezone()


def test_default_week_matches_boiler_program():
    plan = P.Plan(P.DEFAULT_PRESETS, P.DEFAULT_WEEK)
    prog = plan.boiler_program()
    assert prog[0] == {"monday": [{"start": "06:30", "end": "08:00"}, {"start": "18:00", "end": "22:30"},
                                  {"start": "00:00", "end": "00:00"}]}
    assert prog[5]["saturday"][0] == {"start": "08:00", "end": "22:30"}


def test_week_from_program_roundtrip():
    week = {**P.DEFAULT_WEEK,
            "2": [{"start": "00:00", "preset": "confort"}, {"start": "09:00", "preset": "eco"}],
            "6": [{"start": "00:00", "preset": "eco"}, {"start": "07:00", "preset": "confort"}]}
    prog = P.Plan(P.DEFAULT_PRESETS, week).boiler_program()
    back = P.week_from_program(prog)
    assert P.Plan(P.DEFAULT_PRESETS, back).boiler_program() == prog
    assert back["0"] == P.DEFAULT_WEEK["0"]
    assert back["2"] == week["2"]
    assert back["6"] == week["6"]
    assert P.week_from_program("pas un programme") is None


def test_levels_and_ranges():
    plan = P.Plan(PRESETS, WEEK)
    assert [s.level for s in plan.days[0]] == ["eco", "comfort", "eco", "comfort", "eco"]
    assert plan.comfort_ranges()[0] == [(360, 450), (1050, 1350)]


def test_desired_targets_follow_slots():
    plan = P.Plan(PRESETS, WEEK)
    w = P.desired_targets(plan, at(6, 30), False, COLD, None)
    assert (w["level"], w["comfort"], w["eco"]) == ("comfort", 20.0, 17.0)  # éco préparé pour « Absent »
    w = P.desired_targets(plan, at(12, 0), False, COLD, None)
    assert (w["level"], w["comfort"], w["eco"]) == ("eco", 20.5, 17.0)  # confort préparé pour « Soirée »
    w = P.desired_targets(plan, at(23, 0), False, COLD, None)
    assert (w["level"], w["eco"], w["comfort"]) == ("eco", 17.5, 20.0)


def test_cold_raises_eco_and_advances_program():
    plan = P.Plan(PRESETS, WEEK)
    w = P.desired_targets(plan, at(12, 0), True, COLD, None)
    assert w["eco"] == 18.0
    assert plan.comfort_ranges(30)[0] == [(330, 450), (1020, 1350)]


def test_manual_override_until_next_slot():
    plan = P.Plan(PRESETS, WEEK)
    now = at(12, 0)
    manual = {"level": "eco", "temp": 19.0, "until": at(17, 30).timestamp()}
    w = P.desired_targets(plan, now, False, COLD, manual)
    assert w["eco"] == 19.0 and w["current"] == 19.0 and w["manual"]
    w = P.desired_targets(plan, at(18, 0), False, COLD, manual)
    assert not w.get("manual")


def test_too_many_comfort_ranges_rejected():
    day = [{"start": f"{h:02d}:00", "preset": "reveil" if h % 2 else "absent"} for h in range(0, 10)]
    with pytest.raises(P.PlanningError):
        P.Plan(PRESETS, {str(d): day for d in range(7)})


def test_missing_midnight_slot_is_carried_over():
    week = {str(d): [{"start": "06:00", "preset": "reveil"}, {"start": "22:00", "preset": "nuit"}] for d in range(7)}
    plan = P.Plan(PRESETS, week)
    assert plan.week["0"][0] == {"start": "00:00", "preset": "nuit"}


def test_next_change_and_program_compare():
    plan = P.Plan(PRESETS, WEEK)
    s, when = plan.next_change(at(23, 0))
    assert s.preset["id"] == "reveil" and when.hour == 6 and when.day == 8
    assert P.program_ranges(plan.boiler_program()) == P.program_ranges(plan.boiler_program())


# ------------------------------------------------------------ économies
from datetime import datetime as _dt

from app import savings as SV


def test_heating_savings_lower_setpoint_saves():
    hours = [(_dt(2026, 12, 8, h), 18.0, 5.0) for h in range(24)]  # visé : 18° toute la journée
    res = SV.heating_savings(hours, lambda dt: 20.0, heating_kwh=26.0)  # ancien : 20°
    # 13 DH réels/h contre 15 avant → k = 26/(13*24), économie = k * 2 * 24 = 4 kWh
    assert res["kwh"] == 4.0
    assert res["pct"] == round(100 * 2 / 15, 1)


def test_heating_savings_needs_data():
    assert SV.heating_savings([], lambda dt: 20.0, 10.0) is None


def test_dhw_savings_reference_then_ok():
    since = _dt(2026, 12, 10, 12)
    per_day = {f"2026-12-0{d}": 2.0 for d in range(5, 10)}  # 5 jours de référence à 2 kWh
    per_day.update({"2026-12-10": 1.7, "2026-12-11": 1.5, "2026-12-12": 1.6, "2026-12-13": 9.9})
    res = SV.dhw_savings(per_day, since, today="2026-12-13")
    assert res["status"] == "ok" and res["ref_days"] == 5 and res["days"] == 2
    assert res["kwh"] == 0.9
    assert SV.dhw_savings({"2026-12-09": 2.0}, since, "2026-12-13")["status"] == "reference"
    assert SV.dhw_savings(per_day, None, "2026-12-13")["status"] == "off"


def test_program_ranges_accepts_json_string():
    import json as _json

    from app import planner as P
    plan = P.Plan(P.DEFAULT_PRESETS, P.DEFAULT_WEEK)
    prog = plan.boiler_program()
    assert P.program_ranges(_json.dumps(prog)) == P.program_ranges(prog)
