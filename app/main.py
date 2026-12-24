"""Serveur web : API JSON + fichiers de la webapp."""

from __future__ import annotations

import logging
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import planner as P
from . import tips
from .backend import FakeBackend, OverkizBackend
from .boiler import Boiler
from .config import CONFIG
from .conso import Consumption, compare_weeks
from .controller import Controller
from .db import DB
from .magellan import Magellan
from .notify import DEFAULTS as NOTIFY_DEFAULTS
from .notify import Notifier

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
STATIC = Path(__file__).parent / "static"

SETTINGS_DEFAULTS: dict[str, Any] = {
    "gas_price": 0.10,
    "stale_minutes": 15,
    "override_policy": "until_slot",
    "absence_preheat_h": 3,
    "short_cycle_per_hour": 6,  # alerte cycles courts au-delà (démarrages du brûleur par heure, moyenne 24 h)
    "live_mode": None,  # None = suivre DRY_RUN ; True = envoi réel ; False = simulation
    **NOTIFY_DEFAULTS,
}


class App:
    db: DB
    boiler: Boiler
    ctl: Controller
    notifier: Notifier
    magellan: Magellan | None = None


S = App()


@asynccontextmanager
async def lifespan(_: FastAPI):
    S.db = DB(CONFIG.data_dir / "chaudiere.db")
    if CONFIG.fake:
        backend = FakeBackend(Path(__file__).parent / "fixtures" / "inventaire.json")
    else:
        if not CONFIG.cozy_user or not CONFIG.cozy_pass:
            raise RuntimeError("COZY_USER et COZY_PASS doivent être définis (ou FAKE_BOILER=1)")
        backend = OverkizBackend(CONFIG.cozy_user, CONFIG.cozy_pass)
    live = S.db.get_setting("live_mode")
    S.boiler = Boiler(backend, S.db, dry_run=CONFIG.dry_run if live is None else not live,
                      poll_seconds=CONFIG.poll_seconds)
    S.notifier = Notifier(S.db, CONFIG.data_dir)
    S.ctl = Controller(S.boiler, S.db, S.notifier)
    if CONFIG.magellan:
        S.magellan = Magellan(CONFIG.cozy_user, CONFIG.cozy_pass, S.db, S.notifier,
                              fake_file=Path(__file__).parent / "fixtures" / "magellan.json" if CONFIG.fake else None)
        S.ctl.magellan = S.magellan
    S.db.log("info", "system", "Démarrage du serveur" + (" (simulation)" if S.boiler.dry_run else ""))
    S.boiler.start()
    S.ctl.start()
    if S.magellan:
        S.magellan.start()
    yield
    if S.magellan:
        await S.magellan.stop()
    await S.ctl.stop()
    await S.boiler.stop()


app = FastAPI(title="Chaudière", lifespan=lifespan)


# ------------------------------------------------------------- sécurité
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "connect-src 'self'; worker-src 'self'; manifest-src 'self'; frame-ancestors 'none'; "
       "base-uri 'none'; form-action 'self'; object-src 'none'")
SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
}


def _same_origin(request: Request) -> bool:
    """Refuse les écritures venues d'un autre site (CSRF), même d'un autre sous-domaine du domaine."""
    site = request.headers.get("sec-fetch-site")
    if site is not None:
        return site in ("same-origin", "none")
    origin = request.headers.get("origin")
    if origin is None:  # client hors navigateur (curl…)
        return True
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    return origin.split("://", 1)[-1].rstrip("/") == host.split(",")[0].strip()


@app.middleware("http")
async def security(request: Request, call_next):
    if request.method in UNSAFE_METHODS and not _same_origin(request):
        S.db.log("warning", "system", "Requête refusée : origine étrangère",
                 {"path": request.url.path, "origin": request.headers.get("origin"),
                  "sec-fetch-site": request.headers.get("sec-fetch-site")})
        return JSONResponse({"detail": "Origine refusée"}, status_code=403)
    resp = await call_next(request)
    for k, v in SECURITY_HEADERS.items():
        resp.headers.setdefault(k, v)
    return resp


