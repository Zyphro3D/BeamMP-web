"""Les réglages du fichier d'installation, montrés en lecture dans le panneau.

Refonte 12/2026 (P3) : 56 variables d'installation, dont 20 n'avaient aucun écran — on ne pouvait
ni les voir ni savoir qu'elles existaient. Elles sont désormais affichées.

12/2026, suite : cinq d'entre elles se changent aussi **depuis cet écran** — celles que le panneau
range dans sa base (reglages_panneau.py). Les autres restent en lecture : les changer demande de
toucher au fichier d'installation et de relancer, et un champ qui ne tiendrait pas sa promesse
vaudrait moins que pas de champ du tout.

Règle de sécurité : **aucune valeur secrète ne sort d'ici**. Pour une clé secrète (jeton, secret,
mot de passe, webhook), on ne renvoie que « défini » ou « non défini », jamais la valeur, pas même
tronquée — un extrait suffirait parfois à la deviner, et la page part dans le navigateur.
"""

from __future__ import annotations

import os
import re

from . import reglages_panneau

# Un nom qui contient un de ces mots ne sort jamais en clair.
SECRET_RE = re.compile(r"(SECRET|TOKEN|PASSWORD|WEBHOOK|AUTHKEY|KEY)", re.IGNORECASE)

# groupe, clé, phrase d'aide. L'ordre est celui de l'écran.
VARIABLES: list[tuple[str, str, str]] = [
    ("panneau", "PORT", "Port d'écoute du panneau"),
    ("panneau", "HOST", "Adresse d'écoute du panneau"),
    ("panneau", "ALLOWED_ORIGIN", "Origine autorisée à appeler l'API"),
    ("panneau", "COOKIE_SECURE", "Cookie de session réservé au HTTPS"),
    ("panneau", "TRUST_PROXY", "Proxy de confiance pour l'adresse du visiteur"),
    ("panneau", "JWT_SECRET", "Secret qui signe les sessions"),
    ("panneau", "SERVER_DESCRIPTION", "Phrase affichée sur la page publique"),
    ("panneau", "KOFI_URL", "Lien Ko-fi de la page publique"),
    ("fichiers", "DATA_DIR", "Dossier des données du panneau"),
    ("fichiers", "DB_PATH", "Fichier de la base"),
    ("fichiers", "IMAGES_PATH", "Dossier des images de mods et de cartes"),
    ("fichiers", "BEAMMP_LIBRARY_PATH", "Bibliothèque de mods commune aux serveurs"),
    ("serveur", "BEAMMP_CONFIG_PATH", "ServerConfig.toml du serveur hérité du fichier d'installation"),
    ("serveur", "BEAMMP_RESOURCES_PATH", "Dossier Resources du serveur"),
    ("serveur", "BEAMMP_LOG_PATH", "Journal du serveur de jeu"),
    ("serveur", "BEAMMP_SERVER_EXE", "Exécutable du serveur de jeu"),
    ("serveur", "BEAMMP_SERVER_IP", "Adresse du serveur de jeu"),
    ("serveur", "BEAMMP_SERVER_PORT", "Port du serveur de jeu"),
    ("serveur", "BEAMMP_API_HOST", "Hôte de l'API du serveur de jeu"),
    ("serveur", "BEAMMP_API_PORT", "Port de l'API du serveur de jeu"),
    ("serveur", "BEAMMP_INFO_HOST", "Hôte interrogé pour l'état public"),
    ("serveur", "INSTANCE_NAME", "Nom du serveur hérité du fichier d'installation"),
    ("serveur", "INSTANCES", "Liste des serveurs déclarés dans le fichier d'installation"),
    ("agent", "BEAMMP_AGENT_URL", "Adresse de l'agent qui redémarre le serveur"),
    ("agent", "BEAMMP_AGENT_TOKEN", "Jeton de l'agent"),
    ("agent", "BEAMMP_AGENT_SERVICE", "Service système redémarré par l'agent"),
    ("agent", "BEAMMP_AGENT_ASSET", "Paquet installé par l'agent"),
    ("agent", "BEAMMP_RUNNER_URL", "Adresse du lanceur local"),
    ("agent", "BEAMMP_RUNNER_TOKEN", "Jeton du lanceur local"),
    ("agent", "BEAMMP_RUNNER_ASSET", "Paquet installé par le lanceur"),
    ("discord", "DISCORD_WEBHOOK_URL", "Webhook général"),
    ("discord", "DISCORD_WEBHOOK_RESTART", "Webhook du salon serveur"),
    ("discord", "DISCORD_WEBHOOK_PLAYERS", "Webhook du salon joueurs"),
    ("discord", "DISCORD_WEBHOOK_MODS", "Webhook du salon mods et cartes"),
    ("discord", "DISCORD_SERVER_URL", "Lien d'invitation Discord"),
    ("discord", "DISCORD_NOTIFY_JOIN", "Annoncer les arrivées de joueurs"),
    ("discord", "DISCORD_NOTIFY_LEAVE", "Annoncer les départs de joueurs"),
    ("discord", "DISCORD_NOTIFY_MOD_UPLOAD", "Annoncer les mods envoyés"),
    ("discord", "DISCORD_NOTIFY_MAP_CHANGE", "Annoncer les changements de carte"),
    ("discord", "DISCORD_NOTIFY_RESTART", "Annoncer les redémarrages"),
]


def est_secret(cle: str) -> bool:
    return bool(SECRET_RE.search(cle))


def cle_reglage(cle: str) -> str | None:
    """La clé de reglages_panneau qui correspond à cette variable, si elle est modifiable ici."""
    bas = cle.lower()
    return bas if bas in reglages_panneau.CHAMPS else None


def lister() -> list[dict[str, object]]:
    """Ce que voit le super-admin : la clé, son groupe, son aide, et sa valeur SAUF si c'est un secret.

    Pour une variable modifiable, la valeur montrée est celle qui s'applique vraiment
    (la base l'emporte sur l'environnement), avec sa provenance.
    """
    effectives = reglages_panneau.valeurs_effectives()
    lignes: list[dict[str, object]] = []
    for groupe, cle, aide in VARIABLES:
        brut = os.environ.get(cle)
        secret = est_secret(cle)
        reglable = cle_reglage(cle)
        eff = effectives.get(reglable) if reglable else None
        ligne: dict[str, object] = {
            "cle": cle,
            "groupe": groupe,
            "aide": aide,
            "secret": secret,
            "defini": bool(eff["valeur"]) if eff else bool(brut),
            "valeur": "" if (secret or brut is None) else brut,
        }
        if eff:
            ligne.update(modifiable=True, valeur=eff["valeur"], genre=eff["genre"],
                         source=eff["source"], redemarrage=eff["redemarrage"])
        lignes.append(ligne)
    return lignes
