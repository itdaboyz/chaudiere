"""Consommation : des compteurs cumulés de la chaudière aux kWh par heure, par jour et par mois.

Les compteurs ne sont relevés que toutes les 15 min (et la chaudière ne les fait pas toujours
avancer aussi souvent) : chaque écart entre deux relevés est réparti uniformément sur l'intervalle,
heure par heure. Une journée n'est « complète » que si les relevés l'encadrent entièrement.
La météo horaire sert à calculer les degrés-jours (base 18 °C), pour comparer des périodes
de froid différent.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Iterable

BASE_DJU = 18.0
# Au-delà, un écart entre deux relevés est un saut de compteur (remplacement, erreur du cloud),
# pas une consommation : la chaudière ne brûle pas plus de ~30 kW.
MAX_KW = 45.0
COUNTERS = ("heating", "dhw", "total")


def spread_hourly(readings: Iterable[tuple[float, float]]) -> dict[float, float]:
    """Relevés (ts, Wh) triés -> {début de l'heure (ts): kWh}. Remises à zéro et sauts aberrants ignorés."""
    out: dict[float, float] = {}
    prev = None
    for ts, wh in readings:
        if prev is not None:
            t0, w0 = prev
            delta = (wh - w0) / 1000
            if delta > 0 and ts > t0 and delta / ((ts - t0) / 3600) <= MAX_KW:
                t = t0
                while t < ts:
                    h = t // 3600 * 3600
                    end = min(ts, h + 3600)
                    out[h] = out.get(h, 0.0) + delta * (end - t) / (ts - t0)
                    t = end
        prev = (ts, wh)
    return out


def day_key(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().strftime("%Y-%m-%d")


def day_bounds(day: str) -> tuple[float, float]:
    d = datetime.strptime(day, "%Y-%m-%d")
    # astimezone() sur chaque minuit local : juste aussi les jours de changement d'heure.
    return d.astimezone().timestamp(), (d + timedelta(days=1)).astimezone().timestamp()


def dju(temps: list[float]) -> float | None:
    """Degrés-jours d'une journée à partir des températures horaires (au moins 20 h)."""
    if len(temps) < 20:
        return None
    return round(max(0.0, BASE_DJU - sum(temps) / len(temps)), 1)


class Consumption:
    def __init__(self, db):
        self.db = db

    def _readings(self, name: str, since: float) -> list[tuple[float, float]]:
        # Le relevé juste avant `since` sert de point de départ.
        before = self.db.query("SELECT ts, wh FROM readings WHERE counter = ? AND ts < ? ORDER BY ts DESC LIMIT 1",
                               (name, since))
        rows = self.db.query("SELECT ts, wh FROM readings WHERE counter = ? AND ts >= ? ORDER BY ts", (name, since))
        return [(r["ts"], r["wh"]) for r in before + rows]

    def hourly(self, since: float) -> dict[str, dict[float, float]]:
        return {n: spread_hourly(self._readings(n, since)) for n in COUNTERS}

    def coverage(self) -> tuple[float | None, float | None]:
        r = self.db.query("SELECT MIN(ts) AS a, MAX(ts) AS b FROM readings WHERE counter = 'heating'")
        return (r[0]["a"], r[0]["b"]) if r else (None, None)

    def weather(self, since: float) -> dict[float, float]:
        return {r["ts"]: r["temp"] for r in self.db.query("SELECT ts, temp FROM weather WHERE ts >= ?", (since,))}

    # ------------------------------------------------------------ jours
    def days(self, n: int = 31) -> list[dict]:
        now = datetime.now().astimezone()
        since = (now - timedelta(days=n)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        hours = self.hourly(since)
        temps = self.weather(since)
        first, last = self.coverage()
        per: dict[str, dict] = {}
        for name, series in hours.items():
            for h, kwh in series.items():
                if h < since:
                    continue
                per.setdefault(day_key(h), {}).setdefault(name, 0.0)
                per[day_key(h)][name] += kwh
        by_day_t: dict[str, list[float]] = {}
        for h, t in temps.items():
            by_day_t.setdefault(day_key(h), []).append(t)
        # Tous les jours couverts par les relevés, y compris ceux à 0 kWh (aucune chauffe ce jour-là).
        all_days = set(per)
        if first is not None:
            d = datetime.fromtimestamp(max(first, since)).astimezone().date()
            while d <= now.date():
                all_days.add(d.strftime("%Y-%m-%d"))
                d += timedelta(days=1)
        out = []
        for day in sorted(all_days):
            v = per.get(day, {})
            start, end = day_bounds(day)
            heating, dhw = v.get("heating", 0.0), v.get("dhw", 0.0)
            total = heating + dhw if ("heating" in v or "dhw" in v) else v.get("total", 0.0)
            t = by_day_t.get(day, [])
            d = dju(t)
            complete = first is not None and first <= start and last is not None and last >= end - 1800
            out.append({
                "date": day, "heating": round(heating, 2), "dhw": round(dhw, 2), "total": round(total, 2),
                "complete": complete,
                "today": day == now.strftime("%Y-%m-%d"),
                "temp": round(sum(t) / len(t), 1) if t else None, "dju": d,
                "kwh_dju": round(heating / d, 2) if d and d >= 1 and complete else None,
            })
        return out

    def day_detail(self, day: str) -> dict:
        start, end = day_bounds(day)
        hours = {n: spread_hourly(self._readings(n, start - 86400)) for n in COUNTERS}
        temps = self.weather(start)
        targets: dict[float, list[float]] = {}
        for r in self.db.query("SELECT ts, target FROM targets WHERE ts >= ? AND ts < ?", (start, end)):
            if r["target"] is not None:
                targets.setdefault(r["ts"] // 3600 * 3600, []).append(r["target"])
        water: dict[float, list[float]] = {}
        try:
            for r in self.db.query("SELECT ts, flow FROM water WHERE ts >= ? AND ts < ?", (start, end)):
                if r["flow"] is not None:
                    water.setdefault(r["ts"] // 3600 * 3600, []).append(r["flow"])
        except Exception:  # noqa: BLE001  (table absente sur une vieille base)
            pass
        rows = []
        h = start
        while h < end:
            rows.append({
                "ts": h, "hour": datetime.fromtimestamp(h).astimezone().hour,
                "heating": round(hours["heating"].get(h, 0.0), 3), "dhw": round(hours["dhw"].get(h, 0.0), 3),
                "temp": temps.get(h),
                "target": round(sum(targets[h]) / len(targets[h]), 1) if h in targets else None,
                "flow": round(max(water[h]), 1) if h in water else None,
            })
            h += 3600
        summary = next((d for d in self.days(max(2, int((datetime.now().timestamp() - start) / 86400) + 2))
                        if d["date"] == day), None)
        return {"date": day, "hours": rows, "summary": summary}

    # ------------------------------------------------------------ mois
    def months(self, n: int = 12) -> list[dict]:
        now = datetime.now().astimezone()
        first_month = (now.replace(day=1) - timedelta(days=31 * (n - 1))).replace(day=1, hour=0, minute=0,
                                                                                  second=0, microsecond=0)
        hours = self.hourly(first_month.timestamp())
        per: dict[str, dict[str, float]] = {}
        for name, series in hours.items():
            for h, kwh in series.items():
                if h < first_month.timestamp():
                    continue
                m = day_key(h)[:7]
                per.setdefault(m, {}).setdefault(name, 0.0)
                per[m][name] += kwh
        days: dict[str, int] = {}
        full_kwh: dict[str, float] = {}
        for d in self.days(400):
            if d["complete"]:
                m = d["date"][:7]
                days[m] = days.get(m, 0) + 1
                full_kwh[m] = full_kwh.get(m, 0.0) + d["total"]
        return [{"month": m, "heating": round(v.get("heating", 0.0), 1), "dhw": round(v.get("dhw", 0.0), 1),
                 "total": round(v.get("heating", 0.0) + v.get("dhw", 0.0), 1), "complete_days": days.get(m, 0),
                 "per_day": round(full_kwh[m] / days[m], 1) if days.get(m) else None}
                for m, v in sorted(per.items())]


def compare_weeks(days: list[dict]) -> dict | None:
    """7 derniers jours complets contre les 7 précédents, chauffage ramené aux degrés-jours."""
    full = [d for d in days if d["complete"]]
    if len(full) < 10:
        return None
    cur, prev = full[-7:], full[-14:-7]

    def agg(ds: list[dict]) -> dict:
        heat = sum(d["heating"] for d in ds)
        dj = sum(d["dju"] or 0 for d in ds) if all(d["dju"] is not None for d in ds) else None
        return {"from": ds[0]["date"], "to": ds[-1]["date"], "days": len(ds), "heating": round(heat, 1),
                "heating_per_day": round(heat / len(ds), 1),
                "dhw_per_day": round(sum(d["dhw"] for d in ds) / len(ds), 1), "dju": round(dj, 1) if dj is not None else None,
                "kwh_dju": round(heat / dj, 2) if dj and dj >= 3 else None,
                "temp": round(sum(d["temp"] for d in ds) / len(ds), 1) if all(d["temp"] is not None for d in ds) else None}

    return {"current": agg(cur), "previous": agg(prev)}
