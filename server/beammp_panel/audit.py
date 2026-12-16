"""Journal d'audit (P8) : qui a fait quoi, d'où, et quand.

Ce que le panneau savait jusqu'ici, c'est **ce qui s'est passé** (le fil d'activité, en mémoire).
Ce journal-ci dit **qui l'a fait**, il est écrit en base, et il survit à un redémarrage.

Trois règles tenues dans le code :
- **aucun secret n'y entre** : on y écrit qu'une AuthKey a changé, jamais sa valeur ;
- l'écriture ne fait jamais tomber l'action qu'elle décrit (un journal cassé ne casse pas le panneau) ;
- les lignes trop vieilles partent toutes seules (rétention, `RETENTION_JOURS`).
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from starlette.requests import Request

from .db import db, now_iso
from .security import client_ip

log = logging.getLogger("beammp_panel.audit")

RETENTION_JOURS = 180

# Les mots qui ne doivent jamais apparaître en clair dans le détail d'une ligne.
SECRETS = ("key", "token", "secret", "password", "webhook", "authkey")


def _sans_secret(details: dict[str, Any] | None) -> dict[str, Any]:
    """Les valeurs sensibles sont remplacées par un simple « défini / vide », jamais tronquées."""
    propre: dict[str, Any] = {}
    for cle, valeur in (details or {}).items():
        if any(mot in cle.lower() for mot in SECRETS):
            propre[cle] = "défini" if valeur else "vide"
        elif isinstance(valeur, (str, int, float, bool)) or valeur is None:
            propre[cle] = valeur
        else:
            propre[cle] = str(valeur)[:200]
    return propre


def ecrire(request: Request | None, user: dict[str, Any] | str | None, action: str,
           cible: str = "", instance_id: str = "", details: dict[str, Any] | None = None) -> None:
    """Pose une ligne. N'échoue jamais : au pire elle manque, et le panneau le dit dans ses logs."""
    try:
        nom = user if isinstance(user, str) else (user or {}).get("username", "")
        db().run(
            "INSERT INTO audit_log (at, username, action, target, instance_id, ip, details) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [now_iso(), nom or "", action, cible, instance_id,
             client_ip(request) if request is not None else "",
             _json(_sans_secret(details))])
    except Exception:  # noqa: BLE001 — un journal ne doit jamais casser l'action qu'il décrit
        log.exception("Journal d'audit : ligne non écrite (action %s)", action)


def _json(valeur: dict[str, Any]) -> str:
    import json
    return json.dumps(valeur, ensure_ascii=False)


def purge(jours: int = RETENTION_JOURS) -> int:
    """Retire les lignes trop vieilles. Renvoie le nombre de lignes parties."""
    limite = (datetime.now(timezone.utc) - timedelta(days=jours)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    cur = db().run("DELETE FROM audit_log WHERE at < ?", [limite])
    return cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0


def lire(limite: int = 200, action: str = "", username: str = "", recherche: str = "") -> list[dict[str, Any]]:
    sql = "SELECT * FROM audit_log WHERE 1 = 1"
    params: list[Any] = []
    if action:
        sql += " AND action = ?"
        params.append(action)
    if username:
        sql += " AND username = ?"
        params.append(username)
    if recherche:
        sql += " AND (target LIKE ? OR details LIKE ? OR action LIKE ?)"
        params += [f"%{recherche}%"] * 3
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(max(1, min(limite, 5000)))
    return db().all(sql, params)
