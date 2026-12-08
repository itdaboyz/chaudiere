"""Planning multi-consignes simulé sur les 2 niveaux de la chaudière.

Principe :
- la chaudière reste en mode programme (internalScheduling), le thermostat affiche son mode normal ;
- le serveur écrit le programme horaire n°1 de la chaudière : les créneaux « chauds » d'une
  journée deviennent des plages confort (3 maximum par jour), les autres des plages éco ;
- avant chaque créneau, le serveur réécrit la température du niveau concerné ;
- le serveur ne pose jamais de dérogation : une dérogation active vient donc du thermostat.
"""

from __future__ import annotations

import json

import copy
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

DEFAULT_PRESETS = [
    {"id": "confort", "name": "Confort", "temp": 20.0, "color": "#0F766E"},
    {"id": "eco", "name": "Éco", "temp": 18.0, "color": "#60A5FA"},
]


def _slots(*pairs: tuple[str, str]) -> list[dict]:
    return [{"start": s, "preset": p} for s, p in pairs]


# Planning générique, utilisé seulement si le programme de la chaudière n'a pas pu être lu au premier
# démarrage (cf. Controller._adopt_boiler_program, qui reprend le programme réel de la chaudière).
_WEEKDAY = _slots(("00:00", "eco"), ("06:30", "confort"), ("08:00", "eco"), ("18:00", "confort"), ("22:30", "eco"))
_WEEKEND = _slots(("00:00", "eco"), ("08:00", "confort"), ("22:30", "eco"))
DEFAULT_WEEK = {str(d): _WEEKDAY for d in range(5)} | {"5": _WEEKEND, "6": _WEEKEND}

DEFAULT_COLD = {"enabled": False, "threshold": 2.0, "min_temp": 18.0, "advance_min": 30, "lat": None, "lon": None}


