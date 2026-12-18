"""Accès au cloud Cozytouch (Overkiz), réel ou simulé.

Le reste de l'application ne parle qu'à cette interface :
  start(), fetch_events(), get_state(url), execute(url, commands), close()
"""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

# Rôle de chaque appareil, d'après son type Overkiz (vu dans l'inventaire de la Naema 2 Duo).
ROLES = {
    "io:AtlanticPassAPCHeatingZoneComponent": "zone",
    "io:AtlanticPassAPCZoneTemperatureSensor": "sensor",
    "io:AtlanticPassAPCBoilerMainComponent": "boiler",
    "io:AtlanticPassAPCDHWComponent": "dhw",
    "io:TotalFossilEnergyConsumptionSensor": "counter_total",
    "io:HeatingRelatedFossilEnergyConsumptionSensor": "counter_heating",
    "io:DHWRelatedFossilEnergyConsumptionSensor": "counter_dhw",
    "internal:PodMiniComponent": "box",
}


@dataclass
class DeviceInfo:
    role: str
    url: str
    label: str
    controllable: str
    available: bool
    states: dict[str, Any]
    commands: list[str] = field(default_factory=list)


@dataclass
class BackendEvent:
    """Événement simplifié, indépendant de pyoverkiz."""

    name: str  # state | exec | gateway_down | gateway_alive | device_unavailable | device_available
    url: str | None = None
    states: dict[str, Any] | None = None
    exec_id: str | None = None
    exec_state: str | None = None
    failure: str | None = None


def _location(lat: Any, lon: Any, city: str | None) -> dict | None:
    try:
        # Arrondi au km : la météo n'a pas besoin de plus précis.
        return {"lat": round(float(lat), 2), "lon": round(float(lon), 2), "city": city or None}
    except (TypeError, ValueError):
        return None


class OverkizBackend:
    def __init__(self, user: str, password: str):
        self._user = user
        self._password = password
        self._client = None

    async def start(self) -> list[DeviceInfo]:
        from pyoverkiz.auth.credentials import UsernamePasswordCredentials
        from pyoverkiz.client import OverkizClient
        from pyoverkiz.enums import Server

        if self._client is not None:
            await self.close()
        self._client = OverkizClient(
            server=Server.ATLANTIC_COZYTOUCH,
            credentials=UsernamePasswordCredentials(self._user, self._password),
        )
        await self._client.__aenter__()
        await self._client.login(register_event_listener=True)
        devices = await self._client.get_devices(refresh=True)
        out = []
        for d in devices:
            states = {name: d.states[name].value for name in d.states}
            out.append(
                DeviceInfo(
                    role=ROLES.get(d.controllable_name, "other"),
                    url=d.device_url,
                    label=d.label,
                    controllable=d.controllable_name,
                    available=bool(d.available),
                    states=states,
                    commands=list(d.definition.commands),
                )
            )
        return out

    async def fetch_events(self) -> list[BackendEvent]:
        from pyoverkiz.models import (
            DeviceAvailableEvent,
            DeviceStateChangedEvent,
            DeviceUnavailableEvent,
            ExecutionStateChangedEvent,
            GatewayAliveEvent,
            GatewayDownEvent,
        )

        out: list[BackendEvent] = []
        for e in await self._client.fetch_events():
            if isinstance(e, DeviceStateChangedEvent):
                out.append(BackendEvent("state", url=e.device_url, states={s.name: s.value for s in e.device_states}))
            elif isinstance(e, ExecutionStateChangedEvent):
                out.append(
                    BackendEvent(
                        "exec",
                        exec_id=e.exec_id,
                        exec_state=str(e.new_state),
                        failure=e.failure_type,
                    )
                )
            elif isinstance(e, GatewayDownEvent):
                out.append(BackendEvent("gateway_down"))
            elif isinstance(e, GatewayAliveEvent):
                out.append(BackendEvent("gateway_alive"))
            elif isinstance(e, DeviceUnavailableEvent):
                out.append(BackendEvent("device_unavailable", url=e.device_url))
            elif isinstance(e, DeviceAvailableEvent):
                out.append(BackendEvent("device_available", url=e.device_url))
        return out

    async def get_state(self, url: str) -> dict[str, Any]:
        return {s.name: s.value for s in await self._client.get_state(url)}

    async def location(self) -> dict | None:
        """Position de l'installation, saisie à la création du compte Cozytouch (pour la météo)."""
        loc = getattr(await self._client.get_setup(), "location", None)
        return _location(loc.latitude, loc.longitude, loc.city) if loc else None

    async def execute(self, url: str, commands: list[tuple[str, list]], label: str) -> str:
        from pyoverkiz.models import Action, Command

        action = Action(device_url=url, commands=[Command(name=n, parameters=p or None) for n, p in commands])
        return await self._client.execute_action_group(actions=[action], label=label)

    async def close(self) -> None:
        if self._client is not None:
            try:
                await self._client.__aexit__(None, None, None)
            except Exception:  # noqa: BLE001
                pass
            self._client = None


