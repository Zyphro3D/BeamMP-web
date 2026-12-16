"""Vue d'ensemble : tous les serveurs côte à côte, les ennuis en premier (P4).

Rien de nouveau n'est collecté ici : l'écran agrège ce que le panneau sait déjà
(état en direct, alertes du surveillant de journal, mods actifs, temps de marche).
Un seul appel pour tous les serveurs, au lieu d'un appel par serveur et par donnée.
"""

from __future__ import annotations

import asyncio

from starlette.requests import Request
from starlette.routing import Route

from . import config as C
from .agent import can_restart
from .db import db
from .logwatch import active_alerts
from .routes_public import status_payload
from .security import require_auth
from .web import ok

# Classement : ce qui demande un geste d'abord. Un serveur qui crie passe devant un
# serveur éteint, qui passe devant un serveur qui tourne. À égalité, le plus peuplé.
def _rang(s: dict) -> tuple:
    return (0 if s["alerts"] else 1,
            0 if not s["online"] else 1,
            -s.get("playerCount", 0),
            s["name"].lower())


async def _un_serveur(inst) -> dict:
    status = await status_payload(inst.id)
    actifs = db().one(
        "SELECT COUNT(*) AS n FROM mods WHERE instance_id = ? AND active = 1", [inst.id])
    return {
        "id": inst.id,
        "name": inst.name,
        "canRestart": can_restart(inst),
        "online": bool(status.get("online")),
        "playerCount": status.get("playerCount", 0),
        "maxPlayers": status.get("maxPlayers", 0),
        "players": status.get("players", []),
        "mapName": status.get("mapName") or status.get("map") or "",
        "uptimeMs": status.get("uptimeMs", 0),
        "activeMods": (actifs or {}).get("n", 0),
        "alerts": active_alerts(inst.id),
    }


async def overview(request: Request):
    require_auth(request)
    # Les serveurs sont interrogés en parallèle : un serveur injoignable ne doit pas
    # faire attendre les autres (chaque appel a déjà son propre délai de garde).
    serveurs = list(await asyncio.gather(*(_un_serveur(i) for i in C.config.instances)))
    serveurs.sort(key=_rang)
    return ok({
        "servers": serveurs,
        "totals": {
            "servers": len(serveurs),
            "online": sum(1 for s in serveurs if s["online"]),
            "players": sum(s["playerCount"] for s in serveurs),
            "alerts": sum(len(s["alerts"]) for s in serveurs),
        },
    })


routes = [
    Route("/api/overview", overview),
]