@app.exception_handler(ValueError)
async def value_error(_: Request, exc: ValueError):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(RuntimeError)
async def runtime_error(_: Request, exc: RuntimeError):
    return JSONResponse({"detail": str(exc)}, status_code=409)


def user(request: Request) -> str | None:
    return request.headers.get(CONFIG.user_header)


def settings() -> dict[str, Any]:
    out = {k: S.db.get_setting(k, v) for k, v in SETTINGS_DEFAULTS.items()}
    out["dry_run"] = S.boiler.dry_run
    out["weather_position"] = S.ctl.weather_position()
    return out


def _version(v: Any) -> Any:
    """La chaudière donne sa version en hexadécimal ASCII (ex. 41323832... → A182...)."""
    try:
        return bytes.fromhex(str(v)).decode("ascii").strip() or v
    except (ValueError, UnicodeDecodeError):
        return v


def _fault() -> dict | None:
    """Défaut en cours (code, libellé Atlantic, depuis quand) pour le bandeau de l'accueil."""
    code = S.ctl.fault_code()
    if code is None:
        return None
    f = S.db.get_setting("fault") or {}
    since = f.get("since") if str(f.get("code")) == str(code) else None
    return {"code": code, "label": S.magellan.fault_label(code) if S.magellan else None, "since": since}


def _override_end(ov: dict | None) -> float | None:
    """Heure à laquelle l'appli mettra fin au changement fait au thermostat."""
    if not ov:
        return None
    if ov.get("source") == "app":
        return ov["until"]
    policy = S.ctl.override_policy
    if policy == "2h":
        return ov["since"] + 7200
    if policy == "until_slot":
        nxt = S.ctl.plan().next_change(P.ts_local(max(ov["slot_start"], time.time() - 60)))
        return nxt[1].timestamp() if nxt else None
    return None


def _round(v: Any) -> Any:
    try:
        return round(float(v), 1)
    except (TypeError, ValueError):
        return v


