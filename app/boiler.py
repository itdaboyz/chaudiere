"""État de la chaudière, boucle d'événements et envoi des commandes.

Toutes les valeurs reçues sont gardées en mémoire avec l'heure de réception par appareil.
Les commandes passent par `send()`, qui les journalise et respecte le mode simulation.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Awaitable, Callable

from .backend import BackendEvent, DeviceInfo
from .db import DB

log = logging.getLogger(__name__)

Listener = Callable[[str, dict[str, Any]], Awaitable[None] | None]


class Boiler:
    def __init__(self, backend, db: DB, dry_run: bool, poll_seconds: float = 5.0):
        self.backend = backend
        self.db = db
        self.dry_run = dry_run
        self.poll_seconds = poll_seconds
        self.devices: dict[str, DeviceInfo] = {}  # rôle -> appareil
        self._by_url: dict[str, DeviceInfo] = {}
        self.received: dict[str, float] = {}  # rôle -> dernier message reçu
        self.connected = False
        self.gateway_online = True
        self.last_error: str | None = None
        self.last_ok: float | None = None
        self.started_at = time.time()
        self.latency_ms: float | None = None
        self.requests: list[float] = []  # horodatage des appels cloud (pour le compteur /h)
        self._listeners: list[Listener] = []
        # Relecture forcée en cours : {"started": ts, "roles": {rôle: "pending"|"done"|"timeout"}, "execs": {exec_id: [rôles]}}
        self.refresh: dict[str, Any] | None = None
        self._task: asyncio.Task | None = None
        self._stop = asyncio.Event()

    # ------------------------------------------------------------------ outils
    def on(self, listener: Listener) -> None:
        """Abonne une fonction aux changements : listener(kind, data)."""
        self._listeners.append(listener)

    async def _emit(self, kind: str, data: dict[str, Any]) -> None:
        for fn in self._listeners:
            try:
                res = fn(kind, data)
                if asyncio.iscoroutine(res):
                    await res
            except Exception:  # noqa: BLE001
                log.exception("listener %s", kind)

    def state(self, role: str, name: str, default: Any = None) -> Any:
        dev = self.devices.get(role)
        if not dev:
            return default
        return dev.states.get(name, default)

    def age(self, role: str) -> float | None:
        ts = self.received.get(role)
        return None if ts is None else time.time() - ts

    def _count_request(self) -> None:
        now = time.time()
        self.requests = [t for t in self.requests if now - t < 3600] + [now]

    # --------------------------------------------------------------- démarrage
    async def connect(self) -> None:
        t0 = time.time()
        self._count_request()
        devices = await self.backend.start()
        self.latency_ms = (time.time() - t0) * 1000
        now = time.time()
        self.devices = {}
        for d in devices:
            if d.role != "other":
                self.devices[d.role] = d
                self.received[d.role] = now
        self._by_url = {d.url: d for d in self.devices.values()}
        self.connected = True
        self.last_ok = now
        self.last_error = None
        missing = {"zone", "sensor", "boiler", "dhw"} - set(self.devices)
        self.db.log("info", "connection", f"Connecté à Cozytouch · {len(self.devices)} appareils reconnus",
                    {"manquants": sorted(missing)} if missing else None)
        await self._emit("connected", {})

    def start(self) -> None:
        self._task = asyncio.get_running_loop().create_task(self._run())

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            self._task.cancel()
        await self.backend.close()

    async def _run(self) -> None:
        backoff = 10
        last_refresh = 0.0
        while not self._stop.is_set():
            try:
                if not self.connected:
                    await self.connect()
                    backoff = 10
                t0 = time.time()
                self._count_request()
                events = await self.backend.fetch_events()
                self.latency_ms = (time.time() - t0) * 1000
                self.last_ok = time.time()
                for e in events:
                    await self._handle(e)
                if time.time() - last_refresh > 600:
                    await self.refresh_all(quiet=True)
                    last_refresh = time.time()
                await asyncio.sleep(self.poll_seconds)
            except asyncio.CancelledError:
                return
            except Exception as exc:  # noqa: BLE001
                was = self.connected
                self.connected = False
                self.last_error = f"{type(exc).__name__}: {exc}"
                log.warning("cloud: %s", self.last_error)
                if was:
                    self.db.log("error", "connection", "Connexion au cloud Cozytouch perdue", {"erreur": self.last_error})
                    await self._emit("cloud_down", {"error": self.last_error})
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 300)

    async def refresh_all(self, quiet: bool = False) -> None:
        """Relit l'état de chaque appareil (sans commande vers la chaudière)."""
        for role, dev in list(self.devices.items()):
            if role == "box":
                continue
            self._count_request()
            states = await self.backend.get_state(dev.url)
            await self._apply_states(dev, states)
        if not quiet:
            self.db.log("info", "connection", "Relecture manuelle de tous les appareils")

    # -------------------------------------------------------------- événements
    async def _apply_states(self, dev: DeviceInfo, states: dict[str, Any]) -> None:
        old = {k: dev.states.get(k) for k in states}
        dev.states.update(states)
        self.received[dev.role] = time.time()
        changed = {k: (old[k], v) for k, v in states.items() if old[k] != v}
        if changed:
            await self._emit("states", {"role": dev.role, "changed": changed})

    async def _handle(self, e: BackendEvent) -> None:
        if e.name == "state" and e.url in self._by_url:
            await self._apply_states(self._by_url[e.url], e.states or {})
        elif e.name == "exec" and e.exec_id:
            await self._exec_update(e)
        elif e.name == "gateway_down":
            self.gateway_online = False
            self.db.log("error", "connection", "La box Cozytouch ne répond plus")
            await self._emit("gateway_down", {})
        elif e.name == "gateway_alive":
            if not self.gateway_online:
                self.db.log("info", "connection", "La box Cozytouch répond de nouveau")
            self.gateway_online = True
            await self._emit("gateway_alive", {})
        elif e.name in ("device_unavailable", "device_available") and e.url in self._by_url:
            dev = self._by_url[e.url]
            dev.available = e.name == "device_available"
            level = "info" if dev.available else "warning"
            self.db.log(level, "connection", f"{dev.label} {'disponible' if dev.available else 'indisponible'}")

    async def _exec_update(self, e: BackendEvent) -> None:
        if self.refresh and e.exec_id in self.refresh["execs"]:
            await self._refresh_done(e)
            return
        rows = self.db.query("SELECT * FROM commands WHERE exec_id = ?", (e.exec_id,))
        if not rows:
            return
        row = rows[0]
        state = (e.exec_state or "").upper()
        if state.endswith("COMPLETED"):
            self.db.execute("UPDATE commands SET status='completed', done_ts=? WHERE id=?", (time.time(), row["id"]))
            delay = time.time() - row["ts"]
            self.db.log("info", "command", f"Confirmé par la chaudière en {int(delay)} s : {row['reason']}",
                        {"commande": row["id"]})
            await self._emit("exec_done", {"id": row["id"], "ok": True, "delay": delay})
        elif state.endswith("FAILED"):
            self.db.execute("UPDATE commands SET status='failed', done_ts=?, error=? WHERE id=?",
                            (time.time(), e.failure, row["id"]))
            self.db.log("error", "command", f"Refusé par la chaudière : {row['reason']}",
                        {"commande": row["id"], "raison": e.failure})
            await self._emit("exec_done", {"id": row["id"], "ok": False, "failure": e.failure})

    # ------------------------------------------------------- relecture forcée
    REFRESH = {
        "zone": ["refreshTargetTemperature", "refreshComfortHeatingTargetTemperature",
                 "refreshEcoHeatingTargetTemperature", "refreshPassAPCHeatingMode",
                 "refreshPassAPCHeatingProfile", "refreshDerogationRemainingTime"],
        "boiler": ["refreshErrorCode", "refreshOperatingMode", "refreshZonesTemperature"],
        "dhw": ["refreshTargetDHWTemperature", "refreshDHWOnOffState", "refreshPassAPCDHWMode"],
    }
    # Rôles relus quand la commande d'un autre appareil aboutit (la sonde n'a pas de commande).
    REFRESH_ALSO = {"boiler": ["sensor"]}

    async def force_refresh(self) -> dict[str, Any]:
        """Demande à la chaudière de renvoyer ses valeurs, puis les relit appareil par appareil.

        Ce ne sont que des lectures : elles partent aussi en mode simulation.
        """
        if self.refresh and time.time() - self.refresh["started"] < 90:
            return self.refresh_status()
        self.refresh = {"started": time.time(), "roles": {}, "execs": {}}
        for role, names in self.REFRESH.items():
            dev = self.devices.get(role)
            if not dev:
                continue
            cmds = [(n, []) for n in names if not dev.commands or n in dev.commands]
            if not cmds:
                continue
            roles = [role] + [r for r in self.REFRESH_ALSO.get(role, []) if r in self.devices]
            for r in roles:
                self.refresh["roles"][r] = "pending"
            try:
                self._count_request()
                exec_id = await self.backend.execute(dev.url, cmds, label="chaudiere: relecture")
                self.refresh["execs"][exec_id] = roles
            except Exception as exc:  # noqa: BLE001
                for r in roles:
                    self.refresh["roles"][r] = "error"
                self.db.log("warning", "connection", f"Relecture refusée par {dev.label}", {"erreur": str(exc)})
        self.db.log("info", "connection", "Relecture forcée de la chaudière demandée")
        return self.refresh_status()

    async def _refresh_done(self, e: BackendEvent) -> None:
        roles = self.refresh["execs"].pop(e.exec_id)
        ok = (e.exec_state or "").upper().endswith("COMPLETED")
        if not ok and not (e.exec_state or "").upper().endswith("FAILED"):
            self.refresh["execs"][e.exec_id] = roles  # état intermédiaire : on attend la fin
            return
        for r in roles:
            dev = self.devices.get(r)
            if ok and dev:
                self._count_request()
                await self._apply_states(dev, await self.backend.get_state(dev.url))
            self.refresh["roles"][r] = "done" if ok else "error"
        if not self.refresh["execs"]:
            took = time.time() - self.refresh["started"]
            self.db.log("info", "connection", f"Relecture terminée en {int(took)} s")

    def refresh_status(self) -> dict[str, Any] | None:
        r = self.refresh
        if not r:
            return None
        age = time.time() - r["started"]
        roles = {k: ("timeout" if v == "pending" and age > 90 else v) for k, v in r["roles"].items()}
        running = any(v == "pending" for v in roles.values())
        if not running and age > 60:
            return None  # terminé depuis un moment : plus rien à afficher
        return {"started": r["started"], "running": running, "roles": roles,
                "done": sum(v == "done" for v in roles.values()), "total": len(roles)}

    # ---------------------------------------------------------------- commandes
    async def send(self, role: str, commands: list[tuple[str, list]], reason: str) -> dict[str, Any]:
        """Envoie des commandes à un appareil. En simulation, ne fait que journaliser."""
        dev = self.devices.get(role)
        if not dev:
            raise RuntimeError(f"Appareil « {role} » introuvable")
        unknown = [n for n, _ in commands if dev.commands and n not in dev.commands]
        if unknown:
            raise RuntimeError(f"Commande non supportée par {dev.label} : {', '.join(unknown)}")
        payload = json.dumps(commands, default=str)
        if self.dry_run:
            cur = self.db.execute(
                "INSERT INTO commands(ts, device, commands, reason, status) VALUES (?,?,?,?, 'simulated')",
                (time.time(), role, payload, reason),
            )
            self.db.log("info", "command", f"[Simulation] {reason}", {"appareil": role, "commandes": commands})
            return {"id": cur.lastrowid, "status": "simulated"}
        cur = self.db.execute(
            "INSERT INTO commands(ts, device, commands, reason, status) VALUES (?,?,?,?, 'sending')",
            (time.time(), role, payload, reason),
        )
        cid = cur.lastrowid
        try:
            exec_id, commands = await self._execute_with_formats(dev, commands, reason)
        except Exception as exc:  # noqa: BLE001
            err = f"{type(exc).__name__}: {exc}"
            self.db.execute("UPDATE commands SET status='error', error=? WHERE id=?", (err, cid))
            self.db.log("error", "command", f"Échec d'envoi : {reason}", {"erreur": err, "commandes": commands})
            await self._emit("exec_done", {"id": cid, "ok": False, "failure": err})
            return {"id": cid, "status": "error", "error": err}
        self.db.execute("UPDATE commands SET status='sent', exec_id=? WHERE id=?", (exec_id, cid))
        self.db.log("info", "command", f"Envoyé : {reason}", {"commande": cid, "commandes": commands})
        return {"id": cid, "status": "sent", "exec_id": exec_id}

    # Formats de paramètres non documentés par Atlantic. Le cloud vérifie les types avant
    # d'envoyer quoi que ce soit (erreur INCOMPATIBLE_VALUE immédiate) : on peut donc essayer
    # les variantes plausibles sans effet sur la chaudière, puis retenir celle qui passe.
    @staticmethod
    def _variants(name: str, params: list) -> list[list]:
        if name == "setTimeProgramById" and len(params) == 2:
            pid, week = params
            wk = week if isinstance(week, str) else json.dumps(week, separators=(",", ":"))
            return [[wk, int(pid)], [str(pid), wk], [int(pid), wk], [str(pid), week], [week, int(pid)]]
        if name in ("setAbsenceStartDateTime", "setAbsenceEndDateTime") and params and isinstance(params[0], dict):
            return [params, [json.dumps(params[0], separators=(",", ":"))]]
        return [params]

    async def _execute_with_formats(self, dev, commands: list[tuple[str, list]], reason: str):
        label = f"chaudiere: {reason}"[:60]
        tricky = [i for i, (n, p) in enumerate(commands) if len(self._variants(n, p)) > 1]
        if not tricky:
            self._count_request()
            return await self.backend.execute(dev.url, commands, label=label), commands
        i = tricky[0]
        name, params = commands[i]
        variants = self._variants(name, params)
        known = self.db.get_setting(f"format_{name}")
        order = ([known] if isinstance(known, int) and known < len(variants) else []) + [k for k in range(len(variants)) if k != known]
        last: Exception | None = None
        for k in order:
            trial = list(commands)
            trial[i] = (name, variants[k])
            try:
                self._count_request()
                exec_id = await self.backend.execute(dev.url, trial, label=label)
            except Exception as exc:  # noqa: BLE001
                if "INCOMPATIBLE_VALUE" not in str(exc) and "Invalid value" not in str(exc):
                    raise
                last = exc
                continue
            if k != known:
                self.db.set_setting(f"format_{name}", k)
                self.db.log("info", "command", f"Format accepté pour {name} : variante {k + 1}",
                            {"parametres": variants[k]})
            return exec_id, trial
        raise last or RuntimeError("Aucun format accepté")

    def recent_command(self, role: str, name: str, within: float) -> bool:
        """Vrai si une commande `name` a été envoyée à `role` il y a moins de `within` secondes."""
        rows = self.db.query(
            "SELECT commands FROM commands WHERE device = ? AND ts > ? AND status IN ('sent','completed','simulated','sending')",
            (role, time.time() - within),
        )
        return any(name in r["commands"] for r in rows)
