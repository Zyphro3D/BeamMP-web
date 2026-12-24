#!/usr/bin/env bash
# Installation et mise à jour de BeamMP Panel sous Linux (Docker).
#
#   curl -fsSL https://raw.githubusercontent.com/Zyphro3D/BeamMP-web/HEAD/install.sh -o beammp-install.sh && sudo bash beammp-install.sh
#
# Relancer la même commande met le panel à jour : réglages (.env), base de données, mods et
# serveur BeamMP sont conservés. Fait tout ce qui était manuel : Docker (proposé s'il manque),
# téléchargement de la dernière release (manifeste signé Ed25519 + empreinte de l'archive),
# .env avec clé de session et mot de passe générés, BeamMP-Server (binaire officiel, empreinte
# confirmée par GitHub) et son service systemd, beammp-agent (redémarrage et mise à jour du
# serveur depuis le panel), construction et démarrage, attente que le panel réponde.
# Pose aussi l'unité de mise à jour : le bouton « Mettre à jour » du panel relance ce script
# avec --from-panel. Une mise à jour qui échoue revient à la version précédente.
#
# Une installation existante (faite à la main, avec git) est reprise telle quelle : son .env,
# ses services BeamMP et l'unité de l'agent ne sont pas modifiés ; le code de l'agent est
# remplacé par celui de la nouvelle version.
#
# Moteur de conteneurs : --docker, --podman ou --portainer. Sans l'un de ces mots, le script
# reprend le moteur de l'installation déjà en place, et sinon il pose la question.
#
# Options : --dir DOSSIER         dossier d'installation (défaut : /opt/beammp-panel)
#           --server-dir DOSSIER  dossier de BeamMP-Server (défaut : DOSSIER/beammp-server)
#           --auth-key CLÉ        clé AuthKey du serveur (https://accounts.beammp.com/app/keymaster)
#           --version vX.Y.Z      version à installer (défaut : la dernière release)
#           --base URL            autre dossier de releases (tests) ; la signature reste exigée
#           --yes                 installe Docker sans poser la question s'il manque
#           --from-panel          mise à jour demandée depuis le panel (lancé par systemd)
#           --lang fr|en          langue des messages (défaut : celle de la machine, anglais sinon)
set -euo pipefail

# Le script remplace son propre fichier pendant une mise à jour : bash lit le script au fil de
# l'exécution, on travaille donc sur une copie.
if [ -f "$0" ] && [ -z "${BEAMMP_PANEL_SELF:-}" ]; then
    self="$(mktemp)"
    cp "$0" "$self"
    BEAMMP_PANEL_SELF="$self" exec bash "$self" "$@"
fi

REPO="Zyphro3D/BeamMP-web"
DIR="/opt/beammp-panel"
SERVER_DIR=""
AUTH_KEY=""
VERSION=""
BASE=""
YES=0
FROM_PANEL=0
ENGINE_OPT=""        # --docker, --podman ou --portainer ; vide = on déduit puis on demande
ENGINE=""            # moteur retenu : docker ou podman
CTR=""               # commande du moteur
COMPOSE=""           # commande compose du moteur
PORTAINER_ONLY=0
UNIT="beammp-panel-update"
SERVER_UNIT="beammp.service"
AGENT_UNIT="beammp-agent.service"
AGENT_DIR="/opt/beammp-agent"
AGENT_PORT=4445
RUNNER_PORT=3010
GAME_PORT=30814
# Clé publique des releases (build/update_public.b64, au format PEM) : la clé privée ne quitte
# jamais la machine qui publie. server/tests/test_docker_update.py vérifie que les deux concordent.
PUBKEY_PEM="-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEAMkjI5f04gQW7TolQYoViqCxZoPI4efwjaxKFrWFNPYE=
-----END PUBLIC KEY-----"

say()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m ✓\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m !\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m ✗\033[0m %s\n' "$*" >&2; status error "$*"; exit 1; }

# Langue des messages : français si la machine est réglée en français, anglais sinon ; --lang fr|en
# l'impose. t "texte français" "english text" rend celui qui convient.
case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in fr*) LANGUE=fr ;; *) LANGUE=en ;; esac
t() { if [ "$LANGUE" = fr ]; then printf '%s' "$1"; else printf '%s' "$2"; fi; }

while [ $# -gt 0 ]; do
    case "$1" in
        --dir)        DIR="${2:?--dir $(t 'attend un dossier' 'expects a folder')}"; shift 2 ;;
        --server-dir) SERVER_DIR="${2:?--server-dir $(t 'attend un dossier' 'expects a folder')}"; shift 2 ;;
        --auth-key)   AUTH_KEY="${2:?--auth-key $(t 'attend une clé' 'expects a key')}"; shift 2 ;;
        --version)    VERSION="${2:?--version $(t 'attend vX.Y.Z' 'expects vX.Y.Z')}"; shift 2 ;;
        --base)       BASE="${2:?--base $(t 'attend une adresse' 'expects an address')}"; shift 2 ;;
        --yes|-y)     YES=1; shift ;;
        --docker)     ENGINE_OPT=docker; shift ;;
        --podman)     ENGINE_OPT=podman; shift ;;
        --portainer)  ENGINE_OPT=portainer; shift ;;
        --lang)       case "${2:-}" in fr|en) LANGUE="$2" ;; *) printf '%s\n' "--lang fr|en" >&2; exit 1 ;; esac; shift 2 ;;
        --from-panel) FROM_PANEL=1; YES=1; shift ;;
        -h|--help)    sed -n '2,26p' "${BEAMMP_PANEL_SELF:-$0}" 2>/dev/null || true; exit 0 ;;
        *) printf '%s %s\n' "$(t 'Option inconnue :' 'Unknown option:')" "$1" >&2; exit 1 ;;
    esac
done
DIR="${DIR%/}"
SERVER_DIR="${SERVER_DIR:-$DIR/beammp-server}"
case "$DIR$SERVER_DIR" in *[[:space:]]*|*[\'\"\\\$]*) echo "$(t "Dossier refusé (espace ou caractère spécial) : $DIR / $SERVER_DIR" "Folder refused (space or special character): $DIR / $SERVER_DIR")" >&2; exit 1 ;; esac

# Avancement lu par la carte « Mise à jour du panel » (mode --from-panel). Le dossier update/ est
# accessible en écriture au panel : écriture dans un fichier temporaire créé ici puis renommé
# (un lien symbolique posé à la place de status.json serait remplacé, pas suivi).
status() {
    [ "$FROM_PANEL" -eq 1 ] || return 0
    local tmp msg
    tmp="$(mktemp "$DIR/update/.status.XXXXXX")" || return 0
    msg="$(printf '%s' "${2:-}" | tr -d '"\\' | tr '\n' ' ' | cut -c1-300)"
    printf '{"phase": "%s", "message": "%s", "version": "%s", "updated_at": %s}\n' \
        "$1" "$msg" "${VERSION#v}" "$(date +%s)" > "$tmp"
    chmod 644 "$tmp"
    mv -f "$tmp" "$DIR/update/status.json"
}

[ "$(id -u)" -eq 0 ] || die "$(t "À lancer en root : sudo bash ${BASH_SOURCE[0]:-beammp-install.sh}" "Run this as root: sudo bash ${BASH_SOURCE[0]:-beammp-install.sh}")"

# Version du code en place (vide à la première installation)
installed_version() {
    # || true : sans fichier, sed échoue et « set -e -o pipefail » arrêterait le script sans message
    { sed -nE 's/^VERSION = "([^"]+)"/\1/p' "$DIR/server/beammp_panel/__init__.py" 2>/dev/null || true; } | head -1
}
# version_lt A B : A < B (X.Y.Z, suffixe -beta… plus ancien que la version finale)
version_lt() {
    python3 -I - "$1" "$2" <<'EOF'
import re, sys
def key(v):
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.]+))?", v.strip().lstrip("v"))
    if not m:
        sys.exit(2)
    pre = m.group(4)   # même ordre que updater.parse : beta.10 après beta.9
    return tuple(int(x) for x in m.groups()[:3]) + ((1,) if pre is None else (0,) + tuple(
        (0, int(x), "") if x.isdigit() else (1, 0, x) for x in pre.split(".")),)
sys.exit(0 if key(sys.argv[1]) < key(sys.argv[2]) else 1)
EOF
}

# Version X.Y.Z[-suffixe] lue dans la demande du panel (entrée standard), vide sinon
requested_version() {
    { grep -oE '"version": *"[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?"' || true; } | head -1 | sed -E 's/.*"([^"]+)"$/\1/'
}

