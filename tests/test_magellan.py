import json
from pathlib import Path

from app.magellan import CAPS, parse_device, starts_rate

FIXTURE = Path(__file__).parent.parent / "app" / "fixtures" / "magellan.json"


def test_parse_fixture():
    dev = parse_device(json.loads(FIXTURE.read_text()))
    assert dev["model_id"] == 6
    assert dev["values"]["flow"][0] == 55.0
    assert dev["values"]["return"][0] == 45.0
    assert set(dev["values"]) <= set(CAPS)


def test_parse_empty():
    assert parse_device([]) is None
    assert parse_device({"error": "x"}) is None


def rows(*pts):
    return [{"ts": t * 3600, "starts": n} for t, n in pts]


def test_rate_over_window():
    now = 30 * 3600
    r = starts_rate(rows((0, 100), (6, 130), (30, 220)), now)  # fenêtre 24 h : de 6 h à 30 h
    assert r["per_hour"] == 3.8 and r["hours"] == 24.0 and r["starts"] == 90


def test_rate_needs_span_and_monotonic():
    assert starts_rate(rows((0, 100), (1, 110)), 2 * 3600) is None  # moins de 3 h
    assert starts_rate(rows((0, 100), (5, 90)), 5 * 3600) is None   # compteur remis à zéro
    assert starts_rate(rows((0, 100)), 3600) is None
