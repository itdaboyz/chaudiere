"""Notifications Web Push (clés VAPID générées au premier démarrage dans /data)."""

from __future__ import annotations

import base64
import json
import logging
import os
import time
from pathlib import Path

from .db import DB

log = logging.getLogger(__name__)

# Type d'alerte -> clé de réglage (cf. écran Réglages)
ALERT_SETTINGS = {
    "boiler_error": "notify_boiler_error",
    "gateway": "notify_gateway",
    "command": "notify_command",
    "cold_room": "notify_cold_room",
    "thermostat": "notify_thermostat",
    "short_cycle": "notify_short_cycle",
    "test": None,
}
DEFAULTS = {
    "notify_boiler_error": True,
    "notify_gateway": True,
    "notify_command": True,
    "notify_cold_room": False,
    "notify_thermostat": True,
    "notify_short_cycle": True,
}


class Notifier:
    def __init__(self, db: DB, data_dir: Path):
        self.db = db
        self.key_file = data_dir / "vapid_private.pem"
        self.public_key = ""
        self._vapid = None
        try:
            from py_vapid import Vapid01
            from cryptography.hazmat.primitives import serialization

            from cryptography.hazmat.primitives.asymmetric import ec

            if not self.key_file.exists():
                # Clé générée ici : Vapid01.generate_keys() casse avec les versions récentes de cryptography.
                key = ec.generate_private_key(ec.SECP256R1())
                self.key_file.write_bytes(key.private_bytes(
                    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
                ))
                self.key_file.chmod(0o600)
            self._vapid = Vapid01.from_file(str(self.key_file))
            raw = self._vapid.public_key.public_bytes(
                serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
            )
            self.public_key = base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
        except Exception:  # noqa: BLE001
            log.exception("VAPID indisponible : notifications push désactivées")

    def subscribe(self, sub: dict, user: str | None) -> None:
        self.db.execute(
            "INSERT INTO push_subscriptions(endpoint, data, user, ts) VALUES (?,?,?,?) "
            "ON CONFLICT(endpoint) DO UPDATE SET data=excluded.data, user=excluded.user, ts=excluded.ts",
            (sub["endpoint"], json.dumps(sub), user, time.time()),
        )

    def unsubscribe(self, endpoint: str) -> None:
        self.db.execute("DELETE FROM push_subscriptions WHERE endpoint = ?", (endpoint,))

    def count(self) -> int:
        return self.db.query("SELECT COUNT(*) AS n FROM push_subscriptions")[0]["n"]

    def enabled(self, alert: str) -> bool:
        key = ALERT_SETTINGS.get(alert)
        return True if key is None else bool(self.db.get_setting(key, DEFAULTS.get(key, True)))

    def send(self, alert: str, title: str, body: str, url: str = "/", tag: str | None = None) -> int:
        """Notification push. Même `tag` : remplace la précédente sur le téléphone au lieu d'en ajouter une."""
        if not self.enabled(alert) or self._vapid is None:
            return 0
        from pywebpush import WebPushException, webpush

        sent = 0
        for row in self.db.query("SELECT * FROM push_subscriptions"):
            try:
                webpush(
                    subscription_info=json.loads(row["data"]),
                    data=json.dumps({"title": title, "body": body, "url": url, "tag": tag}),
                    vapid_private_key=str(self.key_file),
                    vapid_claims={"sub": os.environ.get("VAPID_SUBJECT", "mailto:chaudiere@example.org")},
                    ttl=3600,
                )
                sent += 1
            except WebPushException as exc:
                status = getattr(exc.response, "status_code", None)
                if status in (404, 410):
                    self.unsubscribe(row["endpoint"])
                log.warning("push: %s", exc)
            except Exception:  # noqa: BLE001
                log.exception("push")
        return sent
