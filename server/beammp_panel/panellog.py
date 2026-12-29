"""Journal du panneau gardé en mémoire, pour l'écran « Journaux » (P5).

Le panneau écrit ses messages sur la sortie standard (journald, `docker logs`) : personne ne les
voit depuis l'interface. Ce greffon de journalisation garde les derniers messages en mémoire —
rien n'est écrit sur le disque, rien n'est conservé après un redémarrage.
"""

from __future__ import annotations

import logging
import threading
from collections import deque
from typing import Any

MAX = 2000
_lignes: deque[dict[str, Any]] = deque(maxlen=MAX)
_lock = threading.Lock()


class MemoryHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001 — un journal ne doit jamais faire tomber l'appli
            message = record.msg if isinstance(record.msg, str) else "<message illisible>"
        ligne = {
            "time": self.format_time(record),
            "level": record.levelname,
            "logger": record.name,
            "message": message,
        }
        with _lock:
            _lignes.append(ligne)

    @staticmethod
    def format_time(record: logging.LogRecord) -> str:
        from datetime import datetime, timezone
        return datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="seconds")


def install() -> None:
    """Branche le greffon sur le journal du panneau, une seule fois."""
    # httpx écrit chaque requête au niveau INFO, adresse entière comprise : celle d'un webhook Discord
    # est un secret, elle finissait en clair dans les journaux du conteneur (29/12/2026).
    logging.getLogger("httpx").setLevel(logging.WARNING)
    root = logging.getLogger("beammp_panel")
    if any(isinstance(h, MemoryHandler) for h in root.handlers):
        return
    root.addHandler(MemoryHandler())


def lines(limit: int = 500) -> list[dict[str, Any]]:
    with _lock:
        return list(_lignes)[-limit:]


def reset() -> None:
    with _lock:
        _lignes.clear()
