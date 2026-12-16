"""Réglages du panneau rangés dans sa base, avec le .env pour seul repli.

Objectif : qu'un panneau neuf démarre et se règle sans fichier .env. Une valeur
écrite ici l'emporte sur la variable d'environnement du même rôle ; une valeur
absente laisse le .env (ou l'environnement) décider, de sorte qu'une
installation existante ne change pas de comportement tant qu'on ne touche à
rien.

Ne sont pas ici les valeurs que le panneau doit connaître AVANT d'ouvrir sa
base — DATA_DIR, DB_PATH, HOST et PORT : elles restent dans l'environnement.
Les webhooks Discord ont déjà leur propre table (discord_settings).
"""

from __future__ import annotations

import logging
import os

from . import config as C
from .db import db

log = logging.getLogger(__name__)

# clé → (champ de Config, type, faut-il redémarrer pour que ça prenne effet)
CHAMPS: dict[str, tuple[str, str, bool]] = {
    "server_description": ("server_description", "texte", False),
    "kofi_url":           ("kofi_url", "texte", False),
    "allowed_origin":     ("allowed_origin", "texte", True),
    "trust_proxy":        ("trust_proxy", "texte", True),
    "cookie_secure":      ("cookie_secure", "booleen", False),
}

REDEMARRAGE = tuple(cle for cle, (_, _, r) in CHAMPS.items() if r)


def lire() -> dict[str, str]:
    """Les seules valeurs écrites en base (les clés absentes viennent du .env)."""
    return {r["key"]: r["value"] for r in db().all("SELECT key, value FROM panel_settings")
            if r["key"] in CHAMPS}


def ecrire(cle: str, valeur: str | None) -> None:
    """Pose une valeur, ou la retire (valeur None) pour repasser au repli .env."""
    if cle not in CHAMPS:
        raise KeyError(cle)
    if valeur is None:
        db().run("DELETE FROM panel_settings WHERE key = ?", [cle])
    else:
        db().run("INSERT INTO panel_settings (key, value) VALUES (?, ?) "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value", [cle, valeur])


def _depuis_environnement(cle: str, genre: str):
    """Le repli : la variable d'environnement du même nom, en majuscules."""
    brut = os.environ.get(cle.upper(), "")
    return brut == "true" if genre == "booleen" else brut


def appliquer() -> None:
    """Met la configuration en mémoire d'accord avec la base.

    Appelé après l'ouverture de la base et après chaque modification :
    load_config() ne peut pas lire la base, elle n'est pas encore ouverte.
    Une clé retirée de la base revient à sa valeur d'environnement — sans quoi
    « vider le champ pour revenir au .env » ne reviendrait à rien du tout.
    """
    try:
        stockes = lire()
    except Exception:      # base pas encore migrée : le .env fait foi, le panneau démarre quand même
        log.exception("Réglages du panneau illisibles — on s'en tient à l'environnement")
        return
    for cle, (champ, genre, _) in CHAMPS.items():
        if cle in stockes:
            valeur = stockes[cle] == "true" if genre == "booleen" else stockes[cle]
        else:
            valeur = _depuis_environnement(cle, genre)
        setattr(C.config, champ, valeur)


def valeurs_effectives() -> dict[str, dict]:
    """Ce que le panneau applique vraiment, et d'où ça vient — pour l'écran des réglages."""
    stockes = lire()
    sortie = {}
    for cle, (champ, genre, redemarrage) in CHAMPS.items():
        actuelle = getattr(C.config, champ)
        sortie[cle] = {
            "valeur": "true" if actuelle is True else ("false" if actuelle is False else (actuelle or "")),
            "genre": genre,
            "source": "base" if cle in stockes else "environnement",
            "redemarrage": redemarrage,
        }
    return sortie