if [ "$FROM_PANEL" -eq 1 ]; then
    exec >>"$DIR/update.log" 2>&1
    echo "──── $(date '+%F %T') mise à jour demandée depuis le panel"
    # Demande déposée par le panel : seule une version X.Y.Z[-suffixe] est lue, et la demande est
    # consommée tout de suite (l'unité ne se redéclenche pas en boucle si quelque chose échoue).
    req="$(head -c 4096 "$DIR/update/request.json" 2>/dev/null || true)"
    rm -f "$DIR/update/request.json"
    v="$(printf '%s' "$req" | requested_version)"
    [ -n "$v" ] || die "$(t "Demande de mise à jour illisible" "Unreadable update request")"
    VERSION="v$v"
    # Le panel ne peut demander qu'une version plus récente : pas de retour vers une version
    # signée mais ancienne (et peut-être vulnérable).
    current="$(installed_version)"
    # Seule exception : le bouton « Passer au conteneur jeu » relance la version installée (même
    # paquet signé, aucun retour en arrière), pour que ce script-ci fasse la bascule.
    if printf '%s' "$req" | grep -qE '"action": *"jeu"' && [ "$v" = "$current" ]; then
        echo "Passage au conteneur « jeu » demandé (version $v réinstallée)"
    else
        [ -n "$current" ] && version_lt "$current" "$v" || die "$(t "Version $v refusée : la version installée est $current" "Version $v refused: the installed version is $current")"
    fi
fi

# Question posée sur le terminal même quand le script arrive par « curl | bash » (stdin = le script)
ask_yes() {
    [ "$YES" -eq 1 ] && return 0
    [ -r /dev/tty ] || return 1
    local answer
    printf '%s %s ' "$1" "$(t '[O/n]' '[Y/n]')" > /dev/tty
    read -r answer < /dev/tty || return 1
    case "$answer" in ""|o|O|oui|y|Y|yes) return 0 ;; *) return 1 ;; esac
}

pkg_install() {
    if command -v apt-get >/dev/null; then apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "$@" >/dev/null
    elif command -v dnf >/dev/null; then dnf install -y -q "$@" >/dev/null
    else die "$(t "Installez d'abord : $*" "Install these first: $*")"; fi
}

# Docker depuis son dépôt officiel (apt ou dnf), clé de signature contrôlée par son empreinte :
# aucun script n'est téléchargé puis exécuté en root (au contraire de « curl get.docker.com | sh »).
# Empreintes publiées par Docker (docs.docker.com/engine/install/debian et /fedora).
DOCKER_FPR_APT="9DC858229FC7DD38854AE2D88D81803C0EBFCD88"
DOCKER_FPR_RPM="060A61C51B558A7F742B77AAC52FEB6B621E9F35"
DOCKER_DOC="https://docs.docker.com/engine/install/"

# $1 = URL de la clé, $2 = empreinte attendue, $3 = destination. Le fichier doit contenir
# exactement une clé principale, celle de Docker : sinon rien n'est installé.
docker_key() {
    if ! command -v gpg >/dev/null; then
        if command -v apt-get >/dev/null; then pkg_install gnupg; else pkg_install gnupg2; fi
    fi
    local k fpr
    k="$(mktemp)"
    curl -fsSL --connect-timeout 20 --max-time 120 --max-filesize 65536 "$1" -o "$k" || { rm -f "$k"; die "$(t "Clé de Docker introuvable : $1" "Docker key not found: $1")"; }
    fpr="$(gpg --show-keys --with-colons "$k" 2>/dev/null | awk -F: '/^pub/{p=1; next} p && /^fpr/{print $10; p=0}' || true)"
    [ "$fpr" = "$2" ] || { rm -f "$k"; die "$(t "Clé de Docker inattendue (empreinte ${fpr:-illisible}) : installation arrêtée." "Unexpected Docker key (fingerprint ${fpr:-unreadable}): installation stopped.")"; }
    install -m 0644 "$k" "$3"
    rm -f "$k"
}

install_docker() {
    [ -r /etc/os-release ] || die "$(t "Système non reconnu : installez Docker ($DOCKER_DOC) puis relancez ce script." "Unrecognised system: install Docker ($DOCKER_DOC), then run this script again.")"
    # Lu dans un sous-shell : os-release définit aussi VERSION, qui est la version du panel ici
    local os codename ID ID_LIKE VERSION_CODENAME UBUNTU_CODENAME
    ID="$(. /etc/os-release && printf '%s' "${ID:-}")"
    ID_LIKE="$(. /etc/os-release && printf '%s' "${ID_LIKE:-}")"
    VERSION_CODENAME="$(. /etc/os-release && printf '%s' "${VERSION_CODENAME:-}")"
    UBUNTU_CODENAME="$(. /etc/os-release && printf '%s' "${UBUNTU_CODENAME:-}")"
    say "$(t "Installation de Docker depuis download.docker.com" "Installing Docker from download.docker.com")"
    if command -v apt-get >/dev/null; then
        case "$ID $ID_LIKE" in
            *ubuntu*) os=ubuntu; codename="${UBUNTU_CODENAME:-$VERSION_CODENAME}" ;;
            *debian*|*raspbian*) os=debian; codename="$VERSION_CODENAME" ;;
            *) die "$(t "Distribution $ID non prise en charge ici : installez Docker ($DOCKER_DOC) puis relancez ce script." "Distribution $ID is not handled here: install Docker ($DOCKER_DOC), then run this script again.")" ;;
        esac
        [ -n "$codename" ] || die "$(t "Version de $ID inconnue : installez Docker ($DOCKER_DOC) puis relancez ce script." "Unknown $ID version: install Docker ($DOCKER_DOC), then run this script again.")"
        install -m 0755 -d /etc/apt/keyrings
        docker_key "https://download.docker.com/linux/$os/gpg" "$DOCKER_FPR_APT" /etc/apt/keyrings/docker.asc
        printf 'deb [arch=%s signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/%s %s stable\n' \
            "$(dpkg --print-architecture)" "$os" "$codename" > /etc/apt/sources.list.d/docker.list
    elif command -v dnf >/dev/null; then
        case "$ID $ID_LIKE" in
            fedora*) os=fedora ;;
            rhel*) os=rhel ;;
            *rhel*|*centos*|*fedora*) os=centos ;;
            *) die "$(t "Distribution $ID non prise en charge ici : installez Docker ($DOCKER_DOC) puis relancez ce script." "Distribution $ID is not handled here: install Docker ($DOCKER_DOC), then run this script again.")" ;;
        esac
        install -m 0755 -d /etc/pki/rpm-gpg
        docker_key "https://download.docker.com/linux/$os/gpg" "$DOCKER_FPR_RPM" /etc/pki/rpm-gpg/docker-ce.gpg
        cat > /etc/yum.repos.d/docker-ce.repo <<EOF
[docker-ce-stable]
name=Docker CE Stable - \$basearch
baseurl=https://download.docker.com/linux/$os/\$releasever/\$basearch/stable
enabled=1
gpgcheck=1
gpgkey=file:///etc/pki/rpm-gpg/docker-ce.gpg
EOF
    else
        die "$(t "Ni apt ni dnf : installez Docker ($DOCKER_DOC) puis relancez ce script." "Neither apt nor dnf: install Docker ($DOCKER_DOC), then run this script again.")"
    fi
    pkg_install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
}

# ── 1. Prérequis ─────────────────────────────────────────────────────────────
for tool in curl unzip openssl python3; do
    command -v "$tool" >/dev/null || { say "$(t "Installation de $tool" "Installing $tool")"; pkg_install "$tool"; }
done
command -v systemctl >/dev/null && [ -d /run/systemd/system ] || die "$(t "systemd est nécessaire (services BeamMP-Server, agent, mise à jour)." "systemd is required (BeamMP-Server services, agent, updates).")"

# Le bouton « Mettre à jour » du panel relance ce script avec --from-panel : il attend une pile
# déployée à la fin, et la page d'avancement lirait un « done » trompeur si on s'était arrêté avant
# de démarrer quoi que ce soit.
[ "$FROM_PANEL" -eq 1 ] && [ "$ENGINE_OPT" = portainer ] && \
    die "$(t "--portainer ne va pas avec --from-panel : en mode Portainer c'est vous qui déployez la pile." "--portainer cannot be used with --from-panel: in Portainer mode you deploy the stack yourself.")"

# Moteur de conteneurs. Ordre volontaire : le mot donné au lancement d'abord, puis le moteur de
# l'installation DÉJÀ EN PLACE (une mise à jour ne doit jamais changer de moteur ni poser de
# question), puis la question, et en dernier ce qui est présent sur la machine.