# ------------------------------------------------------------------ lecture
@app.get("/api/status")
def status(request: Request) -> dict:
    b, ctl = S.boiler, S.ctl
    st = settings()
    stale = st["stale_minutes"] * 60
    now = P.now_local()
    plan_info: dict[str, Any] = {}
    try:
        plan = ctl.plan()
        want = P.desired_targets(plan, now, ctl.cold_active(), ctl.cold, S.db.get_setting("manual"))
        cur, start = plan.slot_at(now)
        nxt = plan.next_change(now)
        plan_info = {
            "slot": cur.preset, "slot_start": start.isoformat(), "level": cur.level,
            "target": want["current"], "manual": bool(want.get("manual")),
            "next": {"preset": nxt[0].preset, "at": nxt[1].isoformat(),
                     "temp": P.slot_temp(nxt[0], ctl.cold_active(), ctl.cold)} if nxt else None,
        }
    except P.PlanningError as exc:
        plan_info = {"error": str(exc)}

    ages = {role: b.age(role) for role in b.devices}
    worst = max((a for r, a in ages.items() if r in ("zone", "sensor", "boiler", "dhw") and a is not None), default=None)
    health = "ok"
    if not b.connected or not b.gateway_online:
        health = "offline"
    elif worst is not None and worst > stale:
        health = "stale"
    today = time.strftime("%Y-%m-%d")
    conso = ctl.consumption(1).get(today, {})
    ov = S.db.get_setting("thermostat_override")
    last_cmd = S.db.query("SELECT * FROM commands ORDER BY ts DESC LIMIT 1")
    alerts24 = S.db.query("SELECT COUNT(*) AS n FROM journal WHERE level IN ('warning','error') AND ts > ?",
                          (time.time() - 86400,))[0]["n"]
    return {
        "user": user(request),
        "health": health,
        "dry_run": b.dry_run,
        "connection": {
            "cloud": b.connected, "gateway": b.gateway_online, "error": b.last_error,
            "last_ok": b.last_ok, "latency_ms": b.latency_ms, "requests_per_hour": len(b.requests),
        },
        "ages": ages,
        "room": {"temp": _round(b.state("sensor", "core:TemperatureState")), "trend": ctl.room_trend()},
        "outside": {"temp": _round(ctl.outside.get("temp")), "code": ctl.outside.get("code"),
                    "is_day": ctl.outside.get("is_day", 1), "fresh": P.is_fresh(ctl.outside.get("ts"), 3 * 3600)},
        "zone": {
            "effective_target": _round(b.state("zone", "core:TargetTemperatureState")),
            "comfort": _round(b.state("zone", "core:ComfortHeatingTargetTemperatureState")),
            "eco": _round(b.state("zone", "core:EcoHeatingTargetTemperatureState")),
            "mode": b.state("zone", "io:PassAPCHeatingModeState"),
            "profile": b.state("zone", "io:PassAPCHeatingProfileState"),
            "derogation": S.ctl.derogation_active(),
            "derogated_target": _round(S.ctl.derogated_temp()),
            "heating_on": (lambda v: None if v is None else v == "on")(b.state("zone", "core:HeatingOnOffState")),
        },
        "water": S.magellan.status() if S.magellan else None,
        "boiler": {
            "error_code": b.state("boiler", "core:ErrorCodeState"),
            "fault": _fault(),
            "error_label": S.magellan.fault_label(b.state("boiler", "core:ErrorCodeState")) if S.magellan else None,
            "operating_mode": b.state("boiler", "io:PassAPCOperatingModeState"),
            "rssi": b.state("boiler", "core:RSSILevelState"),
            "rssi_level": b.state("boiler", "core:DiscreteRSSILevelState"),
        },
        "dhw": {
            "on": b.state("dhw", "core:DHWOnOffState") == "on",
            "boost": b.state("dhw", "core:BoostOnOffState") == "on",
            "target": b.state("dhw", "core:TargetDHWTemperatureState"),
            "comfort": b.state("dhw", "core:ComfortTargetDHWTemperatureState"),
            "eco": b.state("dhw", "core:EcoTargetDHWTemperatureState"),
            "mode": b.state("dhw", "io:PassAPCDHWModeState"),
        },
        "plan": plan_info,
        "thermostat_override": ({**ov, "until": _override_end(ov)}
                                if ov and (ctl.derogation_active() or (ov.get("source") == "app" and time.time() - ov["since"] < 120))
                                else None),
        "refresh": b.refresh_status(),
        "season": {**ctl.season, "summer": ctl.summer_active(), "mean3": ctl.outside.get("mean3")},
        "dhw_plan": {**ctl.dhw_plan, "night_now": ctl.dhw_night(now)},
        "boiler_info": {
            "model": b.state("boiler", "core:ProductModelNameState"),
            "type": b.state("boiler", "io:PassAPCProductTypeState"),
            "version": _version(b.state("boiler", "core:VersionState")),
            "program": b.state("zone", "core:ActiveHeatingTimeProgramState"),
            "zones": b.state("boiler", "core:ZonesNumberState"),
        },
        "override_policy": st["override_policy"],
        "absence": ctl.absence(),
        "cold": {**ctl.cold, "active": ctl.cold_active(), "outside": ctl.outside},
        "today": {"kwh": round(conso.get("total", 0.0), 1), "eur": round(conso.get("total", 0.0) * st["gas_price"], 2)},
        "last_command": last_cmd[0] if last_cmd else None,
        "alerts_24h": alerts24,
    }


