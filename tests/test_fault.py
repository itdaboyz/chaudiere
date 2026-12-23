from types import SimpleNamespace

from app.controller import FAULT_CONFIRM, Controller
from app.db import DB


class Notes:
    def __init__(self):
        self.sent = []

    def send(self, alert, title, body, url="/", tag=None):
        self.sent.append(title)
        return 1


def make(tmp_path):
    state = {"code": 0}
    boiler = SimpleNamespace(on=lambda cb: None, state=lambda role, name: state["code"])
    ctl = Controller(boiler, DB(tmp_path / "t.db"), Notes())
    return ctl, state


def test_brief_fault_not_notified(tmp_path):
    ctl, st = make(tmp_path)
    st["code"] = 42
    ctl.check_fault(now=1000)
    st["code"] = 0
    ctl.check_fault(now=1000 + FAULT_CONFIRM - 60)
    assert ctl.notifier.sent == []
    assert ctl.setting("fault") is None


def test_lasting_fault_then_resolved_then_back(tmp_path):
    ctl, st = make(tmp_path)
    st["code"] = 42
    ctl.check_fault(now=1000)
    ctl.check_fault(now=1000 + FAULT_CONFIRM)
    ctl.check_fault(now=1000 + FAULT_CONFIRM + 60)  # pas deux fois
    assert ctl.notifier.sent == ["Défaut chaudière"]
    st["code"] = 0
    ctl.check_fault(now=2000)
    assert ctl.notifier.sent[-1] == "Défaut chaudière résolu"
    st["code"] = 42
    ctl.check_fault(now=3000)
    ctl.check_fault(now=3000 + FAULT_CONFIRM)
    assert ctl.notifier.sent[-1] == "Défaut chaudière"


def test_flapping_fault_alerts_once(tmp_path):
    ctl, st = make(tmp_path)
    for i in range(4):
        st["code"] = 42
        ctl.check_fault(now=10000 + i * 1000)
        st["code"] = 0
        ctl.check_fault(now=10000 + i * 1000 + 60)
    assert ctl.notifier.sent == ["Défaut chaudière intermittent"]


def test_magellan_fault_when_overkiz_says_zero(tmp_path):
    import time as _t
    ctl, st = make(tmp_path)
    ctl.magellan = SimpleNamespace(data={"values": {"error": (57.0, 0)}}, fresh=lambda: True,
                                   fault_label=lambda c: "Manque d'eau")
    assert ctl.fault_code() == 57
    ctl.check_fault(now=1000)
    assert ctl.setting("fault")["label"] == "Manque d'eau"
    ctl.magellan.fresh = lambda: False  # donnée Magellan trop vieille : ignorée
    assert ctl.fault_code() is None