# Nom de la commande compose du moteur, ou rien s'il n'en a pas. « podman compose » délègue à un
# programme externe : seul Docker Compose v2 convient. podman-compose est refusé (mesuré sur la
# 1.3.0 de Debian 13, 21/12/2026) : il n'accepte pas le fichier override vide, continue après une
# construction ratée, et garde l'ancien conteneur quand seule l'image a changé — une mise à jour
# passerait pour réussie en laissant l'ancien panneau en place.
export PODMAN_COMPOSE_WARNING_LOGS=false
compose_cmd_for() {
    case "$1" in
        docker) docker compose version >/dev/null 2>&1 && printf 'docker compose' ;;
        podman)
            podman compose version 2>/dev/null | grep -qiE 'docker compose version v?([2-9]|[1-9][0-9])\.' \
                && printf 'podman compose' ;;
    esac
    return 0
}

# Docker Compose v2 seul, sans Docker : paquet « docker-compose » (Debian 13, Fedora) ou
# « docker-compose-v2 » (Ubuntu). La v1 des distributions plus anciennes est écartée. Sans les
# paquets recommandés, qui amèneraient la commande docker sur une machine voulue sans Docker.
install_compose_v2() {
    local p v
    if command -v apt-get >/dev/null; then
        apt-get update -qq
        for p in docker-compose docker-compose-v2; do
            v="$(LC_ALL=C apt-cache policy "$p" 2>/dev/null | awk '/Candidate:/{print $2}')"
            case "$v" in ""|"(none)"|1.*) continue ;; esac
            DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends "$p" >/dev/null && return 0
        done
    elif command -v dnf >/dev/null; then
        dnf install -y -q --setopt=install_weak_deps=False docker-compose >/dev/null && return 0
    fi
    return 1
}

# Ce moteur porte-t-il déjà cette installation ? Le panneau n'a pas de nom de conteneur fixe :
# on le cherche comme le fait la sauvegarde de secours, par le service « app » du compose.
engine_has_panel() {
    local e="$1" c
    command -v "$e" >/dev/null 2>&1 || return 1
    [ -f "$DIR/docker-compose.yml" ] || return 1
    c="$(compose_cmd_for "$e")"
    [ -n "$c" ] || return 1
    [ -n "$(cd "$DIR" && $c ps -q app 2>/dev/null | head -1)" ]
}

if [ -n "$ENGINE_OPT" ]; then
    ENGINE="$ENGINE_OPT"
elif engine_has_panel docker; then
    ENGINE=docker; say "$(t "Installation existante sous Docker : on continue avec Docker." "Existing installation runs on Docker: carrying on with Docker.")"
elif engine_has_panel podman; then
    ENGINE=podman; say "$(t "Installation existante sous Podman : on continue avec Podman." "Existing installation runs on Podman: carrying on with Podman.")"
elif [ "$YES" -eq 0 ] && [ -r /dev/tty ]; then
    if [ "$LANGUE" = fr ]; then
        printf '\nAvec quoi faire tourner le panneau ?\n' > /dev/tty
        printf '  1) Docker      (le plus répandu, installé au besoin)\n' > /dev/tty
        printf '  2) Podman      (sans démon, installé au besoin)\n' > /dev/tty
        printf '  3) Portainer   (vous lancez la pile vous-même : rien ne sera installé)\n' > /dev/tty
        printf 'Votre choix [1] : ' > /dev/tty
    else
        printf '\nWhat should run the panel?\n' > /dev/tty
        printf '  1) Docker      (the most common, installed if needed)\n' > /dev/tty
        printf '  2) Podman      (no daemon, installed if needed)\n' > /dev/tty
        printf '  3) Portainer   (you start the stack yourself: nothing will be installed)\n' > /dev/tty
        printf 'Your choice [1]: ' > /dev/tty
    fi
    read -r _choix < /dev/tty || _choix=""
    case "${_choix:-1}" in
        1|docker)    ENGINE=docker ;;
        2|podman)    ENGINE=podman ;;
        3|portainer) ENGINE=portainer ;;
        *) die "$(t "Choix non reconnu : $_choix (attendu 1, 2 ou 3, ou --docker / --podman / --portainer)." "Unknown choice: $_choix (expected 1, 2 or 3, or --docker / --podman / --portainer).")" ;;
    esac
elif command -v docker >/dev/null 2>&1; then ENGINE=docker
elif command -v podman >/dev/null 2>&1; then ENGINE=podman
else ENGINE=docker
fi

