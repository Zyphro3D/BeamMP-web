"""Routes de la console en jeu (lot 5) : le greffon ZyphroConsole, le chat, l'expulsion et les
blocages.

Admin et super-admin seulement — les deux seuls rôles depuis la 3.6 (`require_admin`). Poser le
greffon change ce que le serveur exécute : celui-là est réservé au super-admin. Chaque geste qui
touche un joueur passe au journal d'audit, avec la raison, parce que c'est le genre de geste
qu'on relit plus tard.

Promesse tenue : tant que le greffon n'est pas posé ET frais, l'API refuse les gestes en jeu au
lieu de les accepter dans le vide. C'est la règle du lot 2 — un panneau n'offre pas un geste
qu'il ne peut pas tenir.
"""

from __future__ import annotations

from datetime import datetime, timezone

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.routing import Route

from . import audit, console
from .db import db, now_iso
from .security import ApiError, require_admin, require_superadmin
from .web import instance_or_404, json_body, ok

# Clé spéciale : le pseudo passé à onPlayerAuth. Faible (un pseudo change), mais c'est parfois
# la seule prise quand le service d'authentification ne rend pas d'identifiant exploitable.
CLE_NOM = "nom"


def _texte(body: dict, champ: str, maxi: int, obligatoire: bool = True) -> str:
    valeur = body.get(champ)
    if valeur is None and not obligatoire:
        return ""
    if not isinstance(valeur, str) or not valeur.strip():
        if obligatoire:
            raise ApiError(400, f"{champ} est obligatoire")
        return ""
    valeur = valeur.strip()
    if len(valeur) > maxi:
        raise ApiError(400, f"{champ} dépasse {maxi} caractères")
    return valeur


def _greffon_pret(inst) -> dict:
    """L'état du greffon, ou une erreur 409 s'il ne tourne pas : mieux vaut refuser le geste que
    de le déposer dans un fichier que personne ne lit."""
    if not console.installe(inst):
        raise ApiError(409, "Le greffon ZyphroConsole n'est pas posé sur ce serveur")
    etat = console.lire_etat(inst)
    if etat is None or not etat["frais"]:
        raise ApiError(409, "Le greffon ne répond pas : le serveur est-il démarré depuis que le "
                            "greffon a été posé ?")
    return etat


def _epoch(jusqu_a: str | None) -> int | None:
    """Une date ISO -> secondes depuis l'époque, la seule horloge du greffon (os.time)."""
    if not jusqu_a:
        return None
    try:
        d = datetime.fromisoformat(jusqu_a)
    except ValueError:
        raise ApiError(400, "jusqu_a doit être une date ISO (2026-12-25T20:00:00)")
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return int(d.timestamp())


def _blocages(instance_id: str) -> list[dict]:
    return db().all(
        "SELECT id, cle, valeur, nom, raison, jusqu_a, cree_le, cree_par FROM blocages "
        "WHERE instance_id = ? ORDER BY cree_le DESC", [instance_id])


def _republier(inst) -> None:
    """Recopie la liste de la base vers bannis.json. Appelée après chaque changement : le greffon
    la relit toutes les 2 s, donc un déblocage agit sans redémarrage."""
    lignes = [dict(b, jusqu_a_epoch=_epoch(b["jusqu_a"])) for b in _blocages(inst.id)]
    console.ecrire_bannis(inst, lignes)


# --- lecture -----------------------------------------------------------------

