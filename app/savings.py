"""Estimation des économies apportées par l'appli.

Chauffage : méthode des degrés-heures. La consommation de chauffage est à peu près
proportionnelle, heure par heure, à l'écart entre la consigne et la température dehors.
On compare cet écart avec l'ancien programme Cozytouch et avec la consigne réellement visée,
puis on convertit la différence en kWh grâce au rapport kWh mesurés / degrés-heures réels.

Eau chaude : mesure avant/après. Moyenne de kWh par jour sur les 14 jours complets avant
l'activation du planning d'eau chaude, comparée à chaque jour complet après.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable

WINTER_DAYS = 227  # 1er octobre → 15 mai


def degree_hours(target: float | None, outside: float) -> float:
    return 0.0 if target is None else max(0.0, target - outside)


def heating_savings(
    hours: list[tuple[datetime, float, float]],
    baseline_target: Callable[[datetime], float],
    heating_kwh: float,
) -> dict | None:
    """hours : (début de l'heure, consigne visée en moyenne, température dehors)."""
    dh_new = dh_old = 0.0
    for start, target, outside in hours:
        dh_new += degree_hours(target, outside)
        dh_old += degree_hours(baseline_target(start), outside)
    if dh_new <= 0 or not hours:
        return None
    k = heating_kwh / dh_new  # kWh par degré-heure, mesuré sur ta maison
    saved = k * (dh_old - dh_new)
    return {
        "kwh": round(saved, 1),
        "pct": round(100 * (dh_old - dh_new) / dh_old, 1) if dh_old > 0 else 0.0,
        "hours": len(hours),
        "kwh_per_dh": round(k, 4),
    }


def dhw_savings(per_day: dict[str, float], since: datetime | None, today: str) -> dict:
    """per_day : kWh eau chaude par jour (AAAA-MM-JJ). Jours incomplets exclus (aujourd'hui, jour d'activation)."""
    if since is None:
        return {"status": "off"}
    since_day = since.strftime("%Y-%m-%d")
    first_ref = (since - timedelta(days=14)).strftime("%Y-%m-%d")
    days = sorted(d for d in per_day if d != today)
    ref = [per_day[d] for d in days if first_ref <= d < since_day]
    after = [per_day[d] for d in days if d > since_day]
    if len(ref) < 3:
        return {"status": "reference", "ref_days": len(ref)}
    base = sum(ref) / len(ref)
    saved = sum(base - v for v in after)
    return {
        "status": "ok" if after else "waiting",
        "kwh": round(saved, 1),
        "pct": round(100 * saved / (base * len(after)), 1) if after and base > 0 else 0.0,
        "ref_days": len(ref),
        "days": len(after),
        "base_kwh_day": round(base, 2),
    }