if [ "$ENGINE" = portainer ]; then
    # Portainer n'est pas un moteur : c'est une interface qui pilote Docker ou Podman. On ne touche
    # à aucun moteur et on ne démarre rien : les fichiers sont préparés, puis le script s'arrête.
    PORTAINER_ONLY=1
    for e in docker podman; do command -v "$e" >/dev/null 2>&1 && { ENGINE="$e"; break; }; done
    [ "$ENGINE" = portainer ] && die "$(t "Ni Docker ni Podman sur cette machine : Portainer a besoin de l'un des deux. Installez-en un, ou relancez avec --docker / --podman." "Neither Docker nor Podman on this machine: Portainer needs one of them. Install one, or run again with --docker / --podman.")"
    say "$(t "Mode Portainer : rien ne sera installé ni démarré ($ENGINE sert seulement à lire l'existant)." "Portainer mode: nothing will be installed or started ($ENGINE is only used to read what is already there).")"
fi

CTR="$ENGINE"
if ! command -v "$CTR" >/dev/null 2>&1; then
    warn "$(t "$CTR n'est pas installé." "$CTR is not installed.")"
    case "$ENGINE" in
        docker)
            if ask_yes "$(t "Installer Docker maintenant (dépôt officiel de Docker) ?" "Install Docker now (Docker's official repository)?")"; then install_docker
            else die "$(t "Docker est nécessaire : https://docs.docker.com/engine/install/ puis relancez ce script." "Docker is required: https://docs.docker.com/engine/install/, then run this script again.")"; fi ;;
        podman)
            if ask_yes "$(t "Installer Podman maintenant (paquets de votre distribution) ?" "Install Podman now (your distribution's packages)?")"; then
                pkg_install podman
                command -v podman >/dev/null 2>&1 || die "$(t "Podman reste introuvable après installation." "Podman is still missing after installation.")"
            else die "$(t "Podman est nécessaire : https://podman.io/docs/installation puis relancez ce script." "Podman is required: https://podman.io/docs/installation, then run this script again.")"; fi ;;
    esac
fi

COMPOSE="$(compose_cmd_for "$ENGINE")"
if [ -z "$COMPOSE" ]; then
    warn "$(t "$CTR est là, mais sa commande « compose » manque." "$CTR is there, but its 'compose' command is missing.")"
    if [ "$ENGINE" = podman ] && ask_yes "$(t "Installer Docker Compose v2 maintenant (l'outil seul, sans Docker) ?" "Install Docker Compose v2 now (the tool alone, without Docker)?")"; then
        install_compose_v2 || true
        COMPOSE="$(compose_cmd_for podman)"
    fi
    [ "$ENGINE" != podman ] || [ -n "$COMPOSE" ] || \
        die "$(t "« podman compose » avec Docker Compose v2 est nécessaire (Podman 4.7 ou plus ; podman-compose ne convient pas) : https://docs.docker.com/compose/install/standalone/ puis relancez ce script." "'podman compose' with Docker Compose v2 is required (Podman 4.7 or later; podman-compose will not do): https://docs.docker.com/compose/install/standalone/, then run this script again.")"
    [ -n "$COMPOSE" ] || die "$(t "« $CTR compose » est nécessaire et reste introuvable." "'$CTR compose' is required and still missing.")"
fi

if [ "$ENGINE" = docker ]; then
    $CTR info >/dev/null 2>&1 || { systemctl enable --now docker >/dev/null 2>&1 || true; }
fi
$CTR info >/dev/null 2>&1 || die "$(t "Le moteur $CTR ne répond pas ($CTR info)." "The $CTR engine does not answer ($CTR info).")"

# Podman n'a pas de démon, donc « podman info » répond même sans socket d'API — mais
# « podman compose » délègue à docker-compose, qui parle à l'API par /run/podman/podman.sock.
# Sans ce socket la construction échoue sur « check if the path is correct and if the daemon is
# running » (mesuré sur le banc le 21/12/2026).
if [ "$ENGINE" = podman ]; then
    [ -S /run/podman/podman.sock ] || systemctl enable --now podman.socket >/dev/null 2>&1 || true
    if [ ! -S /run/podman/podman.sock ]; then
        die "$(t "L'API de Podman n'écoute pas sur /run/podman/podman.sock (systemctl enable --now podman.socket) : la construction en a besoin." "The Podman API is not listening on /run/podman/podman.sock (systemctl enable --now podman.socket): the build needs it.")"
    fi
    ok "$(t "API Podman présente (/run/podman/podman.sock)" "Podman API present (/run/podman/podman.sock)")"
    # Sans démon, rien ne relance les conteneurs au démarrage de la machine : c'est ce service, et il
    # ne reprend que ceux en « restart: always » (voir CONTAINER_RESTART plus bas).
    [ "$PORTAINER_ONLY" -eq 1 ] || systemctl enable podman-restart.service >/dev/null 2>&1 || \
        warn "$(t "podman-restart.service introuvable : le panneau ne reviendra pas seul après un redémarrage de la machine." "podman-restart.service not found: the panel will not come back by itself after a reboot.")"
    # Conteneur LXC non privilégié (Proxmox) : Podman y range le réseau des conteneurs dans
    # /run/user/0, effacé à la fermeture de la session root. La mise à jour suivante échouait alors,
    # retour arrière compris (« open container netns », mesuré le 21/12/2026). On garde ce dossier.
    if [ "$PORTAINER_ONLY" -eq 0 ] && ! grep -q 4294967295 /proc/self/uid_map; then
        loginctl enable-linger root || warn "$(t "loginctl enable-linger root a échoué : les mises à jour du panneau risquent d'échouer dans ce conteneur LXC." "loginctl enable-linger root failed: panel updates may fail in this LXC container.")"
    fi
fi
ok "$CTR $($CTR version --format '{{.Server.Version}}' 2>/dev/null || $CTR --version) — $(t 'compose :' 'compose:') $COMPOSE"

# ── 2. Récupération et vérification du panel ─────────────────────────────────
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"; [ -n "${BEAMMP_PANEL_SELF:-}" ] && rm -f "$BEAMMP_PANEL_SELF"' EXIT
status download "$(t "Téléchargement de $VERSION" "Downloading $VERSION")"

# BEAMMP_PANEL_UPDATE_BASE (.env) : autre dossier de releases, pour tester une mise à jour avant
# publication. Sans danger : seul un manifeste signé par la clé ci-dessus est accepté.
[ -n "$BASE" ] || BASE="$(grep -m1 '^BEAMMP_PANEL_UPDATE_BASE=' "$DIR/.env" 2>/dev/null | cut -d= -f2- | tr -d '\r' || true)"
if [ -z "$BASE" ]; then
    BASE="https://github.com/$REPO/releases/${VERSION:+download/$VERSION}"
    [ -n "$VERSION" ] || BASE="${BASE}latest/download"
fi
BASE="${BASE%/}"
case "$BASE" in https://*|http://127.0.0.1[:/]*|http://localhost[:/]*|file:///*) ;; *) die "$(t "Adresse de release refusée : $BASE" "Release address refused: $BASE")" ;; esac

say "$(t "Téléchargement du manifeste ($BASE)" "Downloading the manifest ($BASE)")"
curl -fsSL --connect-timeout 20 --max-time 900 --max-filesize 262144 -o "$TMP/latest-stable.json" "$BASE/latest-stable.json" \
    || die "$(t "Manifeste introuvable : $BASE/latest-stable.json" "Manifest not found: $BASE/latest-stable.json")"
curl -fsSL --connect-timeout 20 --max-time 900 --max-filesize 4096 -o "$TMP/sig.b64" "$BASE/latest-stable.json.sig" \
    || die "$(t "Signature du manifeste introuvable" "Manifest signature not found")"
status verify "$(t "Vérification de la signature" "Checking the signature")"
printf '%s\n' "$PUBKEY_PEM" > "$TMP/pub.pem"
python3 -I -c 'import base64,sys; s=open(sys.argv[1]).read().strip(); sys.stdout.buffer.write(base64.urlsafe_b64decode(s+"="*(-len(s)%4)))' \
    "$TMP/sig.b64" > "$TMP/sig.bin" || die "$(t "Signature illisible" "Unreadable signature")"
openssl pkeyutl -verify -pubin -inkey "$TMP/pub.pem" -rawin -in "$TMP/latest-stable.json" \
    -sigfile "$TMP/sig.bin" >/dev/null 2>&1 || die "$(t "Signature du manifeste invalide : release refusée" "Invalid manifest signature: release refused")"

# Manifeste signé : application, version et paquet Docker (nom, taille, empreinte, adresse)
read -r M_VERSION M_NAME M_SIZE M_SHA M_URL < <(python3 -I - "$TMP/latest-stable.json" <<'EOF'
import json, re, sys
m = json.load(open(sys.argv[1], encoding="utf-8"))
d = m.get("docker") or {}
v = str(m.get("version", ""))
ok = (m.get("app") == "beammp-panel" and m.get("channel") == "stable"
      and re.fullmatch(r"\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?", v)
      and d.get("name") == f"beammp-panel-docker-{v}.zip"
      and isinstance(d.get("size"), int) and 0 < d["size"] < 200 * 1024 * 1024
      and re.fullmatch(r"[0-9a-f]{64}", str(d.get("sha256", "")))
      and re.fullmatch(r"[A-Za-z0-9:/._%-]+", str(d.get("url", ""))))
if not ok:
    sys.exit(1)
print(v, d["name"], d["size"], d["sha256"], d["url"])
EOF
) || die "$(t "Manifeste sans paquet Docker valide (release antérieure à 3.3.0 ?)" "Manifest without a valid Docker package (release older than 3.3.0?)")"
[ -z "$VERSION" ] || [ "$M_VERSION" = "${VERSION#v}" ] || die "$(t "Le manifeste annonce $M_VERSION au lieu de $VERSION" "The manifest says $M_VERSION instead of $VERSION")"
VERSION="v$M_VERSION"
# Le manifeste est signé, mais on limite quand même l'origine du paquet : releases du dépôt, ou
# le même dossier que le manifeste.
case "$M_URL" in "https://github.com/$REPO/releases/download/$VERSION/$M_NAME"|"$BASE/$M_NAME") ;;
    *) die "$(t "Adresse du paquet inattendue : $M_URL" "Unexpected package address: $M_URL")" ;; esac

say "$(t "Téléchargement du panel $VERSION" "Downloading panel $VERSION")"
status download "$(t "Téléchargement de $VERSION" "Downloading $VERSION")"
curl -fsSL --connect-timeout 20 --max-time 900 --max-filesize "$M_SIZE" -o "$TMP/panel.zip" "$M_URL" || die "$(t "Téléchargement impossible" "Download failed")"
[ "$(stat -c %s "$TMP/panel.zip")" = "$M_SIZE" ] && [ "$(sha256sum "$TMP/panel.zip" | cut -d' ' -f1)" = "$M_SHA" ] \
    || die "$(t "Empreinte SHA-256 de l'archive incorrecte : archive refusée" "Wrong SHA-256 checksum for the archive: archive refused")"
ok "$(t "Signature et empreinte vérifiées ($VERSION)" "Signature and checksum verified ($VERSION)")"

mkdir -p "$TMP/src"
# -DD : fichiers datés de maintenant. BuildKit ne renvoie au build que les fichiers dont la taille
# ou la date a changé : avec les dates de l'archive, un fichier modifié sans changer de taille
# (VERSION = "3.3.0" → "3.3.1") resterait l'ancien dans l'image.
unzip -q -DD "$TMP/panel.zip" -d "$TMP/src"
[ -f "$TMP/src/docker-compose.yml" ] && [ -f "$TMP/src/install.sh" ] || die "$(t "Archive inattendue (pas de docker-compose.yml)" "Unexpected archive (no docker-compose.yml)")"

FIRST_INSTALL=1
[ -f "$DIR/.env" ] && FIRST_INSTALL=0
CURRENT="$(installed_version)"
if [ -n "$CURRENT" ] && [ "$FROM_PANEL" -eq 0 ] && version_lt "$M_VERSION" "$CURRENT"; then
    warn "$(t "Retour à une version plus ancienne ($CURRENT → $M_VERSION), demandé à la main" "Going back to an older version ($CURRENT → $M_VERSION), asked by hand")"
fi
[ -d "$DIR/.git" ] && warn "$(t "Installation faite avec git détectée : les fichiers sont remplacés par ceux de la release (vos réglages restent)." "Git-based installation detected: files are replaced with those of the release (your settings stay).")"