def hm(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def fmt(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class PlanningError(ValueError):
    pass


@dataclass
class Slot:
    day: int
    start: int  # minutes depuis minuit
    preset: dict
    level: str  # comfort | eco


def normalize_week(week: dict, presets: list[dict]) -> dict:
    """Trie les créneaux, vérifie les préréglages, ajoute un créneau à 00:00 si besoin."""
    ids = {p["id"] for p in presets}
    out: dict[str, list[dict]] = {}
    for d in range(7):
        slots = sorted(copy.deepcopy(week.get(str(d), [])), key=lambda s: hm(s["start"]))
        for s in slots:
            if s["preset"] not in ids:
                raise PlanningError(f"Consigne inconnue : {s['preset']}")
            if not 0 <= hm(s["start"]) < 1440:
                raise PlanningError(f"Heure invalide : {s['start']}")
        # dédoublonnage des heures
        seen, uniq = set(), []
        for s in slots:
            if s["start"] not in seen:
                uniq.append(s)
                seen.add(s["start"])
        out[str(d)] = uniq
    for d in range(7):
        if not out[str(d)] or out[str(d)][0]["start"] != "00:00":
            prev = next((out[str((d - k) % 7)][-1] for k in range(1, 8) if out[str((d - k) % 7)]), None)
            if prev is None:
                raise PlanningError("Le planning est vide")
            out[str(d)].insert(0, {"start": "00:00", "preset": prev["preset"]})
    return out


class Plan:
    def __init__(self, presets: list[dict], week: dict):
        self.presets = {p["id"]: p for p in presets}
        self.week = normalize_week(week, presets)
        self.days: list[list[Slot]] = []
        for d in range(7):
            raw = self.week[str(d)]
            temps = [float(self.presets[s["preset"]]["temp"]) for s in raw]
            hi, lo = max(temps), min(temps)
            mid = (hi + lo) / 2
            slots = []
            for s, t in zip(raw, temps):
                level = "comfort" if hi == lo or t >= mid else "eco"
                slots.append(Slot(d, hm(s["start"]), self.presets[s["preset"]], level))
            self.days.append(slots)
        for d, ranges in enumerate(self.comfort_ranges()):
            if len(ranges) > 3:
                raise PlanningError(
                    f"{['Lundi','Mardi','Mercredi','Jeudi','Vendredi','Samedi','Dimanche'][d]} : "
                    f"{len(ranges)} plages chaudes, la chaudière en accepte 3 au maximum"
                )

    def comfort_ranges(self, advance_min: int = 0) -> list[list[tuple[int, int]]]:
        out = []
        for d, slots in enumerate(self.days):
            ranges: list[tuple[int, int]] = []
            for i, s in enumerate(slots):
                end = slots[i + 1].start if i + 1 < len(slots) else 1440
                if s.level != "comfort":
                    continue
                if ranges and ranges[-1][1] == s.start:
                    ranges[-1] = (ranges[-1][0], end)
                else:
                    ranges.append((s.start, end))
            if advance_min:
                ranges = [(max(0, a - advance_min) if a > 0 else a, b) for a, b in ranges]
                merged: list[tuple[int, int]] = []
                for a, b in ranges:
                    if merged and a <= merged[-1][1]:
                        merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
                    else:
                        merged.append((a, b))
                ranges = merged
            out.append(ranges)
        return out

    def boiler_program(self, advance_min: int = 0) -> list[dict]:
        """Programme au format de core:TimeProgramXState (3 plages par jour, complétées par 00:00-00:00)."""
        prog = []
        for d, ranges in enumerate(self.comfort_ranges(advance_min)):
            entries = [{"start": fmt(a), "end": fmt(b)} for a, b in ranges]
            entries += [{"start": "00:00", "end": "00:00"}] * (3 - len(entries))
            prog.append({DAYS[d]: entries})
        return prog

    # ------------------------------------------------------------ navigation
    def slot_at(self, when: datetime) -> tuple[Slot, datetime]:
        """Créneau en cours et son heure de début."""
        d, m = when.weekday(), when.hour * 60 + when.minute
        cur = [s for s in self.days[d] if s.start <= m][-1]
        start = when.replace(hour=cur.start // 60, minute=cur.start % 60, second=0, microsecond=0)
        return cur, start

    def iter_slots(self, when: datetime, count: int = 30):
        """Créneaux suivants (sans le créneau en cours) avec leur date de début."""
        base = when.replace(hour=0, minute=0, second=0, microsecond=0)
        m = when.hour * 60 + when.minute
        n = 0
        for k in range(8):
            day = base + timedelta(days=k)
            for s in self.days[day.weekday()]:
                if k == 0 and s.start <= m:
                    continue
                yield s, day + timedelta(minutes=s.start)
                n += 1
                if n >= count:
                    return

    def next_change(self, when: datetime) -> tuple[Slot, datetime] | None:
        cur, _ = self.slot_at(when)
        for s, at in self.iter_slots(when):
            if s.preset["id"] != cur.preset["id"]:
                return s, at
        return None

    def next_level_slot(self, when: datetime, level: str) -> Slot | None:
        for s, _ in self.iter_slots(when, count=40):
            if s.level == level:
                return s
        return None


def slot_temp(slot: Slot, cold_active: bool, cold: dict) -> float:
    t = float(slot.preset["temp"])
    if cold_active and slot.level == "eco":
        t = max(t, float(cold.get("min_temp", t)))
    return round(t * 2) / 2  # pas de 0,5 °C


def desired_targets(plan: Plan, when: datetime, cold_active: bool, cold: dict,
                    manual: dict | None) -> dict[str, Any]:
    """Températures confort et éco à écrire maintenant dans la chaudière."""
    cur, start = plan.slot_at(when)
    out: dict[str, Any] = {"level": cur.level, "slot": cur.preset["id"], "slot_start": start}
    for level in ("comfort", "eco"):
        s = cur if cur.level == level else plan.next_level_slot(when, level)
        out[level] = slot_temp(s, cold_active, cold) if s else None
    out["current"] = out[cur.level]
    if manual and manual.get("until", 0) > when.timestamp():
        out[manual["level"]] = float(manual["temp"])
        if manual["level"] == cur.level:
            out["current"] = float(manual["temp"])
        out["manual"] = True
    return out


def week_from_program(prog: Any, comfort: str = "confort", eco: str = "eco") -> dict | None:
    """Planning confort/éco équivalent à un programme chaudière (core:TimeProgramXState)."""
    ranges = program_ranges(prog)
    if ranges is None:
        return None
    week = {}
    for d, day in enumerate(ranges):
        slots = [{"start": "00:00", "preset": eco}]
        for a, b in sorted(day, key=lambda r: hm(r[0])):
            if slots[-1]["start"] == a:
                slots[-1]["preset"] = comfort
            else:
                slots.append({"start": a, "preset": comfort})
            if hm(b) < 1440:
                slots.append({"start": b, "preset": eco})
        week[str(d)] = slots
    return week


def program_ranges(prog: Any) -> list[list[tuple[str, str]]] | None:
    """Normalise un programme chaudière pour comparaison (ignore les plages vides)."""
    if isinstance(prog, str):  # certaines versions renvoient le programme en texte JSON
        try:
            prog = json.loads(prog)
        except ValueError:
            return None
    if not isinstance(prog, list) or len(prog) != 7:
        return None
    out = []
    for i, day in enumerate(prog):
        entries = day.get(DAYS[i]) if isinstance(day, dict) else None
        if entries is None:
            return None
        out.append([(e["start"], e["end"]) for e in entries if not (e["start"] == "00:00" and e["end"] == "00:00")])
    return out


def datetime_param(dt: datetime) -> dict:
    """Format des dates Overkiz (core:AbsenceEndDateTimeState)."""
    return {"year": dt.year, "month": dt.month, "day": dt.day, "hour": dt.hour, "minute": dt.minute}


def now_local() -> datetime:
    return datetime.now().astimezone()


def ts_local(ts: float) -> datetime:
    return datetime.fromtimestamp(ts).astimezone()


def is_fresh(ts: float | None, max_age: float) -> bool:
    return ts is not None and time.time() - ts < max_age
