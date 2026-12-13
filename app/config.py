"""Configuration lue depuis l'environnement (fichier .env du docker compose)."""

import os
from dataclasses import dataclass
from pathlib import Path


def _bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in {"1", "true", "yes", "oui", "on"}


@dataclass(frozen=True)
class Config:
    cozy_user: str = os.environ.get("COZY_USER", "")
    cozy_pass: str = os.environ.get("COZY_PASS", "")
    data_dir: Path = Path(os.environ.get("DATA_DIR", "/data"))
    # Simulation : aucune commande n'est envoyée à la chaudière, elles sont seulement journalisées.
    dry_run: bool = _bool("DRY_RUN", True)
    # Faux client (développement sans compte Cozytouch).
    fake: bool = _bool("FAKE_BOILER", False)
    # En-tête posé par Authelia derrière Traefik.
    user_header: str = os.environ.get("USER_HEADER", "Remote-User")
    # Lecture seule de l'API Magellan (température de l'eau, brûleur). false pour la désactiver.
    magellan: bool = _bool("MAGELLAN", True)
    poll_seconds: float = float(os.environ.get("EVENT_POLL_SECONDS", "5"))


CONFIG = Config()