# ── 3. Sauvegarde pour le retour arrière (mise à jour seulement) ─────────────
# Code (hors données de l'utilisateur) et image en place : restaurés si la nouvelle version ne se
# construit pas ou si le panel ne répond plus. Rangés hors du dossier update/ partagé avec le panel.
ROLLBACK=0
APP_CID=""
[ -f "$DIR/docker-compose.yml" ] && APP_CID="$(cd "$DIR" && $COMPOSE ps -q app 2>/dev/null | head -1 || true)"
if [ "$FIRST_INSTALL" -eq 0 ] && [ -n "$APP_CID" ]; then
    mkdir -p "$DIR/.rollback"
    tar -C "$DIR" --exclude=./.env --exclude=./.git --exclude=./backups --exclude=./update \
        --exclude=./.rollback --exclude=./update.log --exclude=./beammp-server --exclude=./data \
        --exclude=./servers --exclude=./bibliotheque --exclude=./frontend/node_modules -czf "$DIR/.rollback/code.tgz" .
    APP_IMAGE="$($CTR inspect --format '{{.Config.Image}}' "$APP_CID")"
    # Un tag garde l'image en place : sans lui, elle serait effacée dès qu'aucun conteneur ne
    # l'utilise (par le nom, que « $CTR tag » accepte aussi avec le stockage containerd).
    $CTR tag "$APP_IMAGE" beammp-panel-rollback:app
    ROLLBACK=1
fi

mkdir -p "$DIR"
# Dossier appartenant à un utilisateur (installation faite à la main avec git) : les fichiers
# copiés lui reviennent, pour qu'il garde la main dessus. Relevé avant la copie : « cp -a src/. »
# donne aussi au dossier lui-même le propriétaire et les droits du dossier temporaire (root).
owner="$(stat -c %u:%g "$DIR")"
mode="$(stat -c %a "$DIR")"
# Les données de l'utilisateur ne sont pas dans l'archive (.env, base dans un volume Docker, mods,
# serveur) : la copier par-dessus remplace le code et garde tout le reste.
cp -a "$TMP/src/." "$DIR/"
chmod "$mode" "$DIR"
cd "$DIR"
[ "$owner" = "0:0" ] || chown -R --from=0:0 "$owner" "$DIR"
ok "$(t "Panel $VERSION copié dans $DIR" "Panel $VERSION copied to $DIR")"

# Dossier partagé avec le panel (uid 1000 dans le conteneur) : demande et avancement
mkdir -p update backups
chown 1000:1000 update
chmod 755 update

# ── 4. Première installation : utilisateur, BeamMP-Server, réglages ──────────
rand() { head -c 64 /dev/urandom | od -An -tx1 | tr -d ' \n' | cut -c1-"$1"; }
IP="$(hostname -I 2>/dev/null | awk '{print $1}' || true)"
IP="${IP:-localhost}"
SUPERADMIN_PW=""
ASSET=""

# Le panel écrit les mods et ServerConfig.toml avec l'uid 1000 (utilisateur du conteneur) :
# BeamMP-Server tourne sous ce même uid pour garder la main sur ces fichiers.
run_user() {
    local u
    u="$(getent passwd 1000 | cut -d: -f1 || true)"
    if [ -z "$u" ]; then
        useradd --system --uid 1000 --user-group --home-dir "$SERVER_DIR" --no-create-home \
            --shell /usr/sbin/nologin beammp
        u=beammp
    fi
    printf '%s' "$u"
}

# AuthKey : clé du serveur sur accounts.beammp.com/app/keymaster (BeamMP-Server s'arrête sans elle)
valid_key() { printf '%s' "$1" | grep -qE '^[A-Za-z0-9-]{8,100}$'; }
if [ -n "$AUTH_KEY" ] && ! valid_key "$AUTH_KEY"; then die "$(t "Clé AuthKey au format inattendu" "AuthKey in an unexpected format")"; fi

set_auth_key() {   # set_auth_key FICHIER CLÉ : remplace ou ajoute AuthKey dans [General]
    python3 -I - "$1" "$2" <<'EOF'
import re, sys
path, key = sys.argv[1], sys.argv[2]
text = open(path, encoding="utf-8").read()
line = f'AuthKey = "{key}"'
if re.search(r"(?m)^AuthKey\s*=.*$", text):
    text = re.sub(r"(?m)^AuthKey\s*=.*$", lambda _m: line, text, count=1)
else:
    text = re.sub(r"(?m)^\[General\]\s*$", lambda _m: "[General]\n" + line, text, count=1)
open(path, "w", encoding="utf-8").write(text)
EOF
}

env_get() {   # env_get CLÉ : valeur dans .env (vide si absente)
    { grep -m1 "^$1=" "$DIR/.env" 2>/dev/null || true; } | cut -d= -f2- | tr -d '\r'
}
env_set() {   # env_set CLÉ VALEUR : remplace la ligne ou l'ajoute à la fin de .env
    python3 -I - "$DIR/.env" "$1" "$2" <<'EOF'
import re, sys
path, key, value = sys.argv[1:]
text = open(path, encoding="utf-8").read()
line = f"{key}={value}"
if re.search(rf"(?m)^{re.escape(key)}=.*$", text):
    text = re.sub(rf"(?m)^{re.escape(key)}=.*$", lambda _m: line, text, count=1)
else:
    text = text.rstrip("\n") + "\n" + line + "\n"
open(path, "w", encoding="utf-8").write(text)
EOF
}