@app.get("/api/raw")
def raw() -> dict:
    out: dict[str, Any] = {r: {"label": d.label, "type": d.controllable, "available": d.available, "states": d.states}
                           for r, d in S.boiler.devices.items()}
    if S.magellan and S.magellan.data:
        out["magellan"] = {"name": S.magellan.data.get("name"), "capabilities": S.magellan.data.get("raw")}
    return out


@app.get("/api/journal")
def journal(kind: str | None = None, level: str | None = None, limit: int = 200) -> list[dict]:
    return S.db.journal(limit=min(limit, 1000), kind=kind, level=level)


DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@app.get("/api/consumption")
def consumption(days: int = 45) -> dict:
    """Jours relevés (complets ou non), comparaison des 2 dernières semaines, prix du kWh."""
    c = Consumption(S.db)
    rows = c.days(max(1, min(days, 400)))
    first, last = c.coverage()
    return {"price": S.db.get_setting("gas_price", SETTINGS_DEFAULTS["gas_price"]), "days": rows,
            "compare": compare_weeks(rows), "first": first, "last": last}


@app.get("/api/consumption/months")
def consumption_months(months: int = 12) -> dict:
    return {"price": S.db.get_setting("gas_price", SETTINGS_DEFAULTS["gas_price"]),
            "months": Consumption(S.db).months(max(1, min(months, 24)))}


@app.get("/api/tips")
def get_tips() -> dict:
    """Pistes d'économie calculées sur les relevés (voir tips.py)."""
    return tips.compute(S.db, S.db.get_setting("gas_price", SETTINGS_DEFAULTS["gas_price"]),
                        short_cycle=S.magellan.rate() if S.magellan else None,
                        short_cycle_limit=float(S.db.get_setting("short_cycle_per_hour", SETTINGS_DEFAULTS["short_cycle_per_hour"])),
                        hidden=S.db.get_setting("tips_hidden", {}))


@app.post("/api/tips/{tip_id}/{action}")
def tip_action(tip_id: str, action: str, body: dict = Body(default={})) -> dict:
    """hide : masquer 30 jours ; done : appliqué (masqué aussi, et son effet est mesuré ensuite)."""
    if not re.fullmatch(r"[a-z_]{1,32}", tip_id) or action not in ("hide", "done"):
        raise HTTPException(400, "Piste ou action inconnue")
    hidden = S.db.get_setting("tips_hidden", {}) or {}
    hidden[tip_id] = time.time()
    S.db.set_setting("tips_hidden", hidden)
    if action == "done":
        title = str(body.get("title") or tip_id)[:120]
        tips.note_change(S.db, f"Conseil appliqué : {title}")
        S.db.log("info", "planning", f"Conseil appliqué : {title}")
    return {"ok": True}


@app.get("/api/consumption/day")
def consumption_day(date: str) -> dict:
    if not DATE_RE.match(date):
        raise HTTPException(400, "Date attendue au format AAAA-MM-JJ")
    try:
        out = Consumption(S.db).day_detail(date)
    except ValueError as exc:
        raise HTTPException(400, "Date invalide") from exc
    out["price"] = S.db.get_setting("gas_price", SETTINGS_DEFAULTS["gas_price"])
    return out


@app.get("/api/planning")
def get_planning() -> dict:
    ctl = S.ctl
    out: dict[str, Any] = {"presets": ctl.presets, "week": ctl.week, "cold": ctl.cold,
                           "cold_active": ctl.cold_active(), "outside": ctl.outside,
                           "position": ctl.weather_position()}
    try:
        plan = ctl.plan()
        out["levels"] = {str(d): [s.level for s in plan.days[d]] for d in range(7)}
        out["comfort_ranges"] = [[(P.fmt(a), P.fmt(b)) for a, b in r] for r in plan.comfort_ranges()]
    except P.PlanningError as exc:
        out["error"] = str(exc)
    return out


