"""Premier démarrage sans fichier .env : la clé de session et le mot de passe du
premier accès sont fabriqués par le panneau lui-même.

Jusqu'ici le panneau refusait de démarrer sans JWT_SECRET et ne créait aucun
compte sans SUPERADMIN_USERNAME/SUPERADMIN_PASSWORD : il fallait un .env écrit à
la main. Le mode appli (appmode.py) savait déjà fabriquer la clé ; ce module
étend la même règle à tous les modes de lancement.

Rien n'est écrasé : une valeur posée dans l'environnement ou dans un .env garde
toujours le dessus, et le fichier de clé n'est écrit qu'une fois.
"""

from __future__ import annotations

import logging
import os
import secrets
import string
from pathlib import Path

log = logging.getLogger(__name__)

FICHIER_CLE = "secret.key"
FICHIER_PREMIER_ACCES = "premier-acces.txt"
COMPTE_PAR_DEFAUT = "admin"
# Sans ambiguïté à la lecture : ni O/0 ni I/l/1, le mot de passe est recopié à la main.
ALPHABET = "".join(c for c in string.ascii_letters + string.digits if c not in "O0Il1")


def _ecrire_prive(chemin: Path, contenu: str) -> None:
    """Écrit un fichier lisible par son seul propriétaire, sans fenêtre où il serait ouvert."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_suffix(chemin.suffix + ".tmp")
    # Créé avec les bons droits dès l'origine : un chmod après coup laisse un instant lisible par tous.
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(contenu)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    tmp.replace(chemin)


def cle_de_session(data_dir: str | Path) -> str:
    """Clé de signature des sessions, fabriquée au premier démarrage et relue ensuite.

    Les sessions survivent donc aux redémarrages, ce qui ne serait pas le cas
    d'une clé tirée en mémoire à chaque lancement.
    """
    chemin = Path(data_dir) / FICHIER_CLE
    if chemin.is_file():
        cle = chemin.read_text(encoding="utf-8").strip()
        if len(cle) >= 32:
            return cle
        log.warning("%s illisible ou trop court — une nouvelle clé est fabriquée (il faudra se reconnecter)", chemin)
    cle = secrets.token_hex(32)
    _ecrire_prive(chemin, cle + "\n")
    log.info("Clé de session fabriquée dans %s (aucun .env nécessaire)", chemin)
    return cle


def mot_de_passe_jetable() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(16))


def noter_premier_acces(data_dir: str | Path, username: str, password: str, url: str) -> Path:
    """Écrit le mot de passe du premier accès dans un fichier, et rend son chemin.

    Le mot de passe n'est jamais journalisé : le journal part dans Discord et
    dans l'écran « Journaux ». Seul le chemin du fichier est dit.
    """
    chemin = Path(data_dir) / FICHIER_PREMIER_ACCES
    _ecrire_prive(chemin, (
        "Premier accès au BeamMP Panel\n"
        "=============================\n\n"
        f"Adresse      : {url}\n"
        f"Utilisateur  : {username}\n"
        f"Mot de passe : {password}\n\n"
        "Changez ce mot de passe depuis le panneau (menu du compte, « Mot de passe »).\n"
        "Ce fichier disparaît de lui-même dès que c'est fait.\n"
    ))
    return chemin


def oublier_premier_acces(data_dir: str | Path, username: str) -> None:
    """Retire le fichier du premier accès quand c'est bien ce compte qui a changé de mot de passe.

    Un autre compte qui change le sien ne doit pas faire disparaître le mot de
    passe encore valable du premier.
    """
    chemin = Path(data_dir) / FICHIER_PREMIER_ACCES
    try:
        if not chemin.is_file():
            return
        if f"Utilisateur  : {username}\n" not in chemin.read_text(encoding="utf-8"):
            return
        chemin.unlink()
        log.info("Mot de passe changé : %s retiré", chemin)
    except OSError:      # fichier verrouillé ou droits changés : ne doit pas faire échouer le changement
        log.warning("%s n'a pas pu être retiré — retirez-le à la main", chemin)