install_server() {
    local user="$1" arch id ver
    arch="$(uname -m)"; [ "$arch" = aarch64 ] && arch=arm64
    # Lu dans un sous-shell : /etc/os-release définit VERSION, qui écraserait celle du panel
    # shellcheck disable=SC1091
    id="$(. /etc/os-release && printf '%s' "${ID:-debian}")"
    # shellcheck disable=SC1091
    ver="$(. /etc/os-release && printf '%s' "${VERSION_ID:-}")"
    ASSET="BeamMP-Server.$id.$ver.$arch"
    mkdir -p "$SERVER_DIR/Resources/Client" "$SERVER_DIR/Resources/Server" "$SERVER_DIR/Resources/import"
    if [ ! -x "$SERVER_DIR/BeamMP-Server" ]; then
        say "$(t "Téléchargement de BeamMP-Server ($ASSET)" "Downloading BeamMP-Server ($ASSET)")"
        read -r S_URL S_SHA < <(curl -fsSL --connect-timeout 20 --max-time 60 "https://api.github.com/repos/BeamMP/BeamMP-Server/releases/latest" \
            | python3 -I -c '
import json, sys
name = sys.argv[1]
rel = json.load(sys.stdin)
for a in rel.get("assets", []):
    if a.get("name") == name and str(a.get("digest", "")).startswith("sha256:"):
        print(a["browser_download_url"], a["digest"][7:]); break
else:
    linux = sorted(a["name"] for a in rel.get("assets", []) if not a["name"].endswith(".exe"))
    sys.exit("pas de binaire " + name + " ; disponibles : " + ", ".join(linux))
' "$ASSET") || die "$(t "BeamMP-Server introuvable pour ce système ($ASSET)" "BeamMP-Server not found for this system ($ASSET)")"
        case "$S_URL" in https://github.com/BeamMP/BeamMP-Server/releases/download/*) ;; *) die "$(t "Adresse inattendue : $S_URL" "Unexpected address: $S_URL")" ;; esac
        curl -fsSL --connect-timeout 20 --max-time 900 --max-filesize 209715200 -o "$TMP/BeamMP-Server" "$S_URL" || die "$(t "Téléchargement de BeamMP-Server impossible" "BeamMP-Server download failed")"
        [ "$(sha256sum "$TMP/BeamMP-Server" | cut -d' ' -f1)" = "$S_SHA" ] || die "$(t "Empreinte de BeamMP-Server incorrecte" "Wrong checksum for BeamMP-Server")"
        install -m 755 "$TMP/BeamMP-Server" "$SERVER_DIR/BeamMP-Server"
        ok "$(t "BeamMP-Server installé (empreinte confirmée par GitHub)" "BeamMP-Server installed (checksum confirmed by GitHub)")"
    fi
    # Bibliothèques manquantes (Lua 5.3 selon les versions de BeamMP-Server)
    # Sortie de ldd lue en entier (pas de « ldd | grep -q » : SIGPIPE + pipefail)
    local libs
    libs="$(ldd "$SERVER_DIR/BeamMP-Server" 2>/dev/null || true)"
    if printf '%s\n' "$libs" | grep -q "liblua.*not found" && command -v apt-get >/dev/null; then
        pkg_install liblua5.3-0
        libs="$(ldd "$SERVER_DIR/BeamMP-Server" 2>/dev/null || true)"
    fi
    if printf '%s\n' "$libs" | grep -q "not found"; then
        manquantes="$(printf '%s\n' "$libs" | grep 'not found' | awk '{print $1}' | tr '\n' ' ')"
        warn "$(t "Bibliothèques manquantes pour BeamMP-Server : $manquantes" "Missing libraries for BeamMP-Server: $manquantes")"
    fi
    if [ ! -f "$SERVER_DIR/ServerConfig.toml" ]; then
        cat > "$SERVER_DIR/ServerConfig.toml" <<EOF
[General]
Name = "BeamMP Panel"
Port = $GAME_PORT
AuthKey = ""
ResourceFolder = "Resources"
MaxPlayers = 8
MaxCars = 1
Map = "/levels/gridmap_v2/info.json"
Description = "BeamMP server"
EOF
    fi
    : > "$SERVER_DIR/Server.log"
    chown -R "$user:" "$SERVER_DIR"
}

RUN_USER=""
if [ "$FIRST_INSTALL" -eq 1 ]; then
    RUN_USER="$(run_user)"
    install_server "$RUN_USER"
    if [ -z "$AUTH_KEY" ] && [ -r /dev/tty ] && [ "$YES" -eq 0 ]; then
        printf '%s' "$(t 'Clé AuthKey du serveur (https://accounts.beammp.com/app/keymaster), Entrée pour plus tard : ' 'Server AuthKey (https://accounts.beammp.com/app/keymaster), Enter to do it later: ')" > /dev/tty
        read -r AUTH_KEY < /dev/tty || AUTH_KEY=""
        if [ -n "$AUTH_KEY" ] && ! valid_key "$AUTH_KEY"; then warn "$(t "Clé au format inattendu : ignorée" "Key in an unexpected format: ignored")"; AUTH_KEY=""; fi
    fi
    SUPERADMIN_PW="$(rand 20)"
    sed -e "s|^JWT_SECRET=.*|JWT_SECRET=$(rand 64)|" \
        -e "s|^SUPERADMIN_PASSWORD=.*|SUPERADMIN_PASSWORD=$SUPERADMIN_PW|" \
        -e "s|^BEAMMP_SERVER_IP=.*|BEAMMP_SERVER_IP=$IP|" \
        -e "s|^BEAMMP_SERVER_PORT=.*|BEAMMP_SERVER_PORT=$GAME_PORT|" \
        -e "s|^BEAMMP_RESOURCES_PATH=.*|BEAMMP_RESOURCES_PATH=$SERVER_DIR/Resources|" \
        -e "s|^BEAMMP_LOG_DIR=.*|BEAMMP_LOG_DIR=$SERVER_DIR|" \
        -e "s|^BEAMMP_LOG_PATH=.*|BEAMMP_LOG_PATH=$SERVER_DIR/Server.log|" \
        -e "s|^BEAMMP_CONFIG_PATH=.*|BEAMMP_CONFIG_PATH=$SERVER_DIR/ServerConfig.toml|" \
        .env.example > .env
    chmod 600 .env
    ok "$(t "Réglages créés (.env) : clé de session et mot de passe générés" "Settings created (.env): session key and password generated")"
else
    ok "$(t "Réglages existants conservés (.env)" "Existing settings kept (.env)")"
fi

# Clé AuthKey donnée (première installation, ou relance avec --auth-key) : écrite dans la
# configuration du serveur que ce script gère
if [ -n "$AUTH_KEY" ]; then
    if [ -f "$SERVER_DIR/ServerConfig.toml" ]; then
        set_auth_key "$SERVER_DIR/ServerConfig.toml" "$AUTH_KEY"
        ok "$(t "Clé AuthKey enregistrée" "AuthKey saved")"
    else
        warn "$(t "--auth-key ignorée : pas de $SERVER_DIR/ServerConfig.toml (serveur installé ailleurs)" "--auth-key ignored: no $SERVER_DIR/ServerConfig.toml (server installed elsewhere)")"
    fi
fi

# ── 5. Construction ──────────────────────────────────────────────────────────
APP_PORT="$(grep -m1 '^APP_PORT=' .env 2>/dev/null | cut -d= -f2 | tr -d '\r' || true)"
APP_PORT="${APP_PORT:-3000}"

panel_up() {   # le panel répond, dans la version attendue
    local deadline=$(( $(date +%s) + ${2:-300} )) headers
    while [ "$(date +%s)" -lt "$deadline" ]; do
        # En-têtes lus en entier d'abord : « curl | grep -q » ferait échouer curl (SIGPIPE) avec pipefail
        headers="$(curl -fsS -m 5 -D - -o /dev/null "http://127.0.0.1:$APP_PORT/api/info" 2>/dev/null || true)"
        if printf '%s\n' "$headers" | tr -d '\r' | grep -Fxqi "x-beammp-panel-version: ${1#v}"; then
            return 0
        fi
        sleep 5
    done
    return 1
}

# Chemin du code de l'agent d'après son unité (installations faites à la main comprises)
agent_script() {
    { sed -nE 's|^ExecStart=.*python3 +([^ ]+beammp-agent\.py).*|\1|p' "/etc/systemd/system/$AGENT_UNIT" 2>/dev/null || true; } | head -1
}
# Recopie le code de l'agent du dossier courant, puis le redémarre s'il tournait
install_agent_code() {
    local target
    target="$(agent_script)"
    [ -n "$target" ] || return 0
    if ! cmp -s "$DIR/agent/beammp-agent.py" "$target"; then
        install -m 755 "$DIR/agent/beammp-agent.py" "$target"
        systemctl restart "$AGENT_UNIT" >/dev/null 2>&1 || true
        ok "$(t "beammp-agent mis à jour ($target)" "beammp-agent updated ($target)")"
    fi
}

rollback() {
    set +e    # aller au bout du retour arrière même si une étape échoue
    warn "$(t "$1 : retour à la version précédente" "$1: back to the previous version")"
    status rollback "$1"
    tar -C "$DIR" -xzf "$DIR/.rollback/code.tgz"
    [ -f "$TMP/env.avant-jeu" ] && cp -p "$TMP/env.avant-jeu" "$DIR/.env"
    $CTR tag beammp-panel-rollback:app "$APP_IMAGE"
    # --force-recreate : seul le contenu de l'image a changé, compose garderait le conteneur cassé
    $COMPOSE up -d --no-build --force-recreate app
    install_agent_code
    if panel_up "$CURRENT" 180; then
        # Version précédente revenue : la sauvegarde ne sert plus
        rm -rf "$DIR/.rollback"
        $CTR rmi beammp-panel-rollback:app >/dev/null 2>&1
        status rolled_back "$1"
        printf '\033[1;31m ✗\033[0m %s\n' "$(t "Mise à jour annulée ($1) : version précédente rétablie" "Update cancelled ($1): previous version restored")" >&2
    else
        # Sauvegarde gardée ($DIR/.rollback, image beammp-panel-rollback:app) pour réparer à la main
        status error "$(t "$1, et la version précédente ne répond pas non plus" "$1, and the previous version does not answer either")"
        printf '\033[1;31m ✗\033[0m %s\n' "$(t "Mise à jour annulée ($1), mais $CURRENT ne répond pas : $COMPOSE -f $DIR/docker-compose.yml logs app" "Update cancelled ($1), but $CURRENT does not answer: $COMPOSE -f $DIR/docker-compose.yml logs app")" >&2
    fi
    exit 1
}

# Conteneur « jeu » (BeamMP-Server, plusieurs serveurs) : posé à la première installation, et à la
# mise à jour d'une installation dont le serveur tournait par un service systemd (migration :
# même dossier, même port ; le service est arrêté une fois le panel à jour, rétabli en cas d'échec).
JEU=0; MIGRATE=0; OLD_UNIT=""; OLD_DROPIN_DIR=""; WAS_ACTIVE=0
# Serveur tenu par un service systemd simple : <dossier>/BeamMP-Server lancé dans son dossier,
# sous l'uid 1000, et c'est bien le serveur que le panel lit (.env). Sinon, rien ne change.
migratable() {
    local unit="$1" wd exe user cfg
    [ "$(systemctl show -P LoadState "$unit" 2>/dev/null)" = loaded ] || { echo "$(t "service $unit introuvable" "service $unit not found")"; return 1; }
    wd="$(systemctl show -P WorkingDirectory "$unit")"
    exe="$(systemctl show -P ExecStart "$unit" | sed -nE 's/.*argv\[\]=([^;]*[^; ]) *;.*/\1/p')"
    user="$(systemctl show -P User "$unit")"
    [ -n "$wd" ] && [ "$exe" = "$wd/BeamMP-Server" ] || { echo "$(t "$unit ne lance pas <dossier>/BeamMP-Server sans option (ExecStart : $exe)" "$unit does not run <folder>/BeamMP-Server without options (ExecStart: $exe)")"; return 1; }
    [ "$(id -u "${user:-root}" 2>/dev/null)" = 1000 ] || { echo "$(t "$unit tourne sous ${user:-root}, pas sous l'uid 1000" "$unit runs as ${user:-root}, not as uid 1000")"; return 1; }
    cfg="$(env_get BEAMMP_CONFIG_PATH)"
    [ -f "$wd/ServerConfig.toml" ] && [ "$(realpath -m "$cfg")" = "$(realpath -m "$wd/ServerConfig.toml")" ] \
        || { echo "$(t "le panel lit $cfg, pas $wd/ServerConfig.toml" "the panel reads $cfg, not $wd/ServerConfig.toml")"; return 1; }
    printf '%s' "$wd"
}
# Raison affichée par le panel (section Serveurs) quand la bascule n'est pas faite
jeu_refus() { mkdir -p update; printf '%s\n' "$1" | head -c 400 > update/jeu-refus.txt; }
if [ -n "$(env_get BEAMMP_RUNNER_TOKEN)" ]; then
    JEU=1
    d="$(env_get BEAMMP_SERVER_DIR)"; SERVER_DIR="${d:-$SERVER_DIR}"
elif [ "$FIRST_INSTALL" -eq 1 ]; then
    JEU=1
elif [ -n "$(env_get INSTANCES)" ]; then
    WHY="plusieurs serveurs déclarés dans .env (INSTANCES)"
    warn "$(t "Serveur laissé tel quel ($WHY) : pas de bouton « Ajouter un serveur »" "Server left as it is ($WHY): no 'Add a server' button")"
    jeu_refus "$WHY"
else
    OLD_UNIT="$(env_get BEAMMP_AGENT_SERVICE)"
    OLD_UNIT="${OLD_UNIT:-$SERVER_UNIT}"
    OLD_DROPIN_DIR="/etc/systemd/system/${OLD_UNIT%.service}.service.d"
    if WHY="$(migratable "$OLD_UNIT")"; then
        JEU=1; MIGRATE=1; SERVER_DIR="$WHY"
    else
        warn "$(t "Serveur laissé tel quel ($WHY) : pas de bouton « Ajouter un serveur »" "Server left as it is ($WHY): no 'Add a server' button")"
        jeu_refus "$WHY"
    fi
fi

# Mode Portainer : tout est en place (code, .env, dossiers), rien n'est construit ni démarré.
# C'est Portainer qui lance la pile, sinon deux outils se disputeraient les mêmes conteneurs.
if [ "$PORTAINER_ONLY" -eq 1 ]; then
    ok "$(t "Fichiers prêts dans $DIR (version $VERSION)" "Files ready in $DIR (version $VERSION)")"
    if [ "$LANGUE" = fr ]; then
        printf '\nÀ faire dans Portainer :\n'
        printf '  1. Stacks → Add stack → Repository ou Upload\n'
        printf '  2. Fichier : %s/docker-compose.yml\n' "$DIR"
        printf '  3. Le fichier %s/.env porte les réglages (dont APP_PORT=%s)\n' "$DIR" "$APP_PORT"
        printf '  4. Déployer le service « app » (et « jeu » si vous hébergez le serveur de jeu),\n'
        printf '     puis ouvrir le panneau sur le port %s\n\n' "$APP_PORT"
        printf 'Aucun agent de mise à jour n'\''a été posé : relancez ce script avec --portainer pour\n'
        printf 'préparer une nouvelle version, puis redéployez la pile depuis Portainer.\n'
    else
        printf '\nTo do in Portainer:\n'
        printf '  1. Stacks → Add stack → Repository or Upload\n'
        printf '  2. File: %s/docker-compose.yml\n' "$DIR"
        printf '  3. The file %s/.env holds the settings (including APP_PORT=%s)\n' "$DIR" "$APP_PORT"
        printf '  4. Deploy the "app" service (and "jeu" if you host the game server),\n'
        printf '     then open the panel on port %s\n\n' "$APP_PORT"
        printf 'No update agent was installed: run this script again with --portainer to\n'
        printf 'prepare a new version, then redeploy the stack from Portainer.\n'
    fi
    status done "$(t "Fichiers prêts pour Portainer ($VERSION)" "Files ready for Portainer ($VERSION)")"
    exit 0
fi

# Relance au démarrage de la machine : podman-restart.service ne reprend que « always »
[ "$ENGINE" != podman ] || [ -n "$(env_get CONTAINER_RESTART)" ] || env_set CONTAINER_RESTART always

status build "$(t "Construction de $VERSION" "Building $VERSION")"
say "$(t "Construction (premier lancement : quelques minutes)" "Building (first run: a few minutes)")"
BUILD=(app); [ "$JEU" -eq 1 ] && BUILD+=(jeu)
# Construction seule : les conteneurs en place continuent de tourner jusqu'au redémarrage
if ! $COMPOSE build "${BUILD[@]}"; then
    [ "$ROLLBACK" -eq 1 ] && rollback "$(t "construction impossible" "build failed")"
    die "$(t "La construction a échoué (voir ci-dessus)" "The build failed (see above)")"
fi
# Première installation : crée le réseau Docker du panel, dont la passerelle sert à l'agent
[ "$FIRST_INSTALL" -eq 0 ] || $COMPOSE up --no-start app

# ── 6. Réglages du conteneur « jeu » ─────────────────────────────────────────
docker_gw() {   # passerelle du réseau Docker du panel : joignable par lui, pas depuis le réseau local
    local project gw
    project="$($COMPOSE config --format json | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["name"])')"
    # Podman ne range pas la passerelle au même endroit que Docker
    local champ='{{(index .IPAM.Config 0).Gateway}}'
    [ "$ENGINE" != podman ] || champ='{{(index .Subnets 0).Gateway}}'
    gw="$($CTR network inspect -f "$champ" "${project}_default" 2>/dev/null || true)"
    printf '%s' "$gw" | grep -qE '^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$' || die "$(t "Passerelle du réseau du panneau introuvable (${project}_default)" "Gateway of the panel network not found (${project}_default)")"
    printf '%s' "$gw"
}
if [ "$JEU" -eq 1 ]; then
    if [ -z "$(env_get BEAMMP_RUNNER_TOKEN)" ]; then
        cp -p .env "$TMP/env.avant-jeu"     # rétabli si la bascule échoue
        GW="$(docker_gw)"
        profiles="$(env_get COMPOSE_PROFILES)"
        case ",$profiles," in *,jeu,*) ;; *) profiles="${profiles:+$profiles,}jeu" ;; esac
        printf '\n# Conteneur « jeu » (posé par install.sh)\n' >> .env
        env_set COMPOSE_PROFILES "$profiles"
        env_set BEAMMP_SERVER_DIR "$SERVER_DIR"
        env_set BEAMMP_RUNNER_BIND "$GW"
        env_set BEAMMP_RUNNER_PORT "$RUNNER_PORT"
        env_set BEAMMP_RUNNER_URL "http://$GW:$RUNNER_PORT"
        env_set BEAMMP_RUNNER_TOKEN "$(rand 64)"
        chmod 600 .env
    fi
    # Dossier des serveurs ajoutés depuis le panel, à l'uid des deux conteneurs, et bibliothèque de mods
    # commune aux serveurs (zips liés dans Client/ de chacun). Créés seulement s'ils manquent : sur un dossier
    # existant, « install -d » refait un chmod 755 qui ramène le masque ACL à r-x (droits ajoutés par l'admin perdus).
    for d in servers bibliotheque; do
        [ -d "$DIR/$d" ] || install -d -o 1000 -g 1000 "$DIR/$d"
    done