async def get_console(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    etat = await run_in_threadpool(console.lire_etat, inst)
    joueurs = (etat or {}).get("joueurs", [])
    cles: set[str] = set()
    for j in joueurs:
        if isinstance(j, dict) and isinstance(j.get("identifiants"), dict):
            cles.update(j["identifiants"].keys())
    return ok({
        "installe": console.installe(inst),
        "version_installee": console.version_installee(inst),
        "version_livree": console.version_livree(),
        "etat": etat,
        "joueurs": joueurs,
        # Les clés d'identifiant que le greffon a vraiment vues : l'écran propose celles-là,
        # plus `nom`, au lieu de supposer qu'une clé « beammp » existe.
        "cles_identifiants": sorted(cles | {CLE_NOM}),
        "blocages": _blocages(inst.id),
    })


async def get_chat(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    try:
        depuis = int(request.query_params.get("depuis", "0"))
    except ValueError:
        raise ApiError(400, "depuis doit être un nombre")
    return ok(await run_in_threadpool(console.lire_chat, inst, max(depuis, 0)))


# --- gestes en jeu -----------------------------------------------------------

async def post_installer(request: Request):
    # Poser un fichier dans Resources/Server change ce que le serveur exécute : super-admin.
    user = require_superadmin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    await run_in_threadpool(console.poser, inst)
    await run_in_threadpool(_republier, inst)
    audit.ecrire(request, user, "greffon_pose", "ZyphroConsole", inst.id,
                 {"version": console.version_livree()})
    return ok({"installe": True, "version_installee": console.version_installee(inst),
               # Dit franchement ce qu'il reste à faire : BeamMP ne charge un greffon qu'au départ.
               "redemarrage_requis": True})


async def post_dire(request: Request):
    user = require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    _greffon_pret(inst)
    body = await json_body(request)
    texte = _texte(body, "texte", 400)
    id_joueur = body.get("id")
    if id_joueur is not None and not isinstance(id_joueur, int):
        raise ApiError(400, "id doit être un nombre")
    seq = await run_in_threadpool(console.envoyer_ordre, inst, "dire", None,
                                 texte=texte, id=id_joueur)
    audit.ecrire(request, user, "console_message", str(id_joueur or "tous"), inst.id,
                 {"texte": texte})
    return ok({"seq": seq})


async def post_expulser(request: Request):
    user = require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    _greffon_pret(inst)
    body = await json_body(request)
    if not isinstance(body.get("id"), int):
        raise ApiError(400, "id doit être un nombre")
    raison = _texte(body, "raison", 200, obligatoire=False)
    seq = await run_in_threadpool(console.envoyer_ordre, inst, "expulser", None,
                                  id=body["id"], raison=raison)
    audit.ecrire(request, user, "joueur_expulse", str(body["id"]), inst.id, {"raison": raison})
    return ok({"seq": seq})


# --- blocages ----------------------------------------------------------------

async def post_blocage(request: Request):
    user = require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    body = await json_body(request)
    cle = _texte(body, "cle", 40)
    valeur = _texte(body, "valeur", 200)
    nom = _texte(body, "nom", 80, obligatoire=False)
    raison = _texte(body, "raison", 200, obligatoire=False)
    jusqu_a = _texte(body, "jusqu_a", 40, obligatoire=False) or None
    _epoch(jusqu_a)          # refuse une date illisible avant d'écrire quoi que ce soit

    existe = db().one("SELECT id FROM blocages WHERE instance_id = ? AND cle = ? AND valeur = ?",
                      [inst.id, cle, valeur])
    if existe:
        raise ApiError(409, "Ce blocage existe déjà")
    db().run("INSERT INTO blocages (instance_id, cle, valeur, nom, raison, jusqu_a, cree_le, cree_par) "
             "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
             [inst.id, cle, valeur, nom, raison, jusqu_a, now_iso(), user.get("username")])
    await run_in_threadpool(_republier, inst)

    # Si le joueur est là, il part tout de suite ; sinon le blocage agira à sa prochaine
    # connexion. Ce n'est pas une erreur, et le greffon doit tourner pour le faire partir.
    parti = False
    id_joueur = body.get("id")
    if isinstance(id_joueur, int) and console.installe(inst):
        etat = console.lire_etat(inst)
        if etat is not None and etat["frais"]:
            await run_in_threadpool(console.envoyer_ordre, inst, "bannir", None,
                                    id=id_joueur, raison=raison)
            parti = True

    audit.ecrire(request, user, "joueur_bloque", f"{cle}={valeur}", inst.id,
                 {"nom": nom, "raison": raison, "jusqu_a": jusqu_a or "sans fin"})
    return ok({"blocages": _blocages(inst.id), "expulse_maintenant": parti})


async def delete_blocage(request: Request):
    user = require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    try:
        ident = int(request.path_params["blocageId"])
    except ValueError:
        raise ApiError(400, "Identifiant invalide")
    ligne = db().one("SELECT cle, valeur FROM blocages WHERE id = ? AND instance_id = ?",
                     [ident, inst.id])
    if ligne is None:
        raise ApiError(404, "Blocage introuvable")
    db().run("DELETE FROM blocages WHERE id = ?", [ident])
    await run_in_threadpool(_republier, inst)
    audit.ecrire(request, user, "joueur_debloque", f"{ligne['cle']}={ligne['valeur']}", inst.id)
    return ok({"blocages": _blocages(inst.id)})


routes = [
    Route("/api/i/{instanceId}/console", get_console, methods=["GET"]),
    Route("/api/i/{instanceId}/console/chat", get_chat, methods=["GET"]),
    Route("/api/i/{instanceId}/console/install", post_installer, methods=["POST"]),
    Route("/api/i/{instanceId}/console/dire", post_dire, methods=["POST"]),
    Route("/api/i/{instanceId}/console/expulser", post_expulser, methods=["POST"]),
    Route("/api/i/{instanceId}/console/blocages", post_blocage, methods=["POST"]),
    Route("/api/i/{instanceId}/console/blocages/{blocageId}", delete_blocage, methods=["DELETE"]),
]
