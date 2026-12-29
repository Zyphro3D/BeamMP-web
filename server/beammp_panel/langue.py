"""Langue des messages du serveur : écrits en français dans le code, traduits en anglais à la sortie.

L'interface envoie la langue choisie dans `Accept-Language`. Français, ou pas d'en-tête : texte d'origine.
Toute autre langue : anglais, le même repli que `t()` côté interface.

Dans une clé, `{}` vaut n'importe quel texte et `{n}` un nombre ; la traduction les reprend dans le même ordre.
"""

from __future__ import annotations

import re
from contextvars import ContextVar
from typing import Any

_langue: ContextVar[str] = ContextVar("langue", default="fr")

# Champs d'une réponse qui portent une phrase écrite par le serveur, jamais une saisie d'utilisateur.
CHAMPS = frozenset({"error", "reason", "refusal", "aide", "fileError"})

MESSAGES: dict[str, str] = {
    # agent, mise à jour du serveur de jeu
    'Asset "{}" introuvable ou sans empreinte sha256 dans les releases': 'Asset "{}" not found in the releases, or without a sha256 checksum',
    'Aucun asset "{}" dans les releases': 'No "{}" asset in the releases',
    "Impossible de contacter GitHub pour récupérer les releases": "Could not reach GitHub to fetch the releases",
    "Mise à jour non configurée pour cette instance (BEAMMP_AGENT_ASSET manquant)": "Updates are not set up for this server (BEAMMP_AGENT_ASSET missing)",
    "Mise à jour non configurée pour cette instance": "Updates are not set up for this server",
    "Mise à jour non configurée pour cette instance — voir BEAMMP_AGENT_ASSET dans .env": "Updates are not set up for this server — see BEAMMP_AGENT_ASSET in .env",
    "Redémarrage non configuré pour cette instance (BEAMMP_AGENT_URL/TOKEN/SERVICE)": "Restart is not set up for this server (BEAMMP_AGENT_URL/TOKEN/SERVICE)",
    "beammp-agent non configuré pour cette instance — voir BEAMMP_AGENT_URL/TOKEN/SERVICE dans .env": "beammp-agent is not set up for this server — see BEAMMP_AGENT_URL/TOKEN/SERVICE in .env",
    "Version {} introuvable ou sans binaire {} avec empreinte sha256": "Version {} not found, or without a {} binary with a sha256 checksum",
    "Version {} introuvable (ou sans binaire {})": "Version {} not found (or without a {} binary)",
    "Vérification impossible": "Check failed",
    "beammp-agent injoignable": "beammp-agent unreachable",
    "Redémarrage impossible": "Restart failed",
    "Canal inconnu (stable, prerelease ou pinned)": "Unknown channel (stable, prerelease or pinned)",
    "Version introuvable parmi les releases installables": "Version not found among the installable releases",
    # sauvegardes
    "archive abîmée": "damaged archive",
    "introuvable": "not found",
    "la base du panneau manque dans l'archive": "the panel database is missing from the archive",
    "tables absentes : {}": "missing tables: {}",
    "Archive introuvable": "Archive not found",
    "Nom d'archive invalide": "Invalid archive name",
    "Archive inutilisable : {}": "Unusable archive: {}",
    "Restauration impossible : {}": "Restore failed: {}",
    # Discord
    "Adresse de webhook invalide": "Invalid webhook address",
    "Adresse de webhook invalide ({}) : elle doit commencer par https://discord.com/api/webhooks/": "Invalid webhook address ({}): it must start with https://discord.com/api/webhooks/",
    "Discord a répondu HTTP {}": "Discord answered HTTP {}",
    "Discord injoignable : {}": "Discord unreachable: {}",
    "Texte trop long ({}) : {} caractères au plus": "Text too long ({}): {} characters at most",
    "Webhook refusé par Discord (supprimé ou mal copié ?)": "Webhook refused by Discord (deleted or badly copied?)",
    "webhooks et templates doivent être des objets": "webhooks and templates must be objects",
    "Langue des messages inconnue : {}": "Unknown message language: {}",
    # BeamNG.Earth
    'Attendu : {"enabled": true|false, "procs": 1|2}': 'Expected: {"enabled": true|false, "procs": 1|2}',
    "Les réglages doivent être un objet JSON": "Settings must be a JSON object",
    "Réglage inconnu : {}": "Unknown setting: {}",
    "enabled doit être true ou false": "enabled must be true or false",
    "true ou false": "true or false",
    '"real" ou une heure "HH:MM"': '"real" or a time "HH:MM"',
    "un nombre de {n} à {n}": "a number from {n} to {n}",
    "un entier de {n} à {n}": "a whole number from {n} to {n}",
    "index illisible": "unreadable index",
    "index sans items": "index without items",
    "index trop gros": "index too large",
    "pas un pack BeamNG.Earth (en-tête BNGEBAKE1 absent)": "not a BeamNG.Earth pack (BNGEBAKE1 header missing)",
    "procs doit être un entier de 1 à {}": "procs must be a whole number from 1 to {}",
    "settings.json n'est pas du JSON valide : le plugin utilise les valeurs de main.lua": "settings.json is not valid JSON: the plugin uses the values from main.lua",
    "settings.json n'est pas un objet JSON : le plugin utilise les valeurs de main.lua": "settings.json is not a JSON object: the plugin uses the values from main.lua",
    "{} doit être {}": "{} must be {}",
    "Aucune release installable": "No installable release",
    "Aucune version précédente à remettre": "No previous version to go back to",
    "Empreinte sha256 différente de celle de la release : rien n'est installé": "The sha256 checksum differs from the release: nothing was installed",
    "Fichier de release trop gros": "Release file too large",
    "GitHub : HTTP {}": "GitHub: HTTP {}",
    "GitHub injoignable : {}": "GitHub unreachable: {}",
    "La release {} n'a pas de {} avec empreinte": "Release {} has no {} with a checksum",
    "Release refusée : {}": "Release refused: {}",
    "Téléchargement : HTTP {}": "Download: HTTP {}",
    "Une mise à jour est déjà en cours": "An update is already running",
    "fichier téléchargé illisible (pas un zip)": "unreadable download (not a zip)",
    "le mod du zip est en version {}, pas {}": "the mod in the zip is version {}, not {}",
    "le plugin du zip n'est pas celui de BeamNG.Earth": "the plugin in the zip is not the BeamNG.Earth one",
    "le zip ne contient pas le mod et le plugin attendus": "the zip does not contain the expected mod and plugin",
    "Ce fichier n'est pas un pack BeamNG.Earth (en-tête BNGEBAKE1 absent)": "This file is not a BeamNG.Earth pack (BNGEBAKE1 header missing)",
    "Pack introuvable": "Pack not found",
    "Pack refusé : {}": "Pack refused: {}",
    "Plugin BeamNG.Earth absent de Resources/Server": "BeamNG.Earth plugin missing from Resources/Server",
    "Tuile indisponible": "Tile unavailable",
    "Tuile invalide": "Invalid tile",
    "Un pack se termine par .bnge (lettres, chiffres, espaces, . _ - seulement)": "A pack name ends with .bnge (letters, digits, spaces, . _ - only)",
    "Un pack {} existe déjà : supprimez-le d'abord": "A pack named {} already exists: delete it first",
    # cartes, mods, bibliothèque
    "Identifiant de carte invalide": "Invalid map ID",
    "Identifiant de carte invalide : {}": "Invalid map ID: {}",
    '"{}" est déjà dans la bibliothèque : ajoute-le depuis la bibliothèque': '"{}" is already in the library: add it from the library',
    '"{}" est déjà sur ce serveur': '"{}" is already on this server',
    "Absent de l'archive": "Not in the archive",
    "Absent de la bibliothèque": "Not in the library",
    "Aucun journal pour ce serveur": "No log for this server",
    "Aucun niveau (dossier levels/) trouvé dans le zip de cette carte": "No level (levels/ folder) found in this map's zip",
    "AuthKey : super-admin seulement": "AuthKey: super-admin only",
    "BeamNG.Earth ne se supprime pas d'ici : active une autre carte pour le ranger": "BeamNG.Earth cannot be deleted from here: activate another map to put it away",
    "Bibliothèque de mods indisponible : les serveurs ne tournent pas dans le conteneur « jeu »": "Mod library unavailable: the servers do not run in the game container",
    "Cette carte contient plusieurs niveaux : choisis celui à charger.": "This map contains several levels: choose the one to load.",
    "Clé de configuration non autorisée : {}": "Configuration key not allowed: {}",
    "Encore utilisé par un serveur : retire-le d'abord de chaque serveur": "Still used by a server: remove it from every server first",
    "Fichier image invalide": "Invalid image file",
    "Fichier invalide : le contenu ne correspond pas à une archive ZIP/PAK valide": "Invalid file: the content is not a valid ZIP/PAK archive",
    "Fichier trop gros (maximum {} Mo)": "File too large (maximum {} MB)",
    "Formulaire multipart invalide": "Invalid multipart form",
    "Image trop grosse": "Image too large",
    "La carte « {} » est déjà dans la liste": 'The map "{}" is already in the list',
    "Le niveau « {} » n'est pas dans le zip de cette carte": 'The level "{}" is not in this map\'s zip',
    "Niveau invalide": "Invalid level",
    "Nom de fichier invalide": "Invalid file name",
    "Réglage décidé ailleurs dans le panneau : {}": "This setting is managed elsewhere in the panel: {}",
    "Seuls les fichiers .zip et .pak sont autorisés": "Only .zip and .pak files are allowed",
    'Un mod avec le fichier "{}" existe déjà': 'A mod with the file "{}" already exists',
    "Un zip du même nom est déjà dans la bibliothèque": "A zip with the same name is already in the library",
    "Une carte livrée avec le jeu reste officielle : supprime-la de la liste si elle ne sert plus": "A map shipped with the game stays official: delete it from the list if you no longer need it",
    "filename requis": "filename is required",
    "map_id invalide (lettres, chiffres, . _ - seulement)": "Invalid map_id (letters, digits, . _ - only)",
    "mod_id invalide": "Invalid mod_id",
    'Une config nommée "{}" existe déjà': 'A config named "{}" already exists',
    # administration
    "Ce fichier n'est pas un lien : il s'importe (import_orphan_file), il ne se supprime pas": "This file is not a link: it can be imported (import_orphan_file), not deleted",
    "Cette variable ne se change pas depuis le panneau": "This variable cannot be changed from the panel",
    "Image encore utilisée par un mod": "Image still used by a mod",
    "Impossible de retirer le dernier SuperAdmin": "The last SuperAdmin cannot be removed",
    "Joueur inconnu de ce serveur": "This server does not know this player",
    'Le nom d\'utilisateur "{}" est déjà pris': 'The username "{}" is already taken',
    "Nom d'utilisateur invalide": "Invalid username",
    "Note invalide (2000 caractères au plus)": "Invalid note (2000 characters at most)",
    "Valeur attendue : texte de 500 caractères au plus": "Expected value: text of 500 characters at most",
    "Valeur attendue : true ou false": "Expected value: true or false",
    "{} : archive illisible, laissée en place ({})": "{}: unreadable archive, left in place ({})",
    # cohérence base / fichiers
    "bibliothèque": "library",
    '"{}" est actif en BDD mais le fichier est dans {}/': '"{}" is active in the database but its file is in {}/',
    '"{}" est inactif en BDD mais le fichier est dans Client/': '"{}" is inactive in the database but its file is in Client/',
    '"{}" ({}) introuvable ni dans Client/ ni dans {}/': '"{}" ({}) found neither in Client/ nor in {}/',
    'Image de "{}" référencée en BDD ({}) mais fichier absent': 'Image of "{}" listed in the database ({}) but the file is missing',
    "{n} cartes marquées actives simultanément ({}) — une seule devrait l'être": "{n} maps marked active at the same time ({}) — only one should be",
    "Lien cassé dans Client/ : {} (le zip n'existe plus ; BeamMP-Server ne démarre pas tant qu'il reste)": "Broken link in Client/: {} (the zip no longer exists; BeamMP-Server will not start while it remains)",
    "Fichier orphelin dans {}/ : {} (non référencé en BDD ; Corriger l'importe, il n'est jamais supprimé)": "Orphan file in {}/: {} (not in the database; Fix imports it, it is never deleted)",
    "Image orpheline : {} (non référencée en BDD)": "Orphan image: {} (not in the database)",
    # première configuration, connexion
    "BeamMP-Server introuvable dans {}": "BeamMP-Server not found in {}",
    "Identifiant requis et mot de passe de 8 caractères minimum": "Username required, and a password of at least 8 characters",
    "Indiquez le chemin complet du dossier du serveur BeamMP": "Enter the full path of the BeamMP server folder",
    "La clé d'authentification BeamMP est obligatoire : sans elle, le serveur ne démarre pas": "The BeamMP authentication key is required: the server does not start without it",
    "La configuration initiale se fait depuis le PC où le panel est installé": "The first setup is done from the PC where the panel is installed",
    "Le dossier du serveur doit être sur un disque de ce PC, pas un partage réseau": "The server folder must be on a disk of this PC, not on a network share",
    "Le panel est déjà configuré": "The panel is already set up",
    "Le serveur de cette instance n'est pas géré par le panel": "This server is not managed by the panel",
    "Mise à jour impossible : {}": "Update failed: {}",
    "Ouvrez le panel par http://127.0.0.1 ou http://localhost": "Open the panel at http://127.0.0.1 or http://localhost",
    "Requête refusée : elle vient d'un autre site": "Request refused: it comes from another site",
    "Téléchargement de BeamMP-Server impossible : {}": "Could not download BeamMP-Server: {}",
    "Identifiants invalides": "Wrong username or password",
    "Mot de passe actuel incorrect": "Current password is incorrect",
    "Trop de requêtes, réessayez dans {} s": "Too many requests, try again in {} s",
    # console en jeu
    "Blocage introuvable": "Ban not found",
    "Ce blocage existe déjà": "This ban already exists",
    "Identifiant invalide": "Invalid ID",
    "Le greffon ZyphroConsole n'est pas posé sur ce serveur": "The ZyphroConsole plugin is not installed on this server",
    "Le greffon ne répond pas : le serveur est-il démarré depuis que le greffon a été posé ?": "The plugin does not answer: has the server been started since the plugin was installed?",
    "action inconnue : {}": "unknown action: {}",
    "depuis doit être un nombre": "depuis must be a number",
    "id doit être un nombre": "id must be a number",
    "jusqu_a doit être une date ISO (2026-12-25T20:00:00)": "jusqu_a must be an ISO date (2026-12-25T20:00:00)",
    "{} dépasse {} caractères": "{} is longer than {} characters",
    "{} est obligatoire": "{} is required",
    # serveurs du panel, conteneur « jeu », superviseur
    "Archivage impossible : {}": "Archiving failed: {}",
    "Arrêt du serveur impossible, rien n'est archivé : {}": "The server could not be stopped, nothing was archived: {}",
    "Ce serveur vient de l'installation : il ne se retire pas depuis le panel": "This server comes from the installation: it cannot be removed from the panel",
    "Le serveur tourne déjà dans le conteneur « jeu »": "The server already runs in the game container",
    "Corps JSON attendu": "JSON body expected",
    "Empreinte sha256 attendue": "sha256 checksum expected",
    "Identifiant de serveur invalide": "Invalid server ID",
    "Jeton refusé": "Token refused",
    "Le serveur de l'installation ne se retire pas": "The server from the installation cannot be removed",
    "Serveur {} inconnu : pas de ServerConfig.toml dans son dossier": "Unknown server {}: no ServerConfig.toml in its folder",
    "Clé AuthKey invalide (lettres, chiffres et tirets, à créer sur accounts.beammp.com/app/keymaster)": "Invalid AuthKey (letters, digits and dashes, created at accounts.beammp.com/app/keymaster)",
    "Cette clé AuthKey sert déjà à un autre serveur : BeamMP n'affiche qu'un serveur par clé": "This AuthKey is already used by another server: BeamMP lists one server per key",
    "{} attend un nombre entier positif": "{} must be a whole number, zero or more",
    "ServerConfig.toml introuvable ou vide : la carte ne peut pas être activée": "ServerConfig.toml is missing or empty: the map cannot be activated",
    "Le fichier de cette carte est introuvable : {}": "The file of this map is missing: {}",
    "Le dossier {} existe déjà": "The folder {} already exists",
    "Le port doit être compris entre 1024 et 65535": "The port must be between 1024 and 65535",
    "Le port {} est déjà utilisé par un autre serveur": "Port {} is already used by another server",
    "Mettez d'abord le panel à jour : l'ajout de serveurs demande le conteneur « jeu ».": "Update the panel first: adding servers needs the game container.",
    "Nom obligatoire, {} caractères au plus": "Name required, {} characters at most",
    "Port invalide": "Invalid port",
    "Seuls les serveurs ajoutés depuis le panel peuvent être supprimés ici": "Only servers added from the panel can be deleted here",
    "Adresse de téléchargement inattendue": "Unexpected download address",
    "Asset {} introuvable dans la dernière release BeamMP-Server": "Asset {} not found in the latest BeamMP-Server release",
    "BeamMP-Server introuvable : {}": "BeamMP-Server not found: {}",
    "BeamMP-Server s'est arrêté {} fois en {} min (code {}) : relance automatique suspendue. Voir les journaux.": "BeamMP-Server stopped {} times in {} min (code {}): automatic restart suspended. See the logs.",
    "Conteneur « jeu » : HTTP {}": "Game container: HTTP {}",
    "Conteneur « jeu » injoignable : {}": "Game container unreachable: {}",
    "Empreinte sha256 différente : téléchargement corrompu, rien n'est remplacé": "sha256 checksum mismatch: corrupted download, nothing was replaced",
    "Fichier trop gros": "File too large",
    "Le nouveau BeamMP-Server ne démarre pas : l'ancien a été remis en place": "The new BeamMP-Server does not start: the previous one was put back",
    "ServerConfig.toml introuvable dans {}": "ServerConfig.toml not found in {}",
    "Une mise à jour de BeamMP-Server est déjà en cours": "A BeamMP-Server update is already running",
    # mise à jour du panel
    "La version {} n'a pas démarré sur ce PC : elle est ignorée": "Version {} did not start on this PC: it is skipped",
    "Aucune version publiée pour la mise à jour automatique pour l'instant": "No version published for automatic updates yet",
    "Serveur de mises à jour : HTTP {}": "Update server: HTTP {}",
    "adresse du paquet inattendue": "unexpected package address",
    "adresse non sécurisée : {}": "insecure address: {}",
    "aucune mise à jour à installer": "no update to install",
    "bascule possible seulement pour une installation faite par install.sh": "the switch is only possible for an installation made by install.sh",
    "cette version demande de retélécharger l'appli complète": "this version requires downloading the full app again",
    "cette version ne publie pas de paquet Docker": "this version has no Docker package",
    "chemin refusé dans le paquet : {}": "path refused in the package: {}",
    "clé de signature absente : mises à jour désactivées": "signing key missing: updates are disabled",
    "empreinte du paquet différente : téléchargement refusé": "package checksum mismatch: download refused",
    "fichier trop volumineux": "file too large",
    "manifeste d'une autre application": "manifest of another application",
    "paquet de code incomplet": "incomplete code package",
    "signature du manifeste invalide": "invalid manifest signature",
    "une demande est déjà en attente": "a request is already pending",
    "version invalide : {}": "invalid version: {}",
    # requêtes
    "Content-Type application/json attendu": "Content-Type application/json expected",
    "Corps JSON invalide": "Invalid JSON body",
    "Corps de requête trop volumineux": "Request body too large",
    "Un objet JSON est attendu": "A JSON object is expected",
    "body/{} invalide ({} à {} caractères)": "invalid body/{} ({} to {} characters)",
    "{} doit être un entier": "{} must be a whole number",
    # écran « Installation »
    "Port d'écoute du panneau": "Port the panel listens on",
    "Adresse d'écoute du panneau": "Address the panel listens on",
    "Origine autorisée à appeler l'API": "Origin allowed to call the API",
    "Cookie de session réservé au HTTPS": "Session cookie sent over HTTPS only",
    "Proxy de confiance pour l'adresse du visiteur": "Proxy trusted for the visitor's address",
    "Secret qui signe les sessions": "Secret that signs the sessions",
    "Phrase affichée sur la page publique": "Sentence shown on the public page",
    "Lien Ko-fi de la page publique": "Ko-fi link on the public page",
    "Dossier des données du panneau": "Panel data folder",
    "Fichier de la base": "Database file",
    "Dossier des images de mods et de cartes": "Folder for mod and map images",
    "Bibliothèque de mods commune aux serveurs": "Mod library shared by the servers",
    "ServerConfig.toml du serveur hérité du fichier d'installation": "ServerConfig.toml of the server from the installation file",
    "Dossier Resources du serveur": "Server Resources folder",
    "Journal du serveur de jeu": "Game server log",
    "Exécutable du serveur de jeu": "Game server executable",
    "Adresse du serveur de jeu": "Game server address",
    "Port du serveur de jeu": "Game server port",
    "Hôte de l'API du serveur de jeu": "Game server API host",
    "Port de l'API du serveur de jeu": "Game server API port",
    "Hôte interrogé pour l'état public": "Host queried for the public status",
    "Nom du serveur hérité du fichier d'installation": "Name of the server from the installation file",
    "Liste des serveurs déclarés dans le fichier d'installation": "List of the servers declared in the installation file",
    "Adresse de l'agent qui redémarre le serveur": "Address of the agent that restarts the server",
    "Jeton de l'agent": "Agent token",
    "Service système redémarré par l'agent": "System service restarted by the agent",
    "Paquet installé par l'agent": "Package installed by the agent",
    "Adresse du lanceur local": "Local runner address",
    "Jeton du lanceur local": "Local runner token",
    "Paquet installé par le lanceur": "Package installed by the runner",
    "Webhook général": "General webhook",
    "Webhook du salon serveur": "Server channel webhook",
    "Webhook du salon joueurs": "Players channel webhook",
    "Webhook du salon mods et cartes": "Mods and maps channel webhook",
    "Lien d'invitation Discord": "Discord invite link",
    "Annoncer les arrivées de joueurs": "Announce players joining",
    "Annoncer les départs de joueurs": "Announce players leaving",
    "Annoncer les mods envoyés": "Announce uploaded mods",
    "Annoncer les changements de carte": "Announce map changes",
    "Annoncer les redémarrages": "Announce restarts",
}

