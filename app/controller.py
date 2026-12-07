"""Orchestration : applique le planning, gère l'absence, la météo, les relevés et les alertes."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Any

import httpx

from . import planner as P
from .boiler import Boiler
from .db import DB
from .notify import Notifier

log = logging.getLogger(__name__)

COUNTERS = {"counter_total": "total", "counter_heating": "heating", "counter_dhw": "dhw"}


class Controller:
    def __init__(self, boiler: Boiler, db: DB, notifier: Notifier):
        self.boiler = boiler
        self.db = db
        self.notifier = notifier
        self.outside: dict[str, Any] = {"temp": None, "ts": None, "error": None}
        self._tasks: list[asyncio.Task] = []
        self._kick = asyncio.Event()
        self._mode_warned = False
        boiler.on(self._on_event)

    # ---------------------------------------------------------------- réglages
    def setting(self, key: str, default: Any = None) -> Any:
        return self.db.get_setting(key, default)

    @property
    def presets(self) -> list[dict]:
        return self.setting("presets", P.DEFAULT_PRESETS)

    @property
    def week(self) -> dict:
        return self.setting("week", P.DEFAULT_WEEK)

    @property
    def cold(self) -> dict:
        return {**P.DEFAULT_COLD, **self.setting("cold", {})}

    def plan(self) -> P.Plan:
        return P.Plan(self.presets, self.week)

    def cold_active(self) -> bool:
        c = self.cold
        t = self.outside.get("temp")
        return bool(c["enabled"]) and t is not None and P.is_fresh(self.outside.get("ts"), 3 * 3600) and t < c["threshold"]

    def absence(self) -> dict | None:
        a = self.setting("absence")
        if a and a.get("end_ts", 0) + 600 < time.time():
            return None
        return a

    # ---------------------------------------------------------------- boucles
    def start(self) -> None:
        loop = asyncio.get_running_loop()
        self._tasks = [
            loop.create_task(self._loop(self.reconcile, 60, "planning")),
            loop.create_task(self._loop(self.update_weather, 1800, "météo")),
            loop.create_task(self._loop(self.record_readings, 900, "relevés")),
        ]

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()

    async def _loop(self, fn, every: float, name: str) -> None:
        await asyncio.sleep(3)
        while True:
            try:
                if self.boiler.connected:
                    await fn()
            except asyncio.CancelledError:
                return
            except Exception as exc:  # noqa: BLE001
                log.exception(name)
                self.db.log("error", "system", f"Erreur interne ({name})", {"erreur": str(exc)})
            try:
                await asyncio.wait_for(self._kick.wait(), timeout=every) if name == "planning" else await asyncio.sleep(every)
            except asyncio.TimeoutError:
                pass
            if name == "planning":
                self._kick.clear()

    def kick(self) -> None:
        """Demande une réévaluation immédiate du planning."""
        self._kick.set()

    # -------------------------------------------------------------- événements
    async def _on_event(self, kind: str, data: dict) -> None:
        if kind == "states" and data["role"] == "zone":
            ch = data["changed"]
            if "core:DerogationOnOffState" in ch:
                old, new = ch["core:DerogationOnOffState"]
                if new == "on":
                    await self._thermostat_override_started()
                elif old == "on":
                    self.db.set_setting("thermostat_override", None)
                    self.db.log("info", "thermostat", "Fin du changement fait au thermostat, retour au planning")
                    self.kick()
        if kind == "states" and data["role"] == "boiler" and "core:ErrorCodeState" in data["changed"]:
            old, new = data["changed"]["core:ErrorCodeState"]
            if new not in (0, "0", None):
                self.db.log("error", "boiler", f"Défaut chaudière, code {new}", {"code": new})
                self.notifier.send("boiler_error", "Défaut chaudière", f"Code {new}. Ouvre l'appli pour le détail.", "/#/diagnostic")
            elif old not in (0, "0", None):
                self.db.log("info", "boiler", f"Défaut {old} disparu")
        if kind == "states" and data["role"] == "sensor":
            t = data["changed"].get("core:TemperatureState", (None, None))[1]
            if t is not None and float(t) < 16 and not self.absence():
                last = self.setting("cold_room_alert_ts", 0)
                if time.time() - last > 6 * 3600:
                    self.db.set_setting("cold_room_alert_ts", time.time())
                    self.db.log("warning", "boiler", f"Pièce froide : {t} °C")
                    self.notifier.send("cold_room", "Pièce froide", f"Il fait {t} °C au thermostat.")
        if kind == "gateway_down":
            self.notifier.send("gateway", "Box Cozytouch hors ligne", "La chaudière garde sa dernière consigne.")
        if kind == "cloud_down":
            self.db.set_setting("cloud_down_since", time.time())
        if kind == "connected":
            since = self.setting("cloud_down_since")
            if since and time.time() - since > 600:
                self.notifier.send("gateway", "Connexion rétablie", "Le cloud Cozytouch répond de nouveau.")
            self.db.set_setting("cloud_down_since", None)
            self.kick()
        if kind == "exec_done" and not data.get("ok"):
            self.notifier.send("command", "Commande refusée", f"La chaudière n'a pas accepté une commande ({data.get('failure')}).", "/#/journal")

    async def _thermostat_override_started(self) -> None:
        plan = self.plan()
        _, start = plan.slot_at(P.now_local())
        temp = self.boiler.state("zone", "core:DerogatedTargetTemperatureState")
        ov = {"since": time.time(), "slot_start": start.timestamp(), "temp": temp}
        self.db.set_setting("thermostat_override", ov)
        policy = self.setting("override_policy", "until_slot")
        txt = {"until_slot": "respecté jusqu'au prochain créneau", "2h": "respecté pendant 2 h", "ignore": "annulé"}[policy]
        self.db.log("info", "thermostat", f"Consigne changée au thermostat : {temp} °C · {txt}", ov)
        self.notifier.send("thermostat", "Changement au thermostat", f"{temp} °C, {txt}.")
        self.kick()

    # ------------------------------------------------------------- planning
    async def reconcile(self, force: bool = False) -> None:
        """Compare l'état voulu et l'état relu, et n'envoie que ce qui diffère."""
        b = self.boiler
        if not {"zone", "boiler"} <= set(b.devices):
            return
        now = P.now_local()
        absence = self.absence()
        await self._absence_housekeeping(absence)
        if absence and absence["start_ts"] <= time.time():
            return

        mode = b.state("zone", "io:PassAPCHeatingModeState")
        if mode not in ("internalScheduling", None):
            if not self._mode_warned:
                self.db.log("warning", "planning",
                            f"La chaudière n'est pas en mode programme ({mode}) : le planning est en pause")
                self._mode_warned = True
            return
        self._mode_warned = False

        plan = self.plan()
        cold = self.cold
        cold_on = self.cold_active()

        # 1. Programme horaire de la chaudière
        wanted_prog = plan.boiler_program(cold["advance_min"] if cold_on else 0)
        current_prog = b.state("boiler", "core:TimeProgram1State")
        if P.program_ranges(wanted_prog) != P.program_ranges(current_prog) and not b.recent_command("boiler", "setTimeProgramById", 1800):
            await b.send("boiler", [("setTimeProgramById", [1, wanted_prog])], "Programme horaire aligné sur le planning")
        if str(b.state("zone", "core:ActiveHeatingTimeProgramState", "1")) != "1" and not b.recent_command("zone", "setActiveHeatingTimeProgram", 1800):
            await b.send("zone", [("setActiveHeatingTimeProgram", [1])], "Programme horaire n°1 activé")

        # 2. Changement au thermostat (dérogation)
        await self._handle_override(plan, now)

        # 3. Températures confort / éco
        manual = self.setting("manual")
        want = P.desired_targets(plan, now, cold_on, cold, manual)
        cmds, why = [], []
        for level, state, cmd in (
            ("comfort", "core:ComfortHeatingTargetTemperatureState", "setComfortHeatingTargetTemperature"),
            ("eco", "core:EcoHeatingTargetTemperatureState", "setEcoHeatingTargetTemperature"),
        ):
            target = want.get(level)
            actual = b.state("zone", state)
            if target is None or actual is None:
                continue
            if (force or abs(float(actual) - target) >= 0.05) and (force or not b.recent_command("zone", cmd, 180)):
                cmds.append((cmd, [target]))
                why.append(f"{'confort' if level == 'comfort' else 'éco'} {actual}→{target} °C")
        if cmds:
            slot = plan.presets[want["slot"]]["name"]
            if force:
                why.insert(0, "renvoi manuel")
            await b.send("zone", cmds, f"Créneau « {slot} » : " + ", ".join(why))

    async def _handle_override(self, plan: P.Plan, now: datetime) -> None:
        b = self.boiler
        if b.state("zone", "core:DerogationOnOffState") != "on":
            return
        ov = self.setting("thermostat_override")
        if not ov:
            await self._thermostat_override_started()
            ov = self.setting("thermostat_override")
        policy = self.setting("override_policy", "until_slot")
        _, start = plan.slot_at(now)
        end = (
            policy == "ignore"
            or (policy == "until_slot" and start.timestamp() > ov["slot_start"])
            or (policy == "2h" and time.time() - ov["since"] > 7200)
        )
        if end and not b.recent_command("zone", "setDerogationOnOffState", 300):
            await b.send("zone", [("setDerogationOnOffState", ["off"])], "Fin du changement fait au thermostat")

    async def cancel_override(self) -> dict:
        self.db.set_setting("manual", None)
        if self.boiler.state("zone", "core:DerogationOnOffState") == "on":
            return await self.boiler.send("zone", [("setDerogationOnOffState", ["off"])], "Retour au planning (demandé dans l'appli)")
        self.kick()
        return {"status": "ok"}

    async def set_manual(self, temp: float) -> dict:
        """+/- de l'accueil : réécrit le niveau en cours jusqu'au prochain créneau."""
        plan = self.plan()
        now = P.now_local()
        cur, _ = plan.slot_at(now)
        nxt = plan.next_change(now)
        until = nxt[1].timestamp() if nxt else time.time() + 3 * 3600
        temp = round(float(temp) * 2) / 2
        lo, hi = 7.0, 28.0
        if not lo <= temp <= hi:
            raise ValueError(f"Consigne hors plage ({lo}–{hi} °C)")
        self.db.set_setting("manual", {"level": cur.level, "temp": temp, "until": until})
        self.db.log("info", "planning", f"Consigne manuelle {temp} °C jusqu'à {P.ts_local(until):%H:%M}")
        await self.reconcile()
        return {"status": "ok", "until": until}

    # ---------------------------------------------------------------- absence
    async def start_absence(self, days: int, return_hm: str, temp: float, dhw_off: bool, start_ts: float | None = None) -> dict:
        if not 1 <= days <= 60:
            raise ValueError("Durée entre 1 et 60 jours")
        start = P.ts_local(start_ts) if start_ts else P.now_local()
        h, m = (int(x) for x in return_hm.split(":"))
        ret = (start + timedelta(days=days)).replace(hour=h, minute=m, second=0, microsecond=0)
        preheat_h = float(self.setting("absence_preheat_h", 3))
        end = ret - timedelta(hours=preheat_h)
        cmds = [
            ("setAbsenceHeatingTargetTemperature", [float(temp)]),
            ("setAbsenceStartDateTime", [P.datetime_param(start)]),
            ("setAbsenceEndDateTime", [P.datetime_param(end)]),
        ]
        res = await self.boiler.send("boiler", cmds, f"Absence jusqu'au {ret:%d/%m %H:%M} à {temp} °C")
        a = {"start_ts": start.timestamp(), "end_ts": end.timestamp(), "return_ts": ret.timestamp(),
             "temp": float(temp), "dhw_off": dhw_off, "dhw_done": False}
        self.db.set_setting("absence", a)
        await self._absence_housekeeping(a)
        return {"status": res["status"], "absence": a}

    async def stop_absence(self) -> dict:
        a = self.setting("absence")
        res = await self.boiler.send("boiler", [("cancelAbsence", [])], "Retour anticipé : fin de l'absence")
        if a and a.get("dhw_off") and "dhw" in self.boiler.devices:
            await self.boiler.send("dhw", [("setDHWOnOffState", ["on"])], "Eau chaude remise en marche")
        self.db.set_setting("absence", None)
        self.kick()
        return res

    async def _absence_housekeeping(self, a: dict | None) -> None:
        if not a or "dhw" not in self.boiler.devices:
            return
        now = time.time()
        if a.get("dhw_off") and not a.get("dhw_done") and a["start_ts"] <= now < a["end_ts"]:
            await self.boiler.send("dhw", [("setDHWOnOffState", ["off"])], "Eau chaude coupée pendant l'absence")
            a["dhw_done"] = True
            self.db.set_setting("absence", a)
        if a.get("dhw_off") and a.get("dhw_done") and now >= a["end_ts"]:
            await self.boiler.send("dhw", [("setDHWOnOffState", ["on"])], "Eau chaude remise en marche avant le retour")
            a["dhw_off"] = False
            self.db.set_setting("absence", a)

    # ---------------------------------------------------------------- météo
    async def update_weather(self) -> None:
        c = self.cold
        if not c["enabled"] or c["lat"] is None or c["lon"] is None:
            return
        try:
            async with httpx.AsyncClient(timeout=15) as http:
                r = await http.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params={"latitude": c["lat"], "longitude": c["lon"], "current": "temperature_2m"},
                )
                r.raise_for_status()
                self.outside = {"temp": r.json()["current"]["temperature_2m"], "ts": time.time(), "error": None}
        except Exception as exc:  # noqa: BLE001
            self.outside["error"] = str(exc)
            if not P.is_fresh(self.outside.get("ts"), 3 * 3600):
                self.db.log("warning", "planning", "Météo indisponible depuis plus de 3 h : adaptation au froid suspendue")

    # -------------------------------------------------------------- relevés
    async def record_readings(self) -> None:
        for role, name in COUNTERS.items():
            v = self.boiler.state(role, "core:FossilEnergyConsumptionState")
            if v is None:
                continue
            last = self.db.last_reading(name)
            if not last or last["wh"] != float(v) or time.time() - last["ts"] > 3600:
                self.db.add_reading(name, float(v))

    def consumption(self, days: int = 31) -> dict:
        """Consommation par jour (kWh) calculée à partir des compteurs cumulés."""
        out: dict[str, dict[str, float]] = {}
        since = (P.now_local() - timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)
        for name in ("heating", "dhw", "total"):
            rows = self.db.query(
                "SELECT ts, wh FROM readings WHERE counter = ? AND ts >= ? ORDER BY ts", (name, since.timestamp() - 86400)
            )
            per_day: dict[str, float] = {}
            prev = None
            for r in rows:
                if prev is not None and r["wh"] >= prev["wh"]:
                    day = P.ts_local(r["ts"]).strftime("%Y-%m-%d")
                    per_day[day] = per_day.get(day, 0.0) + (r["wh"] - prev["wh"]) / 1000
                prev = r
            for day, kwh in per_day.items():
                if day >= since.strftime("%Y-%m-%d"):
                    out.setdefault(day, {})[name] = round(kwh, 2)
        return dict(sorted(out.items()))