# ---------------------------------------------------------------- écriture
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _check_preset(p: Any) -> None:
    """Les consignes sont réaffichées telles quelles par l'interface : refuser tout ce qui n'est pas attendu."""
    if not isinstance(p, dict):
        raise ValueError("Consigne invalide")
    if not isinstance(p.get("id"), str) or not 1 <= len(p["id"]) <= 40:
        raise ValueError("Identifiant de consigne invalide")
    if not isinstance(p.get("name"), str) or not 1 <= len(p["name"]) <= 40:
        raise ValueError("Nom de consigne invalide (1 à 40 caractères)")
    if not isinstance(p.get("color"), str) or not COLOR_RE.match(p["color"]):
        raise ValueError("Couleur invalide (format #RRGGBB)")


@app.put("/api/planning")
def put_planning(body: dict = Body(...)) -> dict:
    presets = body.get("presets", S.ctl.presets)
    week = body.get("week", S.ctl.week)
    for p in presets:
        _check_preset(p)
        if not 7 <= float(p["temp"]) <= 28:
            raise ValueError(f"{p['name']} : température hors plage (7–28 °C)")
    plan = P.Plan(presets, week)  # lève PlanningError si invalide
    S.db.set_setting("presets", presets)
    S.db.set_setting("week", plan.week)
    S.db.log("info", "planning", "Planning modifié")
    tips.note_change(S.db, "Planning modifié")
    S.ctl.kick()
    return get_planning()


@app.put("/api/cold")
def put_cold(body: dict = Body(...)) -> dict:
    cold = {**S.ctl.cold, **{k: body[k] for k in P.DEFAULT_COLD if k in body}}
    S.db.set_setting("cold", cold)
    S.ctl.kick()
    return cold


@app.post("/api/setpoint")
async def setpoint(body: dict = Body(...)) -> dict:
    until = body.get("until")
    return await S.ctl.set_derogation(float(body["temp"]), None if until is None else float(until))


@app.post("/api/back-to-planning")
async def back_to_planning() -> dict:
    return await S.ctl.cancel_override()


@app.post("/api/absence")
async def absence(body: dict = Body(...)) -> dict:
    if not 5 <= float(body.get("temp", 12)) <= 20:
        raise ValueError("Température d'absence entre 5 et 20 °C")
    return await S.ctl.start_absence(
        days=int(body["days"]), return_hm=body.get("return_time", "18:00"),
        temp=float(body.get("temp", 12)), dhw_off=bool(body.get("dhw_off", True)),
        start_ts=body.get("start_ts"),
    )


@app.delete("/api/absence")
async def end_absence() -> dict:
    return await S.ctl.stop_absence()


@app.post("/api/dhw/boost")
async def dhw_boost(body: dict = Body(...)) -> dict:
    on = "on" if body.get("on", True) else "off"
    return await S.boiler.send("dhw", [("setBoostOnOffState", [on])], f"Boost eau chaude {on}")


@app.post("/api/heating/on")
async def heating_on() -> dict:
    return await S.boiler.send("zone", [("setHeatingOnOffState", ["on"]), ("setPassAPCHeatingMode", ["internalScheduling"])],
                               "Chauffage rallumé (demandé dans l'appli)")


@app.post("/api/refresh")
async def refresh() -> dict:
    """Relecture forcée : la chaudière renvoie ses valeurs (suivi dans /api/status → refresh)."""
    return {"status": "ok", "refresh": await S.boiler.force_refresh()}


@app.put("/api/season")
def put_season(body: dict = Body(...)) -> dict:
    return S.ctl.set_season(body)


@app.put("/api/dhw")
def put_dhw(body: dict = Body(...)) -> dict:
    return S.ctl.set_dhw_plan(body)


@app.get("/api/geocode")
async def geocode(q: str) -> list[dict]:
    """Recherche d'une ville (Open-Meteo), quand la géolocalisation du navigateur est bloquée."""
    import httpx

    try:
        async with httpx.AsyncClient(timeout=10) as http:
            r = await http.get("https://geocoding-api.open-meteo.com/v1/search",
                               params={"name": q, "count": 5, "language": "fr", "format": "json"})
            r.raise_for_status()
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Recherche de ville indisponible ({type(exc).__name__})") from exc
    return [{"name": g["name"], "admin": g.get("admin1") or g.get("admin2"), "country": g.get("country"),
             "lat": round(g["latitude"], 3), "lon": round(g["longitude"], 3)} for g in r.json().get("results", [])]


