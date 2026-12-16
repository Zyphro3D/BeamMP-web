"""ZyphroConsole : le greffon Lua de modération en jeu, et l'échange de fichiers avec lui (lot 5).

Le panneau pose `Resources/Server/ZyphroConsole/main.lua` et parle avec lui par des fichiers,
comme il le fait déjà pour BeamNG.Earth (settings.json / state.json) :

    <Resources>/zyphro-console/ordres.json   le panneau écrit, le greffon exécute
    <Resources>/zyphro-console/bannis.json   le panneau écrit, le greffon applique
    <Resources>/zyphro-console/etat.json     le greffon écrit, le panneau lit
    <Resources>/zyphro-console/chat.json     le greffon écrit, le panneau lit

Les fichiers d'échange sont hors de `Resources/Server/`, que le surveillant de rechargement de
BeamMP inspecte (todo #4836).

**Le panneau est le seul maître de la liste de blocage** : elle vit dans la table `blocages` et
elle est recopiée dans `bannis.json` à chaque changement. BeamMP n'a aucune fonction de
bannissement (vérifié dans la table MP du source 3.9.4), c'est donc le greffon qui refuse, dans
`onPlayerAuth`. Un blocage dit **quelle clé d'identifiant et quelle valeur** : les clés
(`beammp`, `discord`…) viennent du service d'authentification de BeamMP et ne sont pas garanties
par le source du serveur, donc le panneau ne suppose aucun nom de clé — il affiche celles que le
greffon rapporte dans `etat.json`.
"""

from __future__ import annotations

import json
import os
import shutil
import time
from typing import Any

from .config import InstanceConfig
from .files import ensure_dir, read_text, write_text

PLUGIN_DIR = os.path.join("Server", "ZyphroConsole")
ECHANGE_DIR = "zyphro-console"
ORDRES_FILE = "ordres.json"
BANNIS_FILE = "bannis.json"
ETAT_FILE = "etat.json"
CHAT_FILE = "chat.json"

# Le greffon écrit son état toutes les 2 s : plus vieux, c'est que le serveur ou le greffon
# est arrêté. Même seuil que pour BeamNG.Earth.
ETAT_FRAIS_S = 15

# Un ordre que le greffon n'a pas pris au bout de ce délai ne deviendra pas utile plus tard :
# il est retiré de la file. Sans cela, un serveur rallumé une heure après rejouerait d'un coup
# les annonces et les expulsions d'une autre soirée.
ORDRE_PERIME_S = 120

# La source du greffon, livrée avec le panneau.
SOURCE_LUA = os.path.join(os.path.dirname(__file__), "greffon", "ZyphroConsole", "main.lua")

# Les actions que le greffon connaît (voir `actions` dans main.lua). Pas d'action « etat » :
# le greffon publie les joueurs à chaque tour dans etat.json, il n'y a rien à demander.
ACTIONS = ("dire", "expulser", "reglage", "bannir")


def _dossier_greffon(inst: InstanceConfig) -> str:
    return os.path.join(inst.beammp.resources_path, PLUGIN_DIR)


def _dossier_echange(inst: InstanceConfig) -> str:
    return os.path.join(inst.beammp.resources_path, ECHANGE_DIR)


def _chemin(inst: InstanceConfig, nom: str) -> str:
    return os.path.join(_dossier_echange(inst), nom)


def installe(inst: InstanceConfig) -> bool:
    return os.path.isfile(os.path.join(_dossier_greffon(inst), "main.lua"))


def version_livree() -> str:
    """La version de la source livrée avec le panneau (VERSION dans main.lua)."""
    for ligne in read_text(SOURCE_LUA).splitlines():
        if ligne.startswith("local VERSION"):
            return ligne.split("'")[1] if "'" in ligne else ""
    return ""


def version_installee(inst: InstanceConfig) -> str:
    for ligne in read_text(os.path.join(_dossier_greffon(inst), "main.lua")).splitlines():
        if ligne.startswith("local VERSION"):
            return ligne.split("'")[1] if "'" in ligne else ""
    return ""


def poser(inst: InstanceConfig) -> None:
    """Copie (ou remplace) main.lua et prépare le dossier d'échange. Le greffon n'est chargé
    qu'au redémarrage du serveur : l'appelant le dit à l'utilisateur, il ne redémarre rien ici."""
    dossier = _dossier_greffon(inst)
    ensure_dir(dossier)
    shutil.copyfile(SOURCE_LUA, os.path.join(dossier, "main.lua"))
    ensure_dir(_dossier_echange(inst))


def _charger(chemin: str) -> Any:
    texte = read_text(chemin)
    if not texte.strip():
        return None
    try:
        return json.loads(texte)
    except ValueError:
        return None