elif [ -f "/etc/systemd/system/$AGENT_UNIT" ]; then
    install_agent_code
else
    warn "$(t "beammp-agent absent : boutons Redémarrer / Mettre à jour le serveur indisponibles (voir README)" "beammp-agent missing: the Restart / Update server buttons are unavailable (see README)")"
fi

# ── 7. Démarrage ─────────────────────────────────────────────────────────────
status restart "$(t "Redémarrage du panel" "Restarting the panel")"
$COMPOSE up -d --force-recreate app
[ "$JEU" -eq 0 ] && [ -f "/etc/systemd/system/$AGENT_UNIT" ] && systemctl enable --now "$AGENT_UNIT" >/dev/null 2>&1 || true

say "$(t "Attente du panel" "Waiting for the panel")"
if ! panel_up "$VERSION"; then
    [ "$ROLLBACK" -eq 1 ] && rollback "$(t "le panel ne répond pas après la mise à jour" "the panel does not answer after the update")"
    die "$(t "Le panel ne répond pas : $COMPOSE -f $DIR/docker-compose.yml logs app" "The panel does not answer: $COMPOSE -f $DIR/docker-compose.yml logs app")"
fi

# Conteneur « jeu » : recréé seulement si son code a changé (le recréer arrête les serveurs)
runner_call() {   # runner_call MÉTHODE CHEMIN : appel au conteneur « jeu », jeton hors de la ligne de commande
    ( umask 077; printf 'Authorization: Bearer %s\n' "$(env_get BEAMMP_RUNNER_TOKEN)" > "$TMP/runner.h" )
    curl -fsS -m 60 -X "$1" -H "@$TMP/runner.h" "$(env_get BEAMMP_RUNNER_URL)$2" 2>/dev/null
}
jeu_up() {
    local deadline=$(( $(date +%s) + 60 ))
    while [ "$(date +%s)" -lt "$deadline" ]; do
        curl -fsS -m 5 "$(env_get BEAMMP_RUNNER_URL)/health" >/dev/null 2>&1 && return 0
        sleep 2
    done
    return 1
}
# Service systemd remis en place si la bascule vers le conteneur « jeu » échoue
undo_migration() {
    warn "$(t "$1 : le serveur reste sur le service $OLD_UNIT" "$1: the server stays on the $OLD_UNIT service")"
    jeu_refus "$1 (retour au service $OLD_UNIT, détail dans update.log)"
    $COMPOSE stop jeu >/dev/null 2>&1 || true
    cp -p "$TMP/env.avant-jeu" .env
    if [ -f "$OLD_DROPIN_DIR/beammp-panel-jeu.conf" ]; then
        mv "$OLD_DROPIN_DIR/beammp-panel-jeu.conf" "$TMP/"
        systemctl daemon-reload
    fi
    systemctl enable "$OLD_UNIT" >/dev/null 2>&1 || true
    [ "$WAS_ACTIVE" -eq 1 ] && systemctl start "$OLD_UNIT"
    $COMPOSE up -d --force-recreate app
    panel_up "$VERSION" 180 || warn "$(t "Le panel ne répond pas : $COMPOSE -f $DIR/docker-compose.yml logs app" "The panel does not answer: $COMPOSE -f $DIR/docker-compose.yml logs app")"
    JEU=0
}
if [ "$JEU" -eq 1 ]; then
    RUNNER_SHA="$(cat Dockerfile server/requirements.txt server/beammp_panel/runner.py server/beammp_panel/supervisor.py \
        server/beammp_panel/config.py server/beammp_panel/servers.py | sha256sum | cut -d' ' -f1)"
    if [ "$MIGRATE" -eq 1 ]; then
        status restart "$(t "Passage du serveur BeamMP dans le conteneur « jeu »" "Moving the BeamMP server into the 'jeu' container")"
        systemctl is-active --quiet "$OLD_UNIT" && WAS_ACTIVE=1
        # Arrêté et désactivé : jamais deux serveurs sur le même port. Un « systemctl restart » lancé par un
        # autre outil le relancerait quand même, sur le même dossier : refusé par ce complément.
        systemctl disable --now "$OLD_UNIT" >/dev/null 2>&1
        mkdir -p "$OLD_DROPIN_DIR"
        printf '%s\n' "# Posé par BeamMP Panel (install.sh) : ce serveur tourne dans le conteneur « jeu »." \
            "# Retirer ce fichier puis « systemctl daemon-reload » pour revenir au service." \
            "[Unit]" "RefuseManualStart=yes" > "$OLD_DROPIN_DIR/beammp-panel-jeu.conf"
        systemctl daemon-reload
    fi
    if [ "$MIGRATE" -eq 1 ] || [ "$(cat update/runner.sha 2>/dev/null)" != "$RUNNER_SHA" ] \
       || [ -z "$($COMPOSE ps -q --status running jeu 2>/dev/null)" ]; then
        $COMPOSE up -d --force-recreate jeu
    fi
    if ! jeu_up; then
        if [ "$MIGRATE" -eq 1 ]; then undo_migration "Le conteneur « jeu » ne répond pas"
        else warn "$(t "Le conteneur « jeu » ne répond pas : $COMPOSE -f $DIR/docker-compose.yml logs jeu" "The 'jeu' container does not answer: $COMPOSE -f $DIR/docker-compose.yml logs jeu")"; fi
    else
        printf '%s\n' "$RUNNER_SHA" > update/runner.sha
        if [ "$WAS_ACTIVE" -eq 1 ] || { [ -n "$AUTH_KEY" ] && grep -qE '^AuthKey *= *"[^"]+"' "$SERVER_DIR/ServerConfig.toml"; }; then
            # Démarré (ou relancé pour une nouvelle clé), puis gardé en marche à chaque démarrage du conteneur
            if runner_call POST /servers/default/restart | grep -q '"running": *true'; then
                ok "$(t "BeamMP-Server démarré dans le conteneur « jeu » (port $GAME_PORT)" "BeamMP-Server started in the 'jeu' container (port $GAME_PORT)")"
            elif [ "$MIGRATE" -eq 1 ]; then
                undo_migration "BeamMP-Server ne démarre pas dans le conteneur « jeu »"
            else
                warn "$(t "BeamMP-Server ne démarre pas : $COMPOSE -f $DIR/docker-compose.yml logs jeu" "BeamMP-Server does not start: $COMPOSE -f $DIR/docker-compose.yml logs jeu")"
            fi
        elif [ "$FIRST_INSTALL" -eq 1 ]; then
            warn "$(t "BeamMP-Server attend sa clé AuthKey : relancez ce script avec --auth-key VOTRE_CLÉ" "BeamMP-Server is waiting for its AuthKey: run this script again with --auth-key YOUR_KEY")"
        fi
    fi
    if [ "$MIGRATE" -eq 1 ] && [ "$JEU" -eq 1 ]; then
        # beammp-agent et sa règle sudo ne servent plus. Gardés à côté pour un retour en arrière à la main.
        if [ -f "/etc/systemd/system/$AGENT_UNIT" ]; then
            systemctl disable --now "$AGENT_UNIT" >/dev/null 2>&1 || true
        fi
        if [ -f /etc/sudoers.d/beammp-agent ]; then
            mv /etc/sudoers.d/beammp-agent /etc/beammp-agent.sudoers.retire
        fi
        rm -f update/jeu-refus.txt
        ok "$(t "Serveur BeamMP passé dans le conteneur « jeu » ($SERVER_DIR) ; $OLD_UNIT et beammp-agent désactivés" "BeamMP server moved into the 'jeu' container ($SERVER_DIR); $OLD_UNIT and beammp-agent disabled")"
    fi
