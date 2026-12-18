import asyncio
import time

from app.controller import Controller
from app.db import DB


class FakeBoiler:
    def __init__(self, states):
        self.states = states
        self.sent = []

    def on(self, cb):
        pass

    def state(self, role, name):
        return self.states.get(name)

    def recent_command(self, role, name, seconds):
        return False

    async def send(self, role, cmds, label):
        self.sent.append(cmds)
        return {"status": "ok"}


class Notes:
    def __init__(self):
        self.sent = []

    def send(self, *a, **k):
        self.sent.append(a[1])


def make(tmp_path, **states):
    b = FakeBoiler({"core:DerogationOnOffState": "off", "io:PassAPCHeatingProfileState": "comfort",
                    "core:TargetTemperatureState": 20.0, "core:DerogatedTargetTemperatureState": 21.0, **states})
    return Controller(b, DB(tmp_path / "t.db"), Notes()), b


def test_profile_alone_counts_as_derogation(tmp_path):
    ctl, b = make(tmp_path, **{"io:PassAPCHeatingProfileState": "derogation"})
    assert ctl.derogation_active()
    assert ctl.derogated_temp() == 20.0  # interrupteur resté « off » : consigne effective
    assert ctl.current_target() == (20.0, "thermostat")


def test_app_derogation_no_thermostat_alert(tmp_path):
    ctl, b = make(tmp_path)
    res = asyncio.run(ctl.set_derogation(21.5))
    assert b.sent[-1] == [("setDerogatedTargetTemperature", [21.5]), ("setDerogationOnOffState", ["on"])]
    assert res["until"] > time.time()
    b.states.update({"core:DerogationOnOffState": "on", "core:DerogatedTargetTemperatureState": 21.5})
    asyncio.run(ctl._on_event("states", {"role": "zone", "changed": {"core:DerogationOnOffState": ("off", "on")}}))
    assert ctl.notifier.sent == []
    assert ctl.setting("thermostat_override")["source"] == "app"
    assert ctl.current_target() == (21.5, "derogation")
    b.states.update({"core:DerogationOnOffState": "off", "io:PassAPCHeatingProfileState": "comfort"})
    asyncio.run(ctl._on_event("states", {"role": "zone", "changed": {"core:DerogationOnOffState": ("on", "off")}}))
    assert ctl.setting("thermostat_override") is None