@app.post("/api/resend")
async def resend() -> dict:
    await S.ctl.reconcile(force=True)
    return {"status": "ok"}


@app.post("/api/reconnect")
async def reconnect() -> dict:
    await S.boiler.backend.close()
    S.boiler.connected = False
    S.db.log("info", "connection", "Reconnexion demandée")
    return {"status": "ok"}


@app.get("/api/settings")
def get_settings() -> dict:
    return settings()


@app.put("/api/settings")
def put_settings(body: dict = Body(...)) -> dict:
    for k, v in body.items():
        if k not in SETTINGS_DEFAULTS:
            raise ValueError(f"Réglage inconnu : {k}")
        if k == "override_policy" and v not in ("until_slot", "2h"):
            raise ValueError("Valeur invalide")
        if k == "short_cycle_per_hour" and not (isinstance(v, (int, float)) and 1 <= v <= 30):
            raise ValueError("Seuil entre 1 et 30 démarrages par heure")
        S.db.set_setting(k, v)
        if k == "live_mode":
            S.boiler.dry_run = CONFIG.dry_run if v is None else not v
            S.db.log("warning", "system", "Envoi réel à la chaudière ACTIVÉ" if not S.boiler.dry_run else "Mode simulation activé")
    S.ctl.kick()
    return settings()


# --------------------------------------------------------------------- push
@app.get("/api/push/key")
def push_key() -> dict:
    return {"key": S.notifier.public_key, "subscriptions": S.notifier.count()}


@app.post("/api/push/subscribe")
def push_subscribe(request: Request, body: dict = Body(...)) -> dict:
    # Le serveur enverra des requêtes à cette adresse : seulement un service de push en https.
    if not isinstance(body.get("endpoint"), str) or not body["endpoint"].startswith("https://"):
        raise ValueError("Abonnement invalide")
    S.notifier.subscribe(body, user(request))
    return {"status": "ok"}


@app.post("/api/push/unsubscribe")
def push_unsubscribe(body: dict = Body(...)) -> dict:
    S.notifier.unsubscribe(body["endpoint"])
    return {"status": "ok"}


@app.post("/api/push/test")
def push_test() -> dict:
    n = S.notifier.send("test", "Test", "Les notifications fonctionnent.")
    return {"sent": n}


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "cloud": S.boiler.connected}


# --------------------------------------------------------------- webapp
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/sw.js")
def sw() -> FileResponse:
    return FileResponse(STATIC / "sw.js", media_type="text/javascript", headers={"Service-Worker-Allowed": "/"})


@app.get("/manifest.webmanifest")
def manifest() -> FileResponse:
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json")


def _asset_version() -> str:
    """Empreinte des fichiers de l'interface : change à chaque nouvelle image, force le rechargement."""
    import hashlib

    h = hashlib.sha1()
    for name in ("app.js", "style.css", "sw.js", "manifest.webmanifest"):
        h.update((STATIC / name).read_bytes())
    return h.hexdigest()[:10]


ASSET_VERSION = _asset_version()


@app.middleware("http")
async def no_stale_assets(request: Request, call_next):
    resp = await call_next(request)
    if request.url.path.startswith("/static/") or request.url.path in ("/sw.js", "/manifest.webmanifest"):
        # Toujours revalider auprès du serveur (ETag) : jamais de vieille version servie du cache.
        resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.get("/")
def index() -> HTMLResponse:
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    for name in ("app.js", "style.css"):
        html = html.replace(f"/static/{name}", f"/static/{name}?v={ASSET_VERSION}")
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})