fi

# ── 8. Mise à jour depuis le panel : l'unité relance ce script ───────────────
cat > "/etc/systemd/system/$UNIT.service" <<EOF
[Unit]
Description=Mise à jour de BeamMP Panel demandée depuis le panel

[Service]
Type=oneshot
ExecStart=/bin/bash $DIR/install.sh --dir $DIR --server-dir $SERVER_DIR --from-panel
TimeoutStartSec=3600
EOF
cat > "/etc/systemd/system/$UNIT.path" <<EOF
[Unit]
Description=Surveille les demandes de mise à jour de BeamMP Panel

[Path]
PathExists=$DIR/update/request.json
Unit=$UNIT.service

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now "$UNIT.path" >/dev/null 2>&1
printf '{"agent": "systemd", "installed_at": %s}\n' "$(date +%s)" > update/agent.json
ok "$(t "Mise à jour depuis le panel activée (unité $UNIT)" "Updates from the panel enabled (unit $UNIT)")"

rm -rf "$DIR/.rollback"
$CTR rmi beammp-panel-rollback:app >/dev/null 2>&1 || true
status "done" "$(t "Panel $VERSION en ligne" "Panel $VERSION online")"
echo
ok "$(t "BeamMP Panel $VERSION en ligne : http://$IP:$APP_PORT" "BeamMP Panel $VERSION online: http://$IP:$APP_PORT")"
if [ "$FIRST_INSTALL" -eq 1 ]; then
    if [ "$LANGUE" = fr ]; then cat <<EOF

   Identifiants (à changer dans le panel) :
     $(grep -m1 '^SUPERADMIN_USERNAME=' .env | cut -d= -f2) / $SUPERADMIN_PW

   Serveur BeamMP : $SERVER_DIR (conteneur « jeu »). Port à ouvrir vers cette machine pour
   les joueurs : $GAME_PORT TCP+UDP. Sans clé AuthKey, relancez ce script avec --auth-key CLÉ.
EOF
    else cat <<EOF

   Credentials (change them in the panel):
     $(grep -m1 '^SUPERADMIN_USERNAME=' .env | cut -d= -f2) / $SUPERADMIN_PW

   BeamMP server: $SERVER_DIR ("jeu" container). Port to open to this machine for
   players: $GAME_PORT TCP+UDP. No AuthKey yet? Run this script again with --auth-key KEY.
EOF
    fi
fi
