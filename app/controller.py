"""Orchestration : applique le planning, gère l'absence, la météo, les relevés et les alertes."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Any

import httpx

from . import planner as P
from . import savings as SV
from .boiler import Boiler
from .db import DB
from .notify import Notifier

log = logging.getLogger(__name__)

COUNTERS = {"counter_total": "total", "counter_heating": "heating", "counter_dhw": "dhw"}

DEFAULT_SEASON = {"mode": "winter", "summer_above": 18.0, "winter_below": 15.0}
# Eau chaude : températures confort/éco et comportement la nuit (comfort | eco | off).
DEFAULT_DHW = {"comfort": 55, "eco": 45, "night": "comfort", "from": "23:00", "to": "06:00"}
# Référence pour les économies : l'ancien programme de la chaudière, relu au premier démarrage
# (réglage baseline_week), avec les consignes confort/éco par défaut.
BASELINE_PRESETS = P.DEFAULT_PRESETS


class Controller:
    def __init__(self, boiler: Boiler, db: DB, notifier: Notifier):
        self.boiler = boiler
        self.db = db
        self.notifier = notifier
        self.outside: dict[str, Any] = {"temp": None, "ts": None, "error": None, "mean3": None}
        self._tasks: list[asyncio.Task] = []
        self._kick = asyncio.Event()
        self._mode_warned = False
        self._off_low_since: float | None = None
        self.room_hist: list[tuple[float, float]] = []  # (ts, °C) de la sonde, 3 dernières heures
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

    @property
    def season(self) -> dict:
        return {**DEFAULT_SEASON, **self.setting("season", {})}

    @property
    def dhw_plan(self) -> dict:
        saved = self.setting("dhw_plan")
        if saved:
            return {**DEFAULT_DHW, **saved}
        # Rien d'enregistré : on montre les valeurs actuelles de la chaudière, sans rien y écrire.
        cur = {k: self.boiler.state("dhw", st) for k, st in (("comfort", "core:ComfortTargetDHWTemperatureState"),
                                                              ("eco", "core:EcoTargetDHWTemperatureState"))}
        return {**DEFAULT_DHW, **{k: int(float(v)) for k, v in cur.items() if v is not None}}

    def summer_active(self) -> bool:
        """Mode été effectif. En Auto, bascule avec deux seuils pour éviter le yoyo."""
        s = self.season
        if s["mode"] != "auto":
            return s["mode"] == "summer"
        state = self.setting("season_state", "winter")
        mean = self.outside.get("mean3")
        if mean is not None and P.is_fresh(self.outside.get("ts"), 6 * 3600):
            if state == "winter" and mean > s["summer_above"]:
                state = "summer"
            elif state == "summer" and mean < s["winter_below"]:
                state = "winter"
            if state != self.setting("season_state", "winter"):
                self.db.set_setting("season_state", state)
                self.db.log("info", "planning", ("Passage en mode été" if state == "summer" else "Retour du chauffage (hiver)")
                            + f" : {mean:.1f} °C de moyenne prévue sur 3 jours")
        return state == "summer"

    def dhw_night(self, when: datetime) -> bool:
        d = self.dhw_plan
        t = when.hour * 60 + when.minute
        a, b = P.hm(d["from"]), P.hm(d["to"])
        return (a <= t < b) if a < b else (t >= a or t < b)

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
            if "core:HeatingOnOffState" in ch:
                old, new = ch["core:HeatingOnOffState"]
                room = self.boiler.state("sensor", "core:TemperatureState")
                target, _ = self.current_target()
                self.db.log("info", "boiler", f"État chauffage de la zone : {old} → {new}",
                            {"pièce": room, "consigne": target, "mode": self.boiler.state("zone", "io:PassAPCHeatingModeState")})
        if kind == "states" and data["role"] == "boiler" and "core:ErrorCodeState" in data["changed"]:
            old, new = data["changed"]["core:ErrorCodeState"]
            if new not in (0, "0", None):
                self.db.log("error", "boiler", f"Défaut chaudière, code {new}", {"code": new})
                self.notifier.send("boiler_error", "Défaut chaudière", f"Code {new}. Ouvre l'appli pour le détail.", "/#/diagnostic")
            elif old not in (0, "0", None):
                self.db.log("info", "boiler", f"Défaut {old} disparu")
        if kind == "states" and data["role"] == "sensor":
            t = data["changed"].get("core:TemperatureState", (None, None))[1]
            if t is not None:
                now = time.time()
                self.room_hist = [(ts, v) for ts, v in self.room_hist if now - ts < 3 * 3600] + [(now, float(t))]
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

    def room_trend(self) -> float | None:
        """Évolution de la pièce en °C par heure, sur les 45 dernières minutes (None si inconnue)."""
        cur = self.boiler.state("sensor", "core:TemperatureState")
        if cur is None or not self.room_hist:
            return None
        now = time.time()
        before = [v for ts, v in self.room_hist if ts <= now - 45 * 60]
        if not before:
            first_ts, first_v = self.room_hist[0]
            if now - first_ts < 20 * 60:
                return None
            before = [first_v]
            span = (now - first_ts) / 3600
        else:
            span = 0.75
        return round((float(cur) - before[-1]) / span, 2)

    # ------------------------------------------------------------- planning
    def _adopt_boiler_program(self) -> None:
        """Premier démarrage : reprend le programme horaire n°1 de la chaudière comme planning et comme
        référence des économies, au lieu d'un planning générique. Ne fait rien une fois enregistré."""
        if self.setting("week") is not None and self.setting("baseline_week") is not None:
            return
        ids = {p["id"] for p in self.presets}
        week = P.week_from_program(self.boiler.state("boiler", "core:TimeProgram1State")) if {"confort", "eco"} <= ids else None
        if week is not None:
            try:
                week = P.Plan(self.presets, week).week
            except P.PlanningError:
                week = None
        if self.setting("week") is None:
            self.db.set_setting("week", week or P.DEFAULT_WEEK)
            self.db.log("info", "planning", "Planning initial repris du programme de la chaudière" if week
                        else "Programme de la chaudière illisible : planning générique utilisé")
            fresh = True
        else:
            fresh = False
        if self.setting("baseline_week") is None:
            # Le programme n°1 n'est l'ancien programme que si l'appli ne l'a jamais réécrit.
            rewritten = self.db.query("SELECT 1 FROM commands WHERE commands LIKE '%setTimeProgramById%' "
                                      "AND status IN ('sent', 'completed') LIMIT 1")
            if week and (fresh or not rewritten):
                self.db.set_setting("baseline_week", week)
            else:
                self.db.set_setting("baseline_week", self.week)
                self.db.set_setting("baseline_presets", self.presets)
                self.db.log("warning", "planning", "Ancien programme de la chaudière inconnu : les économies "
                            "sont calculées par rapport au planning actuel (réglage baseline_week)")

    async def reconcile(self, force: bool = False) -> None:
        """Compare l'état voulu et l'état relu, et n'envoie que ce qui diffère."""
        b = self.boiler
        if not {"zone", "boiler"} <= set(b.devices):
            return
        self._adopt_boiler_program()
        now = P.now_local()
        absence = self.absence()
        await self._absence_housekeeping(absence)
        if absence and absence["start_ts"] <= time.time():
            return

        await self._dhw(now)
        if await self._season():
            return

        mode = b.state("zone", "io:PassAPCHeatingModeState")
        if mode == "stop":
            # En hiver, une zone à l'arrêt ne repart jamais d'elle-même : on la remet sur le programme.
            if not b.recent_command("zone", "setPassAPCHeatingMode", 600):
                res = await b.send("zone", [("setHeatingOnOffState", ["on"]), ("setPassAPCHeatingMode", ["internalScheduling"])],
                                   "Chauffage trouvé à l'arrêt (stop) en hiver : remis sur le programme")
                if res.get("status") == "sent":
                    self.notifier.send("heating_off", "Chauffage rallumé",
                                       "La chaudière était à l'arrêt. Elle est remise sur le programme.", "/#/diagnostic")
            return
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

    async def _season(self) -> bool:
        """Applique le mode été (chauffage coupé). Renvoie True si le planning ne doit pas tourner.

        HeatingOnOffState passe aussi à « off » quand la zone n'a simplement pas besoin de chauffer
        (constaté sur la Naema) : on ne l'impose donc pas en continu, on n'envoie la commande
        qu'au moment où la saison change.
        """
        b = self.boiler
        summer = self.summer_active()
        want = "summer" if summer else "winter"
        applied = self.setting("season_applied")
        if applied is None and not summer:
            self.db.set_setting("season_applied", "winter")  # premier démarrage : on ne touche à rien
        elif applied != want and not b.recent_command("zone", "setHeatingOnOffState", 60):
            res = await b.send("zone", [("setHeatingOnOffState", ["off" if summer else "on"])],
                               "Mode été : chauffage coupé, eau chaude conservée" if summer else "Chauffage rallumé (fin du mode été)")
            if res.get("status") in ("sent", "simulated"):
                self.db.set_setting("season_applied", want)
        elif not summer:
            await self._heating_guard()
        return summer

    async def _heating_guard(self) -> None:
        """Filet de sécurité en hiver : chauffage « off » alors que la pièce est nettement sous la consigne.

        La Naema ne se rallume pas d'elle-même : si la pièce passe sous la consigne alors que le
        chauffage est « off » depuis 5 minutes, on le rallume (au plus une fois par 30 min).
        """
        b = self.boiler
        room = b.state("sensor", "core:TemperatureState")
        target, src = self.current_target()
        low = (b.state("zone", "core:HeatingOnOffState") == "off" and room is not None and target is not None
               and float(room) < float(target) - 0.1)
        if not low:
            self._off_low_since = None
            return
        now = time.time()
        if self._off_low_since is None:
            self._off_low_since = now
            return
        if now - self._off_low_since >= 5 * 60 and not b.recent_command("zone", "setHeatingOnOffState", 1800):
            await b.send("zone", [("setHeatingOnOffState", ["on"])],
                         f"Chauffage trouvé coupé avec {float(room):.1f} °C pour {float(target):.1f} °C demandés : rallumé")
            self.notifier.send("heating_off", "Chauffage rallumé",
                               f"Il était coupé avec {float(room):.1f} °C dans la pièce.", "/#/diagnostic")

    async def _dhw(self, now: datetime) -> None:
        """Eau chaude : températures confort/éco, et la nuit éco (confort réécrit) ou coupée."""
        b = self.boiler
        if "dhw" not in b.devices or not self.setting("dhw_plan"):
            return  # l'appli ne touche à l'eau chaude qu'une fois le réglage enregistré
        d = self.dhw_plan
        night = self.dhw_night(now)
        comfort = int(d["eco"]) if night and d["night"] == "eco" else int(d["comfort"])
        cmds, why = [], []
        for state, cmd, target, label in (
            ("core:ComfortTargetDHWTemperatureState", "setComfortTargetDHWTemperature", comfort, "confort"),
            ("core:EcoTargetDHWTemperatureState", "setEcoTargetDHWTemperature", int(d["eco"]), "éco"),
        ):
            actual = b.state("dhw", state)
            if actual is not None and abs(float(actual) - target) >= 0.5 and not b.recent_command("dhw", cmd, 180):
                cmds.append((cmd, [target]))
                why.append(f"{label} {actual}→{target} °C")
        if cmds:
            what = "nuit" if night and d["night"] == "eco" else "jour"
            await b.send("dhw", cmds, f"Eau chaude ({what}) : " + ", ".join(why))
        # Coupure la nuit : on ne rallume que ce qu'on a coupé soi-même.
        off_by_us = self.setting("dhw_night_off", False)
        on = b.state("dhw", "core:DHWOnOffState")
        if d["night"] == "off" and night and on == "on" and not off_by_us and not b.recent_command("dhw", "setDHWOnOffState", 300):
            await b.send("dhw", [("setDHWOnOffState", ["off"])], f"Eau chaude coupée la nuit jusqu'à {d['to']}")
            self.db.set_setting("dhw_night_off", True)
        elif off_by_us and (not night or d["night"] != "off") and not b.recent_command("dhw", "setDHWOnOffState", 300):
            if on == "off":
                await b.send("dhw", [("setDHWOnOffState", ["on"])], "Eau chaude rallumée (fin de nuit)")
            self.db.set_setting("dhw_night_off", False)

    def set_dhw_plan(self, body: dict) -> dict:
        d = {**self.dhw_plan, **{k: body[k] for k in DEFAULT_DHW if k in body}}
        for k in ("comfort", "eco"):
            d[k] = int(round(float(d[k])))
            if not 30 <= d[k] <= 65:
                raise ValueError("Température d'eau chaude entre 30 et 65 °C")
        if d["eco"] > d["comfort"]:
            raise ValueError("L'éco doit être inférieure ou égale au confort")
        if d["night"] not in ("comfort", "eco", "off"):
            raise ValueError("Valeur invalide pour la nuit")
        P.hm(d["from"]), P.hm(d["to"])
        self.db.set_setting("dhw_plan", d)
        if d["night"] != "comfort" and not self.setting("dhw_plan_since"):
            self.db.set_setting("dhw_plan_since", time.time())
        self.db.log("info", "planning", f"Eau chaude : confort {d['comfort']} °C, éco {d['eco']} °C, nuit "
                    + {"comfort": "confort", "eco": "en éco", "off": "coupée"}[d["night"]] + f" de {d['from']} à {d['to']}")
        self.kick()
        return d

    def set_season(self, body: dict) -> dict:
        s = {**self.season, **{k: body[k] for k in DEFAULT_SEASON if k in body}}
        if s["mode"] not in ("winter", "summer", "auto"):
            raise ValueError("Saison invalide")
        s["summer_above"], s["winter_below"] = float(s["summer_above"]), float(s["winter_below"])
        if s["winter_below"] >= s["summer_above"]:
            raise ValueError("Le seuil hiver doit être sous le seuil été")
        self.db.set_setting("season", s)
        # En Auto, on repart de l'hiver (chauffage en marche) et la météo décide.
        self.db.set_setting("season_state", s["mode"] if s["mode"] != "auto" else "winter")
        self.db.log("info", "planning", "Saison : " + {"winter": "hiver", "summer": "été", "auto": "automatique"}[s["mode"]])
        self.kick()
        return s

    def current_target(self) -> tuple[float | None, str]:
        """Consigne de chauffage visée maintenant, et d'où elle vient."""
        a = self.absence()
        if a and a["start_ts"] <= time.time():
            return a["temp"], "absence"
        if self.summer_active():
            return None, "summer"
        if self.boiler.state("zone", "core:DerogationOnOffState") == "on":
            t = self.boiler.state("zone", "core:DerogatedTargetTemperatureState")
            return (float(t) if t is not None else None), "thermostat"
        want = P.desired_targets(self.plan(), P.now_local(), self.cold_active(), self.cold, self.setting("manual"))
        return want["current"], "manual" if want.get("manual") else "planning"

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
        """Météo Open-Meteo : actuelle, horaire (stockée) et moyenne des 3 prochains jours."""
        c = self.cold
        if c["lat"] is None or c["lon"] is None:
            return
        try:
            async with httpx.AsyncClient(timeout=15) as http:
                r = await http.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params={"latitude": c["lat"], "longitude": c["lon"], "current": "temperature_2m,weather_code,is_day",
                            "hourly": "temperature_2m", "daily": "temperature_2m_mean",
                            "past_days": 2, "forecast_days": 4, "timezone": "auto", "timeformat": "unixtime"},
                )
                r.raise_for_status()
                j = r.json()
            now = time.time()
            for ts, t in zip(j["hourly"]["time"], j["hourly"]["temperature_2m"]):
                if t is not None and ts <= now:
                    self.db.execute("INSERT OR REPLACE INTO weather(ts, temp) VALUES (?,?)", (float(ts), float(t)))
            # Moyenne des 3 prochains jours (la réponse contient aussi les jours passés).
            means = [m for t, m in zip(j["daily"]["time"], j["daily"]["temperature_2m_mean"])
                     if t > now and m is not None][:3]
            self.outside = {"temp": j["current"]["temperature_2m"], "ts": now, "error": None,
                            "code": j["current"].get("weather_code"), "is_day": j["current"].get("is_day", 1),
                            "mean3": round(sum(means) / len(means), 1) if means else None}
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
        try:
            target, kind = self.current_target()
            self.db.execute("INSERT INTO targets(ts, target, kind) VALUES (?,?,?)", (time.time(), target, kind))
        except P.PlanningError:
            pass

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

    # ------------------------------------------------------------ économies
    def baseline_presets(self) -> list[dict]:
        """Consignes utilisables par la référence : confort/éco par défaut, plus celles figées avec elle
        (ou, à défaut, les consignes actuelles) quand la référence est un planning de l'appli."""
        extra = self.setting("baseline_presets") or self.presets
        ids = {p["id"] for p in BASELINE_PRESETS}
        return BASELINE_PRESETS + [p for p in extra if p.get("id") not in ids]

    def baseline_plan(self) -> P.Plan:
        try:
            return P.Plan(self.baseline_presets(), self.setting("baseline_week") or P.DEFAULT_WEEK)
        except P.PlanningError:  # consigne supprimée depuis : planning générique plutôt qu'une erreur
            return P.Plan(BASELINE_PRESETS, P.DEFAULT_WEEK)

    def savings(self) -> dict:
        price = float(self.setting("gas_price", 0.10))
        first = self.db.query("SELECT MIN(ts) AS t FROM targets")[0]["t"]
        out: dict[str, Any] = {"since": first, "price": price}
        if first is None:
            return {**out, "heating": None, "dhw": {"status": "off"}}
        # Heures complètes depuis le premier relevé, hors absence et mode été (pas d'économie revendiquée).
        tz_hours: dict[float, list[float]] = {}
        for r in self.db.query("SELECT ts, target, kind FROM targets WHERE ts >= ?", (first,)):
            if r["kind"] in ("absence", "summer") or r["target"] is None:
                continue
            tz_hours.setdefault(r["ts"] // 3600 * 3600, []).append(r["target"])
        weather = {r["ts"]: r["temp"] for r in self.db.query("SELECT ts, temp FROM weather WHERE ts >= ?", (first - 3600,))}
        hours = [(P.ts_local(h), sum(v) / len(v), weather[h]) for h, v in sorted(tz_hours.items()) if h in weather]
        base = self.baseline_plan()
        days = max(1, (time.time() - first) / 86400)
        conso = self.consumption(int(days) + 2)
        covered = {h.strftime("%Y-%m-%d") for h, _, _ in hours}
        heat_kwh = sum(v.get("heating", 0.0) for d, v in conso.items() if d in covered)
        heating = SV.heating_savings(hours, lambda dt: base.slot_at(dt)[0].preset["temp"], heat_kwh) if heat_kwh > 0 else None
        since = self.setting("dhw_plan_since")
        dhw = SV.dhw_savings({d: v.get("dhw", 0.0) for d, v in self.consumption(int(days) + 20).items()},
                             P.ts_local(since) if since else None, P.now_local().strftime("%Y-%m-%d"))
        total = (heating["kwh"] if heating else 0.0) + (dhw.get("kwh", 0.0) if dhw.get("status") == "ok" else 0.0)
        out.update(heating=heating, dhw=dhw, kwh=round(total, 1), eur=round(total * price, 2),
                   winter_eur=round(total / days * SV.WINTER_DAYS * price) if days >= 3 else None,
                   days=round(days, 1))
        return out