# Messages publiés sur Discord : leur langue est un réglage (discord.py), pas celle de la personne connectée.
DISCORD: dict[str, str] = {
    "🔄 Redémarré par un admin": "🔄 Restarted by an admin",
    "💥 Plantage, relance automatique": "💥 Crash, restarting automatically",
    "✅ Relancé après plantage": "✅ Back online after a crash",
    "🛑 Relance automatique suspendue": "🛑 Automatic restart suspended",
    "🟢 **{player}** rejoint le serveur": "🟢 **{player}** joined the server",
    "🔴 **{player}** repart après **{duration}**": "🔴 **{player}** left after **{duration}**",
    "📦 **{name}** ajouté · {type} · {size}": "📦 **{name}** added · {type} · {size}",
    "🗺️ Prochaine carte : **{map}**": "🗺️ Next map: **{map}**",
    "🎛️ Config **{preset}** appliquée": "🎛️ Config **{preset}** applied",
    "✅ Message d'essai : ce salon recevra les notifications du panel.": "✅ Test message: this channel will receive the panel notifications.",
    "plus personne en ligne": "nobody online",
    "1 joueur en ligne": "1 player online",
    "{n} joueurs en ligne": "{n} players online",
    "aucun joueur connecté": "no player connected",
    "1 joueur était connecté": "1 player was connected",
    "{n} joueurs étaient connectés": "{n} players were connected",
    "session très courte : un souci pour te connecter ? Demande au support admin": "very short session: trouble connecting? Ask the admins for help",
    "version inconnue": "unknown version",
    "pensez à mettre à jour le launcher si le jeu le demande": "update the launcher if the game asks for it",
    "code de sortie {}": "exit code {}",
    "de nouveau en ligne en **{n} s**": "back online in **{n} s**",
    "1er plantage en {n} min": "first crash in {n} min",
    "{n}ᵉ plantage en {n} min": "crash no. {n} in {n} min",
    "{n} plantages en {n} min": "{n} crashes in {n} min",
    "{n} plantages en {n} min (code {})": "{n} crashes in {n} min (code {})",
    "à relancer depuis le panel, onglet Configuration": "restart it from the panel, Configuration tab",
    "véhicule": "vehicle",
    "carte": "map",
    "{n} Mo": "{n} MB",
    "{n} Ko": "{n} KB",
    "actif dès le prochain redémarrage": "active from the next restart",
    "désactivé pour l'instant": "disabled for now",
    "appliquée au prochain redémarrage du serveur": "applied at the next server restart",
    "serveur redémarré": "server restarted",
    "{n} mod actif": "{n} active mod",
    "{n} mods actifs": "{n} active mods",
    "🥚 première connexion !": "🥚 first connection!",
    "🥉 Niveau Bronze {}": "🥉 Bronze level {}",
    "🥈 Niveau Argent {}": "🥈 Silver level {}",
    "🥇 Niveau Or avec {} connexions": "🥇 Gold level with {} connections",
    "💎 Niveau Platine ! {n} connexions, c'est du sérieux !": "💎 Platinum level! {n} connections, that's serious!",
    "{n}e connexion": "connection no. {n}",
}