def lire_etat(inst: InstanceConfig, maintenant: float | None = None) -> dict[str, Any] | None:
    """etat.json lu et nettoyé ; None s'il est absent ou illisible.
    `frais` : écrit il y a moins de ETAT_FRAIS_S, donc le greffon tourne vraiment."""
    brut = _charger(_chemin(inst, ETAT_FILE))
    if not isinstance(brut, dict):
        return None
    maintenant = time.time() if maintenant is None else maintenant
    t = brut.get("horodatage") if isinstance(brut.get("horodatage"), (int, float)) else None
    executions = brut.get("executions")
    bannis = brut.get("bannis") if isinstance(brut.get("bannis"), dict) else {}
    return {
        "horodatage": t,
        "frais": t is not None and 0 <= maintenant - t <= ETAT_FRAIS_S,
        "version": str(brut.get("version") or ""),
        "version_serveur": str(brut.get("version_serveur") or ""),
        "marche_depuis_s": brut.get("marche_depuis_s"),
        "dernier_seq": brut.get("dernier_seq") if isinstance(brut.get("dernier_seq"), int) else 0,
        "executions": executions if isinstance(executions, list) else [],
        "nombre": brut.get("nombre") if isinstance(brut.get("nombre"), int) else None,
        "joueurs": [j for j in (brut.get("joueurs") or []) if isinstance(j, dict)],
        # Ce que le greffon a vraiment chargé : le panneau peut dire « 3 blocages en vigueur »
        # au lieu de « 3 blocages enregistrés », ce qui n'est pas la même promesse.
        "blocages_charges": bannis.get("nombre"),
        "blocages_erreur": bannis.get("erreur") or None,
    }


def lire_chat(inst: InstanceConfig, depuis: int = 0, limite: int = 200) -> dict[str, Any]:
    """Les messages dont le numéro dépasse `depuis`. Le greffon numérote et garde les 300
    derniers : un panneau resté fermé une heure ne rejoue pas la soirée entière."""
    brut = _charger(_chemin(inst, CHAT_FILE))
    if not isinstance(brut, dict):
        return {"dernier": depuis, "messages": []}
    messages = []
    for m in brut.get("messages") or []:
        if not isinstance(m, dict):
            continue
        n = m.get("n")
        if not isinstance(n, int) or n <= depuis:
            continue
        messages.append({
            "n": n,
            "id": m.get("id") if isinstance(m.get("id"), int) else None,
            "nom": str(m.get("nom") or ""),
            "texte": str(m.get("texte") or ""),
            "horodatage": m.get("horodatage") if isinstance(m.get("horodatage"), (int, float)) else None,
        })
    messages.sort(key=lambda m: m["n"])
    messages = messages[-limite:]
    dernier = brut.get("dernier")
    return {
        "dernier": dernier if isinstance(dernier, int) else (messages[-1]["n"] if messages else depuis),
        "messages": messages,
    }


def _file_actuelle(inst: InstanceConfig) -> list[dict[str, Any]]:
    brut = _charger(_chemin(inst, ORDRES_FILE))
    if not isinstance(brut, dict):
        return []
    ordres = brut.get("ordres")
    return [o for o in ordres if isinstance(o, dict)] if isinstance(ordres, list) else []


def envoyer_ordre(inst: InstanceConfig, action: str, maintenant: float | None = None,
                  **champs: Any) -> int:
    """Ajoute un ordre à la file et rend son numéro. Lève ValueError si l'action est inconnue.

    Le numéro repart de ce que le greffon dit avoir exécuté (`dernier_seq` de etat.json) : un
    greffon redémarré remet son compteur à zéro, et un numéro déjà vu serait ignoré en silence.
    """
    if action not in ACTIONS:
        raise ValueError(f"action inconnue : {action}")
    maintenant = time.time() if maintenant is None else maintenant

    etat = lire_etat(inst, maintenant)
    deja_fait = {o.get("seq") for o in (etat or {}).get("executions", []) if isinstance(o, dict)}
    file = [
        o for o in _file_actuelle(inst)
        # exécuté, ou resté en attente trop longtemps pour être encore pertinent
        if o.get("seq") not in deja_fait
        and isinstance(o.get("depose_le"), (int, float))
        and maintenant - o["depose_le"] <= ORDRE_PERIME_S
    ]

    seqs = [o["seq"] for o in file if isinstance(o.get("seq"), int)]
    seq = max(seqs + [(etat or {}).get("dernier_seq") or 0, max(deja_fait - {None}, default=0)]) + 1

    file.append({"seq": seq, "action": action, "depose_le": maintenant, **champs})
    ensure_dir(_dossier_echange(inst))
    write_text(_chemin(inst, ORDRES_FILE), json.dumps({"ordres": file}, ensure_ascii=False))
    return seq


def ecrire_bannis(inst: InstanceConfig, blocages: list[dict[str, Any]]) -> None:
    """Recopie la liste de blocage de la base vers bannis.json. Le greffon la relit toutes les
    2 s : un déblocage prend effet sans redémarrage.

    `jusqu_a` est converti en secondes depuis l'époque, la seule horloge que connaisse le
    greffon (`os.time`)."""
    liste = []
    for b in blocages:
        liste.append({
            "cle": str(b["cle"]),
            "valeur": str(b["valeur"]),
            "nom": str(b.get("nom") or ""),
            "raison": str(b.get("raison") or ""),
            "jusqu_a": b.get("jusqu_a_epoch"),
        })
    ensure_dir(_dossier_echange(inst))
    write_text(_chemin(inst, BANNIS_FILE),
               json.dumps({"version": 1, "bannis": liste}, ensure_ascii=False))
