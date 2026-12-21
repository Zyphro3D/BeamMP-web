"""Sauvegarde et restauration du panneau (P9).

Si la base du panneau disparaît, le catalogue, les descriptions, les images et les statistiques
partent avec elle : rien de tout cela n'est dans les fichiers du serveur de jeu.

Trois choses sont tenues ici, et ce sont elles qui font la différence entre une sauvegarde et
une illusion de sauvegarde :
- la base est copiée par l'API de sauvegarde de SQLite, **pas** par une copie de fichier :
  une copie brute d'une base en service peut donner une archive inutilisable ;
- une archive est **vérifiée** avant d'être restaurée (zip lisible, base ouvrable, tables présentes) ;
- une **copie de sécurité est prise juste avant** la restauration : se tromper d'archive ne doit
  pas être sans retour.
"""

from __future__ import annotations

import logging
import os
import shutil
import sqlite3
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import config as C
from .db import db, init_db

log = logging.getLogger("beammp_panel.backup")

DOSSIER = "sauvegardes"
PREFIXE = "panel-"
GARDEES = 14          # une par jour : deux semaines en arrière
NOM_BASE = "panel.db"
IMAGES = "images/"
# Les tables sans lesquelles une archive ne vaut rien : leur absence fait échouer la vérification.
TABLES_ATTENDUES = ("users", "mods", "known_players")


def dossier() -> str:
    return os.path.join(C.config.data_dir, DOSSIER)


def chemin(nom: str) -> str:
    return os.path.join(dossier(), nom)


def _horodatage() -> str:
    # Millisecondes comprises : deux archives de la même seconde (un clic, puis le filet pris
    # avant une restauration) gardent des noms distincts, et l'ordre des noms reste l'ordre du temps.
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")[:-3]