class FakeBackend:
    """Chaudière simulée à partir de l'inventaire réel, pour développer sans compte."""

    def __init__(self, fixture: Path):
        self._devices: list[DeviceInfo] = []
        for d in json.loads(fixture.read_text(encoding="utf-8")):
            self._devices.append(
                DeviceInfo(
                    role=ROLES.get(d["controllable_name"], "other"),
                    url=f"io://fake/{d['controllable_name']}",
                    label=d["label"],
                    controllable=d["controllable_name"],
                    available=d["available"],
                    states=copy.deepcopy(d["states"]),
                    commands=list(d["commands"]),
                )
            )
        self._queue: list[BackendEvent] = []
        self._by_url = {d.url: d for d in self._devices}

    async def start(self) -> list[DeviceInfo]:
        return copy.deepcopy(self._devices)

    async def location(self) -> dict | None:
        return _location("48.857", "2.352", "Paris")

    async def fetch_events(self) -> list[BackendEvent]:
        # La pièce dérive doucement vers la consigne effective.
        zone = next(d for d in self._devices if d.role == "zone")
        sensor = next(d for d in self._devices if d.role == "sensor")
        target = float(zone.states.get("core:TargetTemperatureState", 20))
        cur = float(sensor.states.get("core:TemperatureState", 19))
        if abs(target - cur) > 0.05 and int(time.time()) % 60 < 5:
            cur = round(cur + (0.1 if target > cur else -0.1), 1)
            sensor.states["core:TemperatureState"] = cur
            self._queue.append(BackendEvent("state", url=sensor.url, states={"core:TemperatureState": cur}))
        for c in (d for d in self._devices if d.role.startswith("counter_")):
            if int(time.time()) % 300 < 5:
                v = c.states["core:FossilEnergyConsumptionState"] + 150
                c.states["core:FossilEnergyConsumptionState"] = v
                self._queue.append(BackendEvent("state", url=c.url, states={"core:FossilEnergyConsumptionState": v}))
        out, self._queue = self._queue, []
        return out

    async def get_state(self, url: str) -> dict[str, Any]:
        return copy.deepcopy(self._by_url[url].states)

    async def execute(self, url: str, commands: list[tuple[str, list]], label: str) -> str:
        dev = self._by_url[url]
        changed: dict[str, Any] = {}
        mapping = {
            "setComfortHeatingTargetTemperature": "core:ComfortHeatingTargetTemperatureState",
            "setEcoHeatingTargetTemperature": "core:EcoHeatingTargetTemperatureState",
            "setDerogationOnOffState": "core:DerogationOnOffState",
            "setDerogatedTargetTemperature": "core:DerogatedTargetTemperatureState",
            "setDHWOnOffState": "core:DHWOnOffState",
            "setBoostOnOffState": "core:BoostOnOffState",
            "setAbsenceHeatingTargetTemperature": "core:AbsenceHeatingTargetTemperatureState",
            "setAbsenceStartDateTime": "core:AbsenceStartDateTimeState",
            "setAbsenceEndDateTime": "core:AbsenceEndDateTimeState",
            "setPassAPCHeatingMode": "io:PassAPCHeatingModeState",
            "setHeatingOnOffState": "core:HeatingOnOffState",
            "setComfortTargetDHWTemperature": "core:ComfortTargetDHWTemperatureState",
            "setEcoTargetDHWTemperature": "core:EcoTargetDHWTemperatureState",
            "setActiveHeatingTimeProgram": "core:ActiveHeatingTimeProgramState",
        }
        for name, params in commands:
            if name in mapping:
                changed[mapping[name]] = params[0]
            elif name == "setTimeProgramById":
                # Comme le vrai cloud : p1 doit être une chaîne (le programme en JSON), p2 l'id.
                if not isinstance(params[0], str):
                    raise RuntimeError(f"OverkizError: INCOMPATIBLE_VALUE setTimeProgramById() : Invalid value for command parameter p1 : expected string value but got {params[0]}")
                changed[f"core:TimeProgram{params[1]}State"] = json.loads(params[0])
            elif name == "cancelAbsence":
                changed["core:AbsenceEndDateTimeState"] = None
        dev.states.update(changed)
        if dev.role == "zone":
            st = dev.states
            if "core:DerogationOnOffState" in changed:
                on = changed["core:DerogationOnOffState"] == "on"
                st["io:PassAPCHeatingProfileState"] = changed["io:PassAPCHeatingProfileState"] = "derogation" if on else "comfort"
            if st.get("core:DerogationOnOffState") == "on":
                tgt = st.get("core:DerogatedTargetTemperatureState")
            elif st.get("io:PassAPCHeatingProfileState") == "eco":
                tgt = st.get("core:EcoHeatingTargetTemperatureState")
            else:
                tgt = st.get("core:ComfortHeatingTargetTemperatureState")
            st["core:TargetTemperatureState"] = tgt
            changed["core:TargetTemperatureState"] = tgt
        exec_id = str(uuid.uuid4())

        async def later() -> None:
            await asyncio.sleep(2)
            self._queue.append(BackendEvent("state", url=url, states=changed))
            self._queue.append(BackendEvent("exec", exec_id=exec_id, exec_state="COMPLETED"))

        asyncio.get_running_loop().create_task(later())
        return exec_id

    async def close(self) -> None:
        return None