def _compile(catalogue: dict[str, str]) -> list[tuple[re.Pattern[str], str]]:
    """Gabarits à variables, du plus précis (le plus de texte fixe) au plus vague."""
    motifs = []
    for fr in sorted((k for k in catalogue if re.search(r"\{n?\}", k)), key=lambda k: -len(re.sub(r"\{n?\}", "", k))):
        source = re.escape(fr).replace(r"\{n\}", r"(\d+)").replace(r"\{\}", "(.+?)")
        motifs.append((re.compile(source, re.S), catalogue[fr]))
    return motifs


_MOTIFS = {id(c): _compile(c) for c in (MESSAGES, DISCORD)}


def en_anglais(texte: str, catalogue: dict[str, str] = MESSAGES) -> str:
    """La traduction, ou le texte tel quel s'il n'est pas au catalogue (déjà en anglais, erreur du système)."""
    if texte in catalogue:
        return catalogue[texte]
    for motif, en in _MOTIFS[id(catalogue)]:
        if m := motif.fullmatch(texte):
            # Une variable peut être elle-même un message (« Mise à jour impossible : fichier trop volumineux »).
            valeurs = iter([en_anglais(v, catalogue) for v in m.groups()])
            return re.sub(r"\{n?\}", lambda _: next(valeurs), en)
    return texte


def traduire(texte: str) -> str:
    """Le message dans la langue de la requête en cours."""
    return texte if _langue.get() == "fr" else en_anglais(texte)


def traduire_reponse(donnees: Any) -> Any:
    """Traduit les champs de CHAMPS d'une réponse ; tout le reste (saisies, noms, valeurs) est rendu tel quel."""
    if _langue.get() == "fr":
        return donnees
    if isinstance(donnees, dict):
        return {k: en_anglais(v) if k in CHAMPS and isinstance(v, str) else traduire_reponse(v)
                for k, v in donnees.items()}
    if isinstance(donnees, (list, tuple)):
        return [traduire_reponse(v) for v in donnees]
    return donnees


class LangueMiddleware:
    """Retient la langue demandée le temps de la requête (ASGI pur, comme HeadersMiddleware)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            demande = dict(scope["headers"]).get(b"accept-language", b"fr").decode("latin-1")
            _langue.set("fr" if demande.strip().lower().startswith(("fr", "*")) else "en")
        await self.app(scope, receive, send)