def creer(etiquette: str = "") -> dict[str, Any]:
    """Fabrique une archive et renvoie sa description. L'ancienne purge se fait ensuite."""
    os.makedirs(dossier(), exist_ok=True)
    suffixe = f"-{etiquette}" if etiquette else ""
    nom = f"{PREFIXE}{_horodatage()}{suffixe}.zip"
    # Deux archives dans la même seconde (un clic suivi du filet d'une restauration) ne doivent
    # pas porter le même nom : la seconde effacerait la première sans rien dire.
    n = 2
    while os.path.exists(chemin(nom)):
        nom = f"{PREFIXE}{_horodatage()}{suffixe}-{n}.zip"
        n += 1
    cible = chemin(nom)
    provisoire = cible + ".encours"
    base_copie = os.path.join(dossier(), f".base-{_horodatage()}.db")
    try:
        # Copie cohérente d'une base en service (API sauvegarde de SQLite).
        # `closing` : « with connect() » ne ferme pas la base, et Windows refuse d'effacer un fichier ouvert.
        with closing(sqlite3.connect(base_copie)) as sortie:
            db()._conn.backup(sortie)
        with zipfile.ZipFile(provisoire, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(base_copie, NOM_BASE)
            racine = Path(C.config.images_path)
            if racine.is_dir():
                for fichier in sorted(racine.rglob("*")):
                    if fichier.is_file() and ".thumbs" not in fichier.parts:
                        zf.write(fichier, IMAGES + str(fichier.relative_to(racine)))
        os.replace(provisoire, cible)
    finally:
        for reste in (base_copie, provisoire):
            if os.path.exists(reste):
                os.remove(reste)
    purger()
    return decrire(nom)


def decrire(nom: str) -> dict[str, Any]:
    stat = os.stat(chemin(nom))
    return {"name": nom, "size": stat.st_size,
            "at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(timespec="seconds")}


def lister() -> list[dict[str, Any]]:
    try:
        noms = [e.name for e in os.scandir(dossier())
                if e.is_file() and e.name.startswith(PREFIXE) and e.name.endswith(".zip")]
    except OSError:
        return []
    # Classées par date du fichier, pas par nom : « -10 » se range avant « -2 » dans l'ordre
    # des noms, et la plus récente se ferait purger en premier.
    # Le nom porte l'horodatage à la milliseconde : l'ordre des noms est l'ordre du temps.
    return [decrire(n) for n in sorted(noms, reverse=True)]


def purger(gardees: int = GARDEES) -> int:
    """Ne garde que les plus récentes. Renvoie le nombre d'archives retirées."""
    trop = lister()[gardees:]
    for archive in trop:
        os.remove(chemin(archive["name"]))
    return len(trop)


def verifier(nom: str) -> dict[str, Any]:
    """Une archive est-elle restaurable ? Lue pour de vrai, jamais crue sur parole."""
    fichier = chemin(nom)
    if not os.path.isfile(fichier):
        return {"ok": False, "raison": "introuvable"}
    try:
        with zipfile.ZipFile(fichier) as zf:
            if zf.testzip() is not None:
                return {"ok": False, "raison": "archive abîmée"}
            noms = zf.namelist()
            if NOM_BASE not in noms:
                return {"ok": False, "raison": "la base du panneau manque dans l'archive"}
            temporaire = fichier + ".verif.db"
            with zf.open(NOM_BASE) as source, open(temporaire, "wb") as sortie:
                shutil.copyfileobj(source, sortie)
        try:
            with closing(sqlite3.connect(temporaire)) as cx:
                tables = {r[0] for r in cx.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
                manquantes = [t for t in TABLES_ATTENDUES if t not in tables]
                if manquantes:
                    return {"ok": False, "raison": f"tables absentes : {', '.join(manquantes)}"}
                comptes = {t: cx.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES_ATTENDUES}
        finally:
            os.remove(temporaire)
    except (OSError, zipfile.BadZipFile, sqlite3.DatabaseError) as e:
        return {"ok": False, "raison": str(e)}
    return {"ok": True, "images": sum(1 for n in noms if n.startswith(IMAGES)), "tables": comptes}


def restaurer(nom: str) -> dict[str, Any]:
    """Remet une archive en place, après l'avoir vérifiée et pris une copie de l'état actuel."""
    bilan = verifier(nom)
    if not bilan["ok"]:
        raise ValueError(bilan["raison"])
    filet = creer("avant-restauration")
    fichier = chemin(nom)
    images = Path(C.config.images_path)
    with zipfile.ZipFile(fichier) as zf:
        db().close()
        try:
            with zf.open(NOM_BASE) as source, open(C.config.db_path, "wb") as sortie:
                shutil.copyfileobj(source, sortie)
            images.mkdir(parents=True, exist_ok=True)
            for membre in zf.namelist():
                if not membre.startswith(IMAGES) or membre.endswith("/"):
                    continue
                relatif = membre[len(IMAGES):]
                # Un nom qui tenterait de sortir du dossier des images est ignoré.
                destination = (images / relatif).resolve()
                if not str(destination).startswith(str(images.resolve())):
                    log.warning("Archive : entrée ignorée car hors du dossier des images (%s)", membre)
                    continue
                destination.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(membre) as source, open(destination, "wb") as sortie:
                    shutil.copyfileobj(source, sortie)
        finally:
            # La base est rouverte quoi qu'il arrive : le panneau ne doit pas rester sans base.
            init_db(C.config.db_path)
    return {"restored": nom, "safety": filet["name"]}


# ── sauvegarde quotidienne ─────────────────────────────────────

INTERVALLE_S = 24 * 3600


def due(intervalle_s: int = INTERVALLE_S) -> bool:
    """Faut-il une archive maintenant ? Oui si la plus récente date de plus d'un jour."""
    recentes = lister()
    if not recentes:
        return True
    derniere = datetime.fromisoformat(recentes[0]["at"])
    return (datetime.now(timezone.utc) - derniere).total_seconds() >= intervalle_s


async def boucle_quotidienne(intervalle_s: int = INTERVALLE_S) -> None:
    """Une archive par jour, sans tâche système à installer. Un échec ne tue pas la boucle."""
    import asyncio
    while True:
        try:
            if due(intervalle_s):
                archive = await asyncio.to_thread(creer)
                log.info("Sauvegarde quotidienne : %s", archive["name"])
        except Exception:  # noqa: BLE001 — la boucle doit survivre à un disque plein
            log.exception("Sauvegarde quotidienne impossible")
        await asyncio.sleep(min(intervalle_s, 3600))
