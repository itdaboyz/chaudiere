"""Pistes d'économie tirées des relevés : chaque piste chiffre un réglage précis, à froid égal.

Repères utilisés (ordres de grandeur ADEME, chaudière gaz à condensation) :
- 1 °C de consigne en moins ≈ 7 % du chauffage des heures concernées ;
- cycles courts : baisser l'eau de chauffage de 80 à 70 °C ≈ 4 % du chauffage.
Une piste n'est proposée que si le gain dépasse MIN_GAIN €/mois ; masquée, elle revient après 30 jours.
"""

from __future__ import annotations

import time
from datetime import datetime

from .conso import Consumption

MIN_DAYS = 7
MIN_GAIN = 2.0          # €/mois
PER_DEGREE = 0.07
SHORT_CYCLE_GAIN = 0.04
MONTH = 30.4
HIDE_DAYS = 30


def _mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def compute(db, price: float, short_cycle: dict | None = None, short_cycle_limit: float = 6.0,
            hidden: dict | None = None, now: float | None = None) -> dict:
    now = now or time.time()
    c = Consumption(db)
    days = [d for d in c.days(30) if d["complete"]][-21:]
    out: dict = {"days": len(days), "needed": MIN_DAYS, "tips": [], "ok": [], "price": price}
    if len(days) < MIN_DAYS:
        return out
    since = datetime.strptime(days[0]["date"], "%Y-%m-%d").astimezone().timestamp()
    heat = c.hourly(since)["heating"]
    targets: dict[float, list[float]] = {}
    for r in db.query("SELECT ts, target FROM targets WHERE ts >= ? AND target IS NOT NULL", (since,)):
        targets.setdefault(r["ts"] // 3600 * 3600, []).append(r["target"])
    tmean = {h: sum(v) / len(v) for h, v in targets.items()}
    low = min(tmean.values()) if tmean else None
    names = {d["date"] for d in days}
    out["from"], out["to"] = days[0]["date"], days[-1]["date"]

    heat_day = _mean([d["heating"] for d in days]) or 0.0
    dhw_day = _mean([d["dhw"] for d in days]) or 0.0
    out["summary"] = {"heating_per_day": round(heat_day, 1), "dhw_per_day": round(dhw_day, 1)}

    # Heures « chaudes » (consigne au-dessus de l'éco) et leur part du chauffage.
    warm_kwh, eco_kwh, warm_h, eco_h, top = 0.0, 0.0, 0, 0, None
    for h, kwh in heat.items():
        if datetime.fromtimestamp(h).astimezone().strftime("%Y-%m-%d") not in names or h not in tmean or low is None:
            continue
        if tmean[h] > low + 0.25:
            warm_kwh, warm_h = warm_kwh + kwh, warm_h + 1
            top = max(top or 0, tmean[h])
        else:
            eco_kwh, eco_h = eco_kwh + kwh, eco_h + 1
    n = len(days)

    # 1. Un demi-degré de moins en confort.
    if warm_h and top and top > 19:
        gain = warm_kwh / n * PER_DEGREE * 0.5 * MONTH * price
        if gain >= MIN_GAIN:
            out["tips"].append({
                "id": "comfort", "icon": "temp", "gain": round(gain, 1),
                "title": f"Confort à {_fr(top - 0.5)}° au lieu de {_fr(top)}°",
                "text": f"Le confort occupe {_fr(warm_h / n)} h par jour et {round(100 * warm_kwh / max(warm_kwh + eco_kwh, 1e-9))} % du chauffage. "
                        f"Un demi-degré de moins en économise environ {_fr(PER_DEGREE * 50)} %.",
                "stats": [["Confort", f"{_fr(warm_h / n)} h/j"], ["Chauffage en confort", f"{round(warm_kwh / n)} kWh/j"],
                          ["Gain", f"~{_fr(gain)} €/mois"]],
                "action": "planning"})

    # 2. Week-end contre semaine, ramenés au froid (kWh par degré-jour).
    we = [d for d in days if d["kwh_dju"] and _weekday(d["date"]) >= 5]
    wd = [d for d in days if d["kwh_dju"] and _weekday(d["date"]) < 5]
    if len(we) >= 2 and len(wd) >= 4:
        r_we, r_wd = _mean([d["kwh_dju"] for d in we]), _mean([d["kwh_dju"] for d in wd])
        dju = _mean([d["dju"] for d in days])
        extra = (r_we - r_wd) / r_wd
        if extra >= 0.1:
            prof = {k: _profile(heat, ds, dju) for k, ds in (("weekday", wd), ("weekend", we))}
            # Gain d'une heure d'éco de plus le soir : dernière heure chaude du soir le week-end,
            # comparée à une heure de nuit en éco.
            warm_we = _warm_hours(tmean, we, low)
            evening = [h for h in range(17, 24) if warm_we[h]]
            night = _mean([prof["weekend"][h] for h in range(0, 5)]) or 0.0
            gain = None
            if evening:
                last = evening[-1]
                gain = max(0.0, prof["weekend"][last] - night) * 2 * MONTH / 7 * price
            out["tips"].append({
                "id": "weekend", "icon": "cal", "gain": round(gain, 1) if gain else None,
                "title": f"Le week-end coûte {round(extra * 100)} % de plus",
                "text": f"{round(r_we * dju)} kWh par jour le week-end contre {round(r_wd * dju)} en semaine, au même froid."
                        + (f" Passer en éco à {evening[-1]} h au lieu de {evening[-1] + 1} h le samedi et le dimanche." if evening else ""),
                "stats": [["Semaine", f"{round(r_wd * dju)} kWh/j"], ["Week-end", f"{round(r_we * dju)} kWh/j"],
                          ["Écart", f"+{_fr((r_we - r_wd) * dju * price, 2)} €/j"]],
                "chart": {"a": [round(v, 2) for v in prof["weekday"]], "b": [round(v, 2) for v in prof["weekend"]],
                          "la": "Semaine", "lb": "Week-end"},
                "note": f"Sur {len(we)} jours de week-end et {len(wd)} de semaine, ramenés aux degrés-jours.",
                "action": "planning"})

    # 3. Cycles courts du brûleur.
    if short_cycle and short_cycle.get("per_hour") is not None and short_cycle["per_hour"] >= short_cycle_limit:
        gain = heat_day * SHORT_CYCLE_GAIN * MONTH * price
        if gain >= MIN_GAIN:
            out["tips"].append({
                "id": "short_cycles", "icon": "flame", "gain": round(gain, 1),
                "title": "Brûleur en cycles courts",
                "text": f"{_fr(short_cycle['per_hour'])} démarrages par heure en moyenne. Baisser l'eau de chauffage maximale "
                        "(par exemple de 80 à 70 °C, au menu de la chaudière) allonge les cycles et améliore la condensation.",
                "stats": [["Démarrages", f"{_fr(short_cycle['per_hour'])}/h"], ["Seuil", f"{_fr(short_cycle_limit)}/h"],
                          ["Gain", f"~{_fr(gain)} €/mois"]],
                "action": None})

    # Ce qui va déjà bien.
    total = heat_day + dhw_day
    if total and dhw_day / total < 0.15:
        out["ok"].append(f"Eau chaude : {round(100 * dhw_day / total)} % de la conso.")
    if eco_h and warm_h and eco_kwh / eco_h < 0.8 * warm_kwh / warm_h:
        out["ok"].append(f"En éco, la chaudière consomme {round(100 * (1 - (eco_kwh / eco_h) / (warm_kwh / warm_h)))} % de moins par heure qu'en confort.")

    hidden = {k: v for k, v in (hidden or {}).items() if now - v < HIDE_DAYS * 86400}
    out["hidden"] = [t["id"] for t in out["tips"] if t["id"] in hidden]
    out["tips"] = sorted([t for t in out["tips"] if t["id"] not in hidden], key=lambda t: -(t["gain"] or 0))
    out["total_gain"] = round(sum(t["gain"] or 0 for t in out["tips"]), 1)
    return out


def _fr(v: float, digits: int = 1) -> str:
    return f"{v:.{digits}f}".rstrip("0").rstrip(".").replace(".", ",") if digits else str(round(v))


def _weekday(day: str) -> int:
    return datetime.strptime(day, "%Y-%m-%d").weekday()


def _profile(heat: dict[float, float], ds: list[dict], dju: float) -> list[float]:
    """Conso moyenne par heure de ces jours, chaque jour ramené au même froid (degrés-jours moyens)."""
    acc = [[] for _ in range(24)]
    names = {d["date"]: d for d in ds}
    for h, kwh in heat.items():
        dt = datetime.fromtimestamp(h).astimezone()
        d = names.get(dt.strftime("%Y-%m-%d"))
        if d and d["dju"]:
            acc[dt.hour].append(kwh * dju / d["dju"])
    return [_mean(a) or 0.0 for a in acc]


def _warm_hours(tmean: dict[float, float], ds: list[dict], low: float | None) -> list[bool]:
    """Heures où la consigne dépasse l'éco la plupart de ces jours."""
    names = {d["date"] for d in ds}
    cnt, tot = [0] * 24, [0] * 24
    for h, t in tmean.items():
        dt = datetime.fromtimestamp(h).astimezone()
        if dt.strftime("%Y-%m-%d") in names and low is not None:
            tot[dt.hour] += 1
            cnt[dt.hour] += t > low + 0.25
    return [tot[i] > 0 and cnt[i] / tot[i] > 0.5 for i in range(24)]
