# BeamMP Panel

Interface d'administration web pour serveur BeamMP.
Gestion des mods, cartes, configuration, logs et joueurs.

**Site, captures et installation pas à pas : <https://beammp-web.zyphro.fr>** · Blog et autres outils : <https://zyphro.fr> · [Soutenir sur Patreon](https://patreon.com/Zyphro)

| Système | Installation |
|---|---|
| **Windows** | **Appli prête à l'emploi** : un zip à décompresser, un double-clic, un assistant. Le panel installe, démarre et surveille BeamMP-Server lui-même, et se met à jour en un clic. → [Windows](#windows-appli-prête-à-lemploi) |
| **Linux** | **Docker ou Podman** (un conteneur, à côté de BeamMP-Server géré par systemd). → [Installation](#installation) |

> **v3 = moteur Python + SQLite** (branche `main`). Même interface et
> même API que la v2, sans PostgreSQL ni Node.js à l'exécution. L'ancien
> moteur Node.js/TypeScript + PostgreSQL se retrouve à l'étiquette `v1.3.2`
> (son histoire fait partie de `main`) ; la branche `v1-archive` garde
> l'ancienne V1 (PHP/MariaDB). Passer d'une v2 en place à la v3 :
> [Passage de la v2 à la v3](#passage-de-la-v2-à-la-v3).

---

## Fonctionnalités

- **Mods, véhicules et cartes** — upload (simple ou *Scan & Import* des
  `.zip` déjà présents dans `Resources/`), activation/désactivation, carte
  active, image de prévisualisation extraite automatiquement et modifiable,
  description éditable.
- **Analyse automatique du contenu des mods** — marque, style de
  carrosserie, transmission(s), puissance, configurations pour les
  véhicules ; taille, auteur, catégorie pour les cartes. Affichée en badges
  sur chaque carte.
- **Configs pré-établies** — un jeu de mods + une carte appliqués en un clic
  (voir [Configs pré-établies](#configs-pré-établies)).
- **Plusieurs serveurs** — bouton « Ajouter un serveur » : nom, port, clé
  AuthKey, et le serveur démarre aussitôt, sans rien écrire dans `.env`.
  Un serveur retiré est archivé, jamais effacé (voir
  [Plusieurs serveurs](#plusieurs-serveurs)).
- **Configuration serveur** — édition de `ServerConfig.toml`, démarrage,
  arrêt, redémarrage et mise à jour du binaire BeamMP-Server.
- **Logs et alertes** — consultation de `Server.log`, bannière d'alerte sur les
  erreurs critiques (ex. AuthKey refusée par le backend BeamMP).
- **Joueurs** — historique des connexions, temps de jeu, badge de rang
  (Bronze/Argent/Or/Platine).
- **Cohérence** — détection (et correction en un clic) des écarts entre la
  base et les fichiers réels de `Resources/`.
- **Multi-instance** — plusieurs serveurs BeamMP pilotés depuis un seul panel.
- **Comptes et rôles** — moderator / admin / superadmin, demandes de compte
  validées par un superadmin,
  changement de mot de passe en libre-service.
- **Page publique** — statut du serveur en temps réel (lu directement sur
  le port de jeu), carte et mods actifs, et **catalogue complet** du serveur
  en lecture seule : toutes les cartes, véhicules et mods, avec recherche et
  badge « En jeu ».
- **Notifications Discord** (optionnelles), interface en 8 langues
  (fr, en, de, es, it, pl, pt, ru), thème clair/sombre.

---

## Sommaire

1. [Fonctionnalités](#fonctionnalités)
1. [Windows (appli prête à l'emploi)](#windows-appli-prête-à-lemploi)
2. [Prérequis (Linux, conteneurs)](#prérequis-linux-conteneurs)
3. [Installation](#installation)
4. [Configuration `.env`](#configuration-env)
5. [Démarrage](#démarrage)
6. [Premier démarrage](#premier-démarrage)
7. [Reverse proxy HTTPS](#reverse-proxy-https)
8. [Plusieurs serveurs](#plusieurs-serveurs)
9. [Redémarrage du serveur](#redémarrage-du-serveur)
10. [Configs pré-établies](#configs-pré-établies)
11. [Mise à jour](#mise-à-jour)
12. [Sauvegarde](#sauvegarde)
13. [Migration depuis la V1 (MariaDB)](#migration-depuis-la-v1-mariadb)
14. [Variables d'environnement](#variables-denvironnement)
15. [Rôles et comptes](#rôles-et-comptes)
16. [Sécurité](#sécurité)

---

## Windows (appli prête à l'emploi)

1. Télécharger `BeamMP-Panel-<version>-win64.zip` dans la
   [dernière release](https://github.com/Zyphro3D/BeamMP-web/releases/latest).
2. Le décompresser où vous voulez, puis double-cliquer sur
   **« Lancer BeamMP Panel.bat »** : la page s'ouvre dans le navigateur.
   (Alerte Windows : « Debloquer si alerte Windows.bat », ou « Informations
   complémentaires » → « Exécuter quand même ».)
3. L'assistant demande le dossier du serveur BeamMP — il peut télécharger
   BeamMP-Server pour vous —, la clé d'authentification BeamMP
   ([accounts.beammp.com/app/keymaster](https://accounts.beammp.com/app/keymaster), obligatoire : le
   serveur ne démarre pas sans) et votre compte administrateur.

Ensuite :
- le panel **démarre BeamMP-Server**, le **relance s'il plante** (5 fois
  maximum en 10 min) et l'arrête avec lui ; boutons Démarrer / Arrêter /
  Redémarrer dans *Configuration* ;
- **mise à jour du serveur BeamMP** depuis la release officielle (empreinte
  vérifiée, retour à l'ancien exécutable s'il ne démarre pas) ;
- **mise à jour du panel** en un clic (*Configuration* → *Mise à jour du
  panel*) : manifeste signé Ed25519 publié avec chaque release, paquet de
  quelques centaines de Ko, et si la nouvelle version ne démarre pas, la
  précédente revient au lancement suivant (et la version fautive n'est plus
  proposée) ;
- **plusieurs serveurs** : bouton « Ajouter un serveur » dans *Serveurs*,
  chaque serveur ajouté a son dossier dans `%APPDATA%\BeamMP Panel\servers` ;
- si le port 3000 est déjà pris sur le PC, le panel prend le suivant libre et
  s'en souvient ;
- données dans `%APPDATA%\BeamMP Panel` (base, images, `settings.json`,
  journal `panel.log`), jamais touchées par une mise à jour.

Par défaut le panel n'écoute que sur ce PC (`http://127.0.0.1:3000`). Pour y
accéder depuis le réseau : `"host": "0.0.0.0"` dans `settings.json`, puis
relancer (et ouvrir le port dans le pare-feu Windows).

Testé sur Windows 10 (compte utilisateur sans droits d'administrateur).

---

## Prérequis (Linux, conteneurs)

- **Docker** (Engine 24+ et Compose v2) **ou Podman** (4.7+, avec Docker
  Compose v2, l'outil seul, sans Docker ; `podman-compose` n'est pas pris en
  charge) : `install.sh` propose d'installer ce qui manque
- systemd, accès root (`sudo`)
- Le serveur BeamMP sur la même machine : `install.sh` l'installe s'il n'y
  en a pas
- Linux sans conteneurs n'est pas pris en charge : sous Linux, le panneau
  tourne en conteneur ; sous Windows, utilisez l'appli ci-dessus.

### Choisir le moteur

Donnez-le au lancement : `--docker`, `--podman` ou `--portainer`.

| Mot | Ce que fait le script |
|---|---|
| `--docker` | Installe Docker s'il manque, construit et démarre la pile |
| `--podman` | Installe Podman s'il manque, construit et démarre la pile, sans démon |
| `--portainer` | **N'installe et ne démarre rien** : prépare les fichiers, puis vous déployez la pile depuis Portainer (ou toute autre interface posée sur Docker ou Podman) |

Sans aucun de ces mots, le script **reprend le moteur de l'installation déjà
en place** — une mise à jour ne change jamais de moteur — et, s'il n'y en a
pas, il pose la question. Avec `--yes` (ou en mise à jour lancée par le
panneau), il ne pose rien et prend ce qui est présent.

Les unités systemd de `quadlet/` sont l'autre façon de faire tourner la pile
sous Podman, sans compose : voir [quadlet/README.md](quadlet/README.md).

---

## Installation

### En une commande (recommandé, depuis la 3.3.0)

```bash
curl -fsSL https://raw.githubusercontent.com/Zyphro3D/BeamMP-web/HEAD/install.sh -o beammp-install.sh && sudo bash beammp-install.sh
```

Le script est téléchargé avant d'être lancé : `sudo` peut ainsi demander le mot
de passe, et vous pouvez le relire avant.

Le script fait tout ce qui est décrit plus bas à la main :

- télécharge la dernière release et vérifie sa **signature** (Ed25519, clé
  publique écrite dans le script) et l'empreinte SHA-256 de l'archive ;
- crée `.env` (droits 600) avec une clé de session et un mot de passe
  SuperAdmin aléatoires, affichés à la fin ;
- installe BeamMP-Server (binaire officiel, empreinte confirmée par GitHub) ;
- le fait tourner dans le conteneur **« jeu »** (voir
  [Plusieurs serveurs](#plusieurs-serveurs)) : ni service systemd, ni agent,
  ni règle sudo ;
- construit et démarre le panel, puis attend qu'il réponde ;
- pose l'unité `beammp-panel-update` : le bouton **Mettre à jour** du panel
  relance ce script sur l'hôte (voir [Mise à jour](#mise-à-jour)).

Options : `--dir DOSSIER` (défaut `/opt/beammp-panel`), `--server-dir DOSSIER`
(défaut `DOSSIER/beammp-server`), `--auth-key CLÉ` (clé du serveur sur
[accounts.beammp.com/app/keymaster](https://accounts.beammp.com/app/keymaster)), `--version vX.Y.Z`,
`--yes` (n'installe rien à la question près : prend le moteur présent),
`--docker` / `--podman` / `--portainer` (voir [Choisir le moteur](#choisir-le-moteur)).

Sans clé AuthKey, le panel fonctionne mais BeamMP-Server attend sa clé :
relancez-le avec `--auth-key VOTRE_CLÉ` (`sudo bash beammp-install.sh --auth-key VOTRE_CLÉ`).
Port à ouvrir vers la machine pour les joueurs : **30814 TCP+UDP**.

### Reprendre une installation faite à la main (git)

Relancez la commande avec le dossier existant :

```bash
curl -fsSL https://raw.githubusercontent.com/Zyphro3D/BeamMP-web/HEAD/install.sh -o beammp-install.sh
sudo bash beammp-install.sh --dir /opt/app-docker/beammp-panel --server-dir /chemin/de/BeamMP-Server
```

Le `.env`, la base (volume `app_data`), les mods, les services BeamMP et
l'unité de beammp-agent sont gardés tels quels (le passage au conteneur
« jeu » se fait ensuite par un bouton, voir
[Plusieurs serveurs](#plusieurs-serveurs)) ; seul le code du panel et de
l'agent est remplacé par celui de la release. Les fichiers du dossier sont
alors ceux de la release, plus ceux de git : n'utilisez plus `git pull` dans
ce dossier (les mises à jour passent par le bouton du panel ou la même
commande). Si vous aviez modifié `docker-compose.yml`, reportez vos
changements dans `docker-compose.override.yml` avant (sinon ils sont
remplacés).

> **Dossier d'installation appartenant à un utilisateur** — le script garde
> ce propriétaire, mais l'unité de mise à jour lance `DOSSIER/install.sh` **en
> root**, et Docker construit ce que contient le dossier : quiconque peut
> écrire dans ce dossier peut donc obtenir les droits root sur la machine.
> C'est sans effet si cet utilisateur est déjà administrateur (`sudo`, groupe
> `docker`) ; sinon, donnez le dossier à root
> (`sudo chown -R root:root DOSSIER`, en gardant `update/` à l'uid 1000).

### À la main

```bash
git clone <repo> beammp-panel
cd beammp-panel
cp .env.example .env
# Éditer .env (voir section ci-dessous)
```

Puis [beammp-agent](#redémarrage-du-serveur) et le [démarrage](#démarrage).
Le bouton **Mettre à jour** du panel n'est disponible qu'avec `install.sh`.

---

## Configuration `.env`

**Le fichier `.env` est facultatif depuis la 3.6.** Sans lui, le panneau démarre
et se règle tout seul :

- il fabrique sa clé de session dans `DATA_DIR/secret.key` au premier démarrage
  et la relit ensuite, donc les sessions survivent aux redémarrages ;
- il crée le compte `admin` et écrit son mot de passe dans
  `DATA_DIR/premier-acces.txt`, lisible par le seul propriétaire du fichier et
  retiré dès que ce mot de passe est changé depuis le panneau ;
- cinq réglages se changent ensuite depuis l'écran **Fichier d'installation** du
  panneau : `SERVER_DESCRIPTION`, `KOFI_URL`, `ALLOWED_ORIGIN`, `TRUST_PROXY`,
  `COOKIE_SECURE`. Ce qui est réglé là est rangé dans la base et **l'emporte** sur
  le `.env` ; le champ vidé rend la main au `.env`.

Restent dans l'environnement les valeurs que le panneau doit connaître **avant**
d'ouvrir sa base, ou au lancement du serveur web : `DATA_DIR`, `DB_PATH`, `HOST`,
`PORT`, et les chemins BeamMP ci-dessous.

**Variables conseillées si vous écrivez un `.env` :**

```env
# Clé secrète JWT — générer avec : openssl rand -hex 32
# Vide = le panneau fabrique la sienne. La valeur d'exemple du dépôt est refusée.
JWT_SECRET=

# Compte SuperAdmin créé si la base est vide
# Vides tous les deux = compte « admin », mot de passe dans premier-acces.txt
SUPERADMIN_USERNAME=admin
SUPERADMIN_PASSWORD=
```

**Chemins BeamMP — à adapter à votre installation :**

```env
# Linux
BEAMMP_RESOURCES_PATH=/home/user/BeamMP-Server/Resources
BEAMMP_LOG_DIR=/home/user/BeamMP-Server
BEAMMP_CONFIG_PATH=/home/user/BeamMP-Server/ServerConfig.toml

# Windows (Docker Desktop)
BEAMMP_RESOURCES_PATH=C:\Users\user\BeamMP-Server\Resources
BEAMMP_LOG_DIR=C:\Users\user\BeamMP-Server
BEAMMP_CONFIG_PATH=C:\Users\user\BeamMP-Server\ServerConfig.toml
```

> Ces chemins sont les chemins **hôte**. Docker les monte automatiquement
> en tant que volumes dans le conteneur (toujours sous `/beammp/...` côté container).
>
> `BEAMMP_LOG_DIR` pointe vers le **dossier** qui contient `Server.log`, pas
> vers le fichier lui-même : BeamMP-Server recrée ce fichier (renomme
> l'ancien en `Server.old.log`) à chaque démarrage plutôt que de le tronquer
> sur place, et un bind mount Docker sur un fichier unique resterait accroché
> à l'ancien inode — plus aucune écriture ne serait revue côté conteneur
> après un redémarrage du serveur. Monter le dossier évite ce piège.

**Si le panel est derrière un reverse proxy HTTPS :**

```env
COOKIE_SECURE=true
```

---

## Démarrage

```bash
# Premier démarrage / rebuild
docker compose up -d --build

# Redémarrer sans rebuild
docker compose up -d

# Voir les logs
docker compose logs -f app
```

---

## Premier démarrage

1. Ouvrir `http://localhost:3000` (ou votre domaine)
2. Se connecter avec le compte `SUPERADMIN_USERNAME` / `SUPERADMIN_PASSWORD` défini dans `.env`

> `SUPERADMIN_USERNAME` et `SUPERADMIN_PASSWORD` ne créent le compte **que si la base est vide**.
> Ils peuvent être supprimés du `.env` après le premier démarrage.

**Import des mods existants :**

Venir d'un serveur géré à la main : copier tous ses mods (`.zip`, `.pak`, sous-dossiers
acceptés) dans `Resources/import/` du serveur, puis **Scan & Import** (sidebar → Import →
« Run import »). Pour chaque fichier, le panel lit le nom (`info.json`), le type (véhicule,
carte, mod), l'image d'aperçu et les métadonnées, crée l'entrée en base et le range :
véhicules et mods actifs dans `Client/`, cartes rangées sauf celle de `Map =`
(ServerConfig.toml), qui devient la carte active. Un fichier dont le nom existe déjà, ou
illisible, reste dans `import/` avec la raison affichée ; rien n'est écrasé ni supprimé.
Les zips déjà posés dans `Client/`, `inactive_mod/` et `inactive_map/` sont pris aussi.
Les descriptions restent à écrire (carte de chaque mod).

**Images des mods/véhicules/cartes :**

- **Automatique** — à l'upload (formulaire simple ou Scan & Import), le panel cherche une
  image de prévisualisation dans l'archive (`preview.jpg`, `icon.png`, la texture par défaut
  d'un véhicule, une image sous `levels/<nom>/`…) et la génère en `.webp`. Aucune garantie
  de résultat : de nombreux mods ne fournissent pas d'image exploitable dans ce sens.
- **Manuelle** — l'icône image sur chaque carte (mods, véhicules, cartes) permet de choisir
  sa propre image à tout moment, y compris pour en remplacer une déjà présente.
- **Par défaut** — sans image (ni automatique ni manuelle), une icône générique par type
  (véhicule/mod/carte) s'affiche à la place.

---

## Reverse proxy HTTPS

Exemple avec **Caddy** :

```caddy
panel.mondomaine.com {
    reverse_proxy localhost:3000
}
```

Ajouter dans `.env` :

```env
COOKIE_SECURE=true
# Si frontend sur domaine différent du port par défaut :
# ALLOWED_ORIGIN=https://panel.mondomaine.com
```

Puis redémarrer : `docker compose up -d`

> **Note rate limiting Caddy :** Si vous utilisez un rate limit global sur `/api*`,
> le dashboard effectue plusieurs appels API au chargement et peut déclencher la limite.
> Appliquez le rate limit uniquement sur `/api/auth/login*`.
> Le backend gère déjà son propre rate limit sur cet endpoint (5 req/min).

---

## Plusieurs serveurs

Onglet *Serveurs* du tableau de bord, réservé au SuperAdmin : **Ajouter un
serveur** demande un nom, un port (le suivant libre est proposé) et une clé
AuthKey ([accounts.beammp.com/app/keymaster](https://accounts.beammp.com/app/keymaster), une clé par
serveur). Le serveur démarre aussitôt et apparaît partout dans le panel
(mods, cartes, joueurs, journal) et sur la page publique, qui liste tous les
serveurs. Rien n'est à écrire dans `.env` ni dans `docker-compose.yml`.

Port à ouvrir vers la machine pour chaque serveur ajouté : son port, en
**TCP+UDP**.

Le serveur de l'installation ne se retire pas. Un serveur ajouté, une fois
retiré, est arrêté puis son dossier est déplacé dans `servers/_archives/`
(nom du serveur + date) : mods et réglages restent récupérables, rien n'est
effacé, et son identifiant n'est jamais réutilisé.

### Sous Linux : le conteneur « jeu »

L'installation en une commande fait tourner tous les BeamMP-Server dans un
second conteneur, **« jeu »**, construit depuis la même image que le panel :

- réseau de l'hôte (les joueurs arrivent directement sur les ports de jeu) ;
- uid 1000, propriétaire des mods et de `ServerConfig.toml` ; aucun
  privilège, ni `docker.sock` ni sudo ;
- un seul exécutable BeamMP-Server (`DOSSIER/beammp-server/BeamMP-Server`),
  partagé par tous les serveurs ; sa mise à jour les relance tous ;
- serveurs ajoutés dans `DOSSIER/servers/<identifiant>/` ;
- piloté par le panel en HTTP avec un jeton (`BEAMMP_RUNNER_URL`,
  `BEAMMP_RUNNER_TOKEN`), en écoute sur la passerelle du réseau Docker
  du panel seulement ; il ne reçoit que des identifiants de serveur.

`install.sh` écrit lui-même `COMPOSE_PROFILES=jeu` et les variables
`BEAMMP_RUNNER_*` dans `.env`.

### Installation existante : bouton « Activer l'ajout de serveurs »

Une installation faite avant la 3.5.0 garde son service `beammp.service` et
beammp-agent après la mise à jour. Le bouton **Activer l'ajout de serveurs**
(onglet *Serveurs*, SuperAdmin) demande à `install.sh` de passer le serveur
dans le conteneur « jeu », sans changer de version :

1. le serveur est arrêté le temps du passage (moins d'une minute) ;
2. `beammp.service` et beammp-agent sont désactivés (rien n'est effacé ; le
   service reçoit un fichier `beammp-panel-jeu.conf` qui refuse un démarrage
   à la main, pour ne pas lancer deux fois le même serveur) ;
3. le serveur repart dans le conteneur, avec le même dossier, les mêmes mods
   et le même port.

Si le serveur ne repart pas, `install.sh` remet l'ancien service en marche
et la raison s'affiche au-dessus du bouton. Le passage est refusé, raison
affichée, quand le service ne lance pas `<dossier>/BeamMP-Server` sans option,
ne tourne pas sous l'uid 1000, ou quand le panel ne lit pas le
`ServerConfig.toml` de ce dossier. Une fois la cause corrigée, le bouton
relance le passage. Les installations à plusieurs serveurs
déclarés dans `.env` (`INSTANCES`) restent elles aussi sur leur
fonctionnement actuel.

> Les outils de l'hôte qui visaient `beammp.service` (redémarrage, journal
> `StandardOutput=append:…`, scripts de mise à jour du binaire) sont à
> adapter avant le passage : le serveur se pilote ensuite depuis le panel, et
> son journal est `DOSSIER_DU_SERVEUR/Server.log`.

Pour revenir en arrière : `docker compose stop jeu`, retirer
`COMPOSE_PROFILES=jeu` de `.env`, supprimer
`/etc/systemd/system/beammp.service.d/beammp-panel-jeu.conf`, puis
`systemctl daemon-reload` et `systemctl enable --now beammp beammp-agent`.
Les mods actifs sont alors des liens vers `/beammp/bibliotheque`, un chemin
du conteneur que le service de l'hôte ne voit pas (voir ci-dessous) :
remplacez-les d'abord par le zip lui-même, dans le dossier `Resources/Client`
du serveur :

```bash
for f in *.zip *.pak; do [ -L "$f" ] && cp --remove-destination "DOSSIER/bibliotheque/$f" "$f"; done
```

Les mods inactifs restent dans `DOSSIER/bibliotheque/`.

### Bibliothèque de mods

Avec le conteneur « jeu » (et dans l'appli Windows), les zips des mods,
véhicules et cartes sont rangés **une seule fois** dans
`DOSSIER/bibliotheque/`, pour tous les serveurs. Le dossier `Client/` d'un
serveur ne contient qu'un lien par mod actif sur ce serveur :

- désactiver un mod retire son lien, le zip reste dans la bibliothèque ;
- **Ajouter** → section *Bibliothèque de mods* : un zip déjà envoyé s'ajoute
  à un autre serveur sans être renvoyé ni recopié (une carte arrive rangée si
  le serveur en a déjà une active) ; renvoyer le même fichier sur un second
  serveur est refusé ;
- retirer un mod d'un serveur garde le zip tant qu'un autre serveur
  l'utilise ; un serveur archivé garde aussi les siens, jusqu'à leur
  suppression depuis la bibliothèque ;
- BeamNG.Earth reste propre à chaque serveur.

Au premier démarrage, le panel range dans la bibliothèque les zips encore
dans `Client/`, `inactive_mod/` et `inactive_map/` de chaque serveur. Deux
zips identiques n'en font plus qu'un ; deux zips différents portant le même
nom sont gardés tous les deux, le second renommé (`nom-2.zip`).

Sous Linux, les liens visent `/beammp/bibliotheque/…`, monté au même endroit
dans le panel et dans « jeu » : vus depuis l'hôte, ils semblent cassés, c'est
normal. **Sauvegardez `DOSSIER/bibliotheque/`** avec les dossiers des
serveurs : sans elle, les liens ne mènent plus à rien. Sous Windows, le lien
est un lien dur, ou une copie quand la bibliothèque et le dossier du serveur
sont sur deux disques différents.

### Installation à la main : instances déclarées dans `.env`

Sans le conteneur « jeu », le panel peut gérer plusieurs serveurs déclarés
dans `.env` (le bouton « Ajouter un serveur » est alors indisponible).

#### Configuration `.env`

```env
INSTANCES=main,event

INSTANCE_MAIN_NAME=Serveur Principal
INSTANCE_MAIN_SERVER_IP=1.2.3.4
INSTANCE_MAIN_SERVER_PORT=30814
INSTANCE_MAIN_BEAMMP_RESOURCES_PATH=/beammp/main/resources
INSTANCE_MAIN_BEAMMP_LOG_PATH=/beammp/main/logs/Server.log
INSTANCE_MAIN_BEAMMP_CONFIG_PATH=/beammp/main/ServerConfig.toml
INSTANCE_MAIN_AGENT_SERVICE=beammp-main.service

INSTANCE_EVENT_NAME=Serveur Évènement
INSTANCE_EVENT_SERVER_IP=1.2.3.4
INSTANCE_EVENT_SERVER_PORT=30815
INSTANCE_EVENT_BEAMMP_RESOURCES_PATH=/beammp/event/resources
INSTANCE_EVENT_BEAMMP_LOG_PATH=/beammp/event/logs/Server.log
INSTANCE_EVENT_BEAMMP_CONFIG_PATH=/beammp/event/ServerConfig.toml
INSTANCE_EVENT_AGENT_SERVICE=beammp-event.service
```

`BEAMMP_AGENT_URL`/`BEAMMP_AGENT_TOKEN` restent globaux (un seul agent par
hôte) — seul `AGENT_SERVICE` varie par instance, pour cibler le bon service
systemd au redémarrage.

#### Volumes `docker-compose.yml`

Ajouter un volume par instance sous `services.app.volumes` :

```yaml
volumes:
  - app_images:/app/images
  - /host/main/Resources:/beammp/main/resources
  - /host/main/ServerConfig.toml:/beammp/main/ServerConfig.toml
  - /host/event/Resources:/beammp/event/resources
  - /host/event/ServerConfig.toml:/beammp/event/ServerConfig.toml
  # Le DOSSIER contenant Server.log, jamais le fichier seul : BeamMP-Server le
  # recrée (renomme l'ancien en Server.old.log) à chaque démarrage plutôt que
  # de le tronquer sur place, et un bind mount Docker sur un fichier unique
  # reste accroché à l'ancien inode — voir la note sur BEAMMP_LOG_DIR plus
  # haut dans ce README.
  - /host/main/:/beammp/main/logs:ro
  - /host/event/:/beammp/event/logs:ro
```

---

## Redémarrage du serveur

Avec le conteneur « jeu » (installation en une commande, voir
[Plusieurs serveurs](#plusieurs-serveurs)), il n'y a rien à installer : le
panel démarre, arrête, redémarre et met à jour les serveurs lui-même. Cette
section concerne les installations faites à la main.

Le panel tourne en conteneur Docker et n'a pas accès à `systemctl` de l'hôte —
le bouton "Redémarrer le serveur" passe donc par **beammp-agent**, un petit
daemon Python (aucune dépendance) installé sur l'hôte, hors Docker.

### Installation

Les deux fichiers sont dans le dossier [`agent/`](./agent) du dépôt :

```bash
sudo mkdir -p /opt/beammp-agent
sudo cp agent/beammp-agent.py /opt/beammp-agent/
sudo cp agent/beammp-agent.service /etc/systemd/system/
sudo chmod +x /opt/beammp-agent/beammp-agent.py
```

L'agent tourne sous un utilisateur non-root (`User=` dans le unit) et
redémarre le serveur via `sudo systemctl restart <service>`. Autoriser
**uniquement** cette commande, pour ce(s) service(s) (`sudo visudo -f
/etc/sudoers.d/beammp-agent`) :

```
beammp ALL=(root) NOPASSWD: /usr/bin/systemctl restart beammp.service
```

Créer `/etc/beammp-agent.env` (**jamais** dans le unit file, qui est lisible
par tout le monde par défaut) :

```bash
sudo sh -c 'echo "RESTART_TOKEN=$(openssl rand -hex 32)" > /etc/beammp-agent.env'
sudo chmod 600 /etc/beammp-agent.env
sudo chown root:root /etc/beammp-agent.env
```

Éditer `/etc/systemd/system/beammp-agent.service` :

- `User` — l'utilisateur de la règle sudoers ci-dessus
- `ALLOWED_SERVICES` — nom(s) du/des service(s) systemd du serveur BeamMP
  (whitelist stricte, l'agent refuse tout service hors de cette liste)
- `AGENT_HOST` — **ne pas** utiliser `0.0.0.0` ni l'IP LAN de la machine.
  Utiliser l'IP de la passerelle du réseau Docker du projet
  (`docker network inspect beammp-panel_default` → `Gateway`, typiquement
  `172.18.0.1` ou `172.17.0.1`) : l'agent reste joignable depuis le
  conteneur du panel via sa route par défaut, mais injoignable depuis le
  réseau local.

```bash
sudo chmod 600 /etc/systemd/system/beammp-agent.service   # contient des infos internes, pas de secret
sudo systemctl daemon-reload
sudo systemctl enable --now beammp-agent
curl http://<AGENT_HOST>:4445/health   # depuis l'hôte, doit répondre {"ok": true, ...}
```

Renseigner dans le `.env` du panel :

```env
BEAMMP_AGENT_URL=http://172.18.0.1:4445
BEAMMP_AGENT_TOKEN=<le même RESTART_TOKEN que /etc/beammp-agent.env>
BEAMMP_AGENT_SERVICE=beammp.service
```

Sans ces trois variables, le bouton de redémarrage reste désactivé (tooltip
"Restart non configuré") plutôt que d'échouer au clic.

> Si le réseau Docker du projet est un jour supprimé et recréé
> (`docker compose down` puis `up`, pas un simple `restart`), l'IP de
> passerelle peut changer — revérifier `AGENT_HOST` et `BEAMMP_AGENT_URL`
> ensemble dans ce cas.

### Mise à jour du serveur BeamMP (binaire du jeu)

À ne pas confondre avec la mise à jour du panel lui-même (section suivante).
Un bouton dans *Configuration* télécharge et installe la dernière release
[BeamMP-Server](https://github.com/BeamMP/BeamMP-Server/releases) officielle
via beammp-agent, vérifie son empreinte sha256 (fournie par l'API GitHub)
avant toute installation, sauvegarde le binaire précédent
(`BeamMP-Server.bak-<timestamp>`, à supprimer manuellement une fois la mise
à jour confirmée stable), puis redémarre le service.

**Activation** (en plus de la config restart ci-dessus) :

1. Renseigner `BEAMMP_BINARY_PATH` dans `beammp-agent.service` (chemin vers
   l'exécutable `BeamMP-Server`) et `ReadWritePaths=<dossier du binaire>`
   dans la section `[Service]` (`ProtectSystem=strict` rend le reste du
   système en lecture seule pour l'agent — sans ça, l'installation échoue).
2. Dans le `.env` du panel, ajouter `BEAMMP_AGENT_ASSET` — le suffixe exact
   d'un asset de la page releases (ex. `debian.13.x86_64`, à déterminer via
   `uname -m` + `cat /etc/os-release` sur l'hôte).
3. `sudo systemctl daemon-reload && sudo systemctl restart beammp-agent`

Sans `BEAMMP_AGENT_ASSET`, le bloc "Mise à jour du serveur" n'apparaît pas
dans Configuration (redémarrage seul reste disponible, indépendamment).

---

## Configs pré-établies

Section *Configs* — bascule d'un scénario serveur à l'autre en un clic
(ex. "Soirée Muscle Cars" : tel jeu de véhicules + telle carte) au lieu de
cocher les mods un par un.

Une config = un nom + une liste de mods/véhicules à activer + une carte.
**Appliquer** une config :

1. Active exactement les mods/véhicules listés, désactive tout le reste
   (déplace les fichiers entre `Client/` et `inactive_mod/` comme le ferait
   une bascule manuelle).
2. Active la carte choisie (si renseignée) — même mécanisme que *Cartes*.
3. Redémarre le serveur automatiquement si beammp-agent est configuré
   (sinon : "redémarrage requis", comme le reste du panel).

Un mod/véhicule supprimé depuis la sauvegarde de la config est **ignoré
silencieusement** à l'application plutôt que de la rendre inutilisable — le
résultat affiché indique combien ont été ignorés.

Les configs restent éditables à tout moment (ajout/retrait d'éléments,
changement de carte, renommage) depuis l'icône crayon de chaque config.
Le bouton "Utiliser les actifs actuels" dans l'éditeur pré-remplit la
sélection avec l'état actif du moment — pratique pour créer une config à
partir d'une configuration déjà en place.

---

## Mise à jour

**Installé avec `install.sh`** : bouton **Mettre à jour** de la carte « Mise à
jour du panel » (Administration). Le panel ne fait que déposer une demande
dans `update/` ; l'hôte relance `install.sh`, qui revérifie la signature,
refuse toute version plus ancienne que celle en place, reconstruit le
conteneur et **revient à la version précédente** si le panel ne répond pas
dans la nouvelle. Journal : `DOSSIER/update.log`. Relancer la commande
d'installation fait la même chose à la main.

**Installé avec git** :

```bash
git pull
docker compose up -d --build
```

La base SQLite est conservée dans le volume `app_data` (`/app/data/panel.db`).
Le schéma se crée et se met à jour automatiquement au démarrage.

Voir [CHANGELOG.md](./CHANGELOG.md) pour le détail des versions.

> **Depuis la 1.3.0** — `TRUST_PROXY_HOPS` n'existe plus et est **ignoré
> silencieusement**. Derrière un reverse proxy,
> le remplacer par `TRUST_PROXY=<IP du proxy>` dans `.env`, sinon toutes les
> requêtes semblent venir du proxy et le rate-limit de login devient commun
> à tous les utilisateurs.

---

## Sauvegarde

Le volume `app_data` (base SQLite `panel.db`) est la seule copie des comptes,
joueurs connus, mods et configs — sans sauvegarde, sa perte est irréversible.
Les zips des mods sont, eux, dans `bibliotheque/` (conteneur « jeu ») ou dans
le dossier `Resources/` de chaque serveur : à sauvegarder aussi.

```bash
./scripts/backup-db.sh            # copie à chaud vers ./backups/, gardée 14 jours
./scripts/backup-db.sh /mnt/nas    # ou un dossier externe à l'hôte Docker
```

À planifier via cron sur l'hôte, avec un chemin absolu :

```cron
0 3 * * * /opt/app-docker/beammp-panel/scripts/backup-db.sh >> /opt/app-docker/beammp-panel/backup.log 2>&1
```

`scripts/backup-postgres.sh` (nom de la v2) est gardé et appelle
`backup-db.sh` : un cron existant continue de fonctionner tel quel.

Restauration :

```bash
docker compose stop app
gunzip -c backups/beammp-panel-20260101-030000.sqlite.gz > /tmp/panel.db
docker compose cp /tmp/panel.db app:/app/data/panel.db
docker compose start app
```

> Testez périodiquement une restauration réelle — une sauvegarde jamais restaurée n'est qu'une hypothèse.

---

## Passage de la v2 à la v3

Depuis le dossier d'une installation v2 en place :

```bash
git fetch origin && git show origin/main:scripts/upgrade-to-v3.sh | sh -s
```

Le script fait une sauvegarde `pg_dump` fraîche (avec la v2 encore en
marche), bascule le code, construit l'image, **importe la sauvegarde dans
SQLite** (comptes et mots de passe, joueurs connus, mods, configs, mêmes
identifiants), démarre la v3 et vérifie qu'elle répond. Avec le même
`JWT_SECRET`, les sessions ouvertes restent valides.

Le volume `postgres_data` n'est jamais supprimé. Retour arrière :

```bash
git checkout v2 && docker compose up -d --build
```

Import manuel (autre machine, autre sauvegarde) :

```bash
python -m beammp_panel.importer --dump backups/beammp-panel-XXXX.sql.gz --db data/panel.db
```

---

## Migration depuis la V1 (MariaDB)

> Ce script date de la v2 (il écrit dans PostgreSQL) : pour une installation
> V1, migrer d'abord vers la v2 (étiquette `v1.3.2`), puis passer en v3.

`scripts/migrate-v1-to-v2.mjs` reprend les données de l'ancien panel (PHP +
MariaDB) une fois les mods déjà enregistrés en V2 via **Scan & Import**.
Mode aperçu par défaut (aucune écriture sans `--apply`).

**Prérequis** — le site V1 (dossier contenant son `.env` et `DATA/images/` +
`DATA/descriptions/`) doit être accessible en lecture depuis la machine qui
lance le script, et sa base MariaDB démarrée et joignable (`DB_HOST`/
`DB_NAME`/`DB_USER`/`DB_PASSWORD` sont lus directement depuis le `.env` du
site V1, pas besoin de les ressaisir).

```bash
# Aperçu (rien n'est modifié)
node scripts/migrate-v1-to-v2.mjs --v1-root=/var/www/mon-ancien-site

# Application réelle
node scripts/migrate-v1-to-v2.mjs --v1-root=/var/www/mon-ancien-site --apply
```

### Ce qui est repris

| Donnée V1 | Effet côté V2 | Détail |
|---|---|---|
| Cartes officielles BeamNG (`map_officielle = 1`) | `mods` (nouvelle ligne, `is_official=true`) | Ces cartes du jeu de base (sans `.zip`) n'ont aucun chemin de création côté V2 en dehors de ce script — absentes du catalogue tant qu'elles n'ont pas été importées ainsi. Créées **inactives** ; jamais activées automatiquement. |
| Images (`beammp_Officiel.image`) | `mods.image` | Pour chaque mod déjà présent en V2 (même `filename`), l'image V1 **remplace** l'image actuelle (l'extraction automatique depuis le zip donne souvent un résultat de moins bonne qualité qu'une image choisie à la main). |
| Descriptions (`beammp_Officiel.description`) | `mods.description` | Ne **remplit que les descriptions V2 actuellement vides** (jamais d'écrasement — contrairement aux images, c'est du texte éditorial qui a pu être réécrit côté V2). Les descriptions V1 auto-générées ("Description non fournie.", "Description pour X") sont ignorées. |
| Joueurs (`beammp_users_Officiel`) | `known_players` | Fusionné avec les stats V2 existantes plutôt qu'écrasé : `connection_count`/temps de jeu s'additionnent (périodes disjointes avant/après bascule), les dates prennent la plus ancienne/récente des deux sources. Le rang (🥉🥈🥇💎, visible dans *Joueurs*) est recalculé automatiquement depuis `connection_count` — rien à migrer séparément. |
| Mods sans équivalent V2 | *(rapport seulement, aucune écriture)* | Un mod ne peut pas être recréé sans son `.zip` — le script liste ceux qui n'ont pas de ligne V2 correspondante, à traiter via **Scan & Import** si le fichier est toujours dans `Resources/`. |

**Non repris, volontairement** : les comptes admin V1 (`users`) — schéma de
mot de passe différent, et V2 a son propre flux de compte (demande +
approbation). Créer les comptes nécessaires depuis *Administration*.

**Idempotent** pour les images (une resynchronisation écrase avec la même
valeur) et les descriptions (ne touche jamais une ligne déjà remplie), mais
**pas** pour les joueurs si relancé avec les mêmes données V1 — la fusion
additionne les compteurs à chaque exécution. Ne lancer l'import joueurs
qu'une fois par site V1 source.

---

## Variables d'environnement

### Application

| Variable | Défaut | Obligatoire | Description |
|---|---|---|---|
| `APP_PORT` | `3000` | | Port d'écoute du panel (côté hôte — voir aussi `PORT` ci-dessous) |
| `JWT_SECRET` | fabriquée dans `DATA_DIR/secret.key` | | Clé secrète JWT — min 32 chars (`openssl rand -hex 32`). Vide = fabriquée au premier démarrage |
| `COOKIE_SECURE` | `false` | | Mettre `true` derrière un reverse proxy HTTPS. **Réglable dans le panneau** (écran Fichier d'installation) |
| `ALLOWED_ORIGIN` | — | | URL du panel pour CORS si domaine différent. **Réglable dans le panneau**, effet au redémarrage |
| `TRUST_PROXY` | — | | Adresse/CIDR du reverse proxy en amont (ex. `127.0.0.1`), ou `true`. Laisser vide si le panel est exposé directement — sinon le rate-limit de login peut être contourné en forgeant `X-Forwarded-For`. **Réglable dans le panneau**, effet au redémarrage |
| `SUPERADMIN_USERNAME` | `admin` | | Login du superadmin (premier démarrage uniquement) |
| `SUPERADMIN_PASSWORD` | tiré au sort | | Mot de passe min 8 chars (premier démarrage uniquement). Vide = tiré au sort et écrit dans `DATA_DIR/premier-acces.txt` |
| `PORT` | `3000` | | Avancé — port interne au conteneur. Ne pas confondre avec `APP_PORT` |
| `HOST` | `0.0.0.0` | | Adresse d'écoute |
| `DATA_DIR` | `/app/data` | | Dossier des données : base SQLite, images par défaut |
| `DB_PATH` | `DATA_DIR/panel.db` | | Chemin de la base SQLite |
| `IMAGES_PATH` | `/app/images` | | Images de mods |
| `INSTANCE_NAME` | `BeamMP Server` | | Nom affiché en mode instance unique |
| `TZ` | `Europe/Paris` | | Fuseau horaire de l'hôte (Docker) : BeamMP écrit `Server.log` en heure locale, le panel doit lire les mêmes heures |

### Base de données

SQLite, un seul fichier (`DB_PATH`) : rien à configurer. Les variables
`POSTGRES_*` de la v2 ne servent plus, sauf à l'outil d'import
(`--dsn`) ; elles peuvent rester dans le `.env`.

### Instance BeamMP

| Variable | Défaut | Description |
|---|---|---|
| `BEAMMP_SERVER_IP` | — | IP publique du serveur (statut temps réel) |
| `BEAMMP_SERVER_PORT` | — | Port UDP du serveur BeamMP |
| `BEAMMP_RESOURCES_PATH` | — | Chemin hôte vers `Resources/` |
| `BEAMMP_LOG_DIR` | — | Chemin hôte vers le **dossier** contenant `Server.log` (pas le fichier — voir note plus haut) |
| `BEAMMP_CONFIG_PATH` | — | Chemin hôte vers `ServerConfig.toml` |
| `BEAMMP_INFO_HOST` | `host.docker.internal` | Hôte interrogé en direct sur le port de jeu (`BEAMMP_SERVER_PORT`, défaut 30814) pour le statut : joueurs, carte, mods, même en serveur privé. Vide = désactivé |
| `BEAMMP_API_HOST` | `localhost` | Host de l'API HTTP BeamMP (optionnel) |
| `BEAMMP_API_PORT` | `4444` | Port de l'API HTTP BeamMP |

### Conteneur « jeu » (écrites par `install.sh`)

| Variable | Défaut | Description |
|---|---|---|
| `COMPOSE_PROFILES` | — | `jeu` démarre le conteneur « jeu » avec le panel |
| `BEAMMP_RUNNER_URL` | — | Adresse du conteneur « jeu » vue du panel (passerelle du réseau Docker) |
| `BEAMMP_RUNNER_TOKEN` | — | Jeton partagé entre le panel et le conteneur « jeu » |
| `BEAMMP_RUNNER_BIND` | `127.0.0.1` | Adresse d'écoute du conteneur « jeu » (passerelle Docker, jamais l'IP LAN) |
| `BEAMMP_RUNNER_PORT` | `3010` | Port d'écoute du conteneur « jeu » |

### Agent de redémarrage (optionnel — voir [Redémarrage du serveur](#redémarrage-du-serveur))

| Variable | Défaut | Description |
|---|---|---|
| `BEAMMP_AGENT_URL` | — | URL de beammp-agent sur l'hôte (IP de la passerelle Docker, pas `0.0.0.0`/IP LAN) |
| `BEAMMP_AGENT_TOKEN` | — | Doit correspondre à `RESTART_TOKEN` dans `/etc/beammp-agent.env` |
| `BEAMMP_AGENT_SERVICE` | — | Nom du service systemd à redémarrer (doit être dans `ALLOWED_SERVICES` côté agent) |
| `BEAMMP_AGENT_ASSET` | — | Suffixe de l'asset BeamMP-Server à installer (ex. `debian.13.x86_64`) — active la [mise à jour du binaire](#mise-à-jour-du-serveur-beammp-binaire-du-jeu) |

Côté hôte, l'agent lit `RESTART_TOKEN` (dans `/etc/beammp-agent.env`),
`ALLOWED_SERVICES`, `AGENT_HOST`, `AGENT_PORT` (défaut `4445`) et
`BEAMMP_BINARY_PATH` (dans le unit systemd).

### Discord (optionnel)

Le plus simple : **Configuration → Discord** dans le panel (superadmin). On y
colle un webhook par salon et par serveur, on le teste, et on peut réécrire le
texte de chaque message (variables entre accolades, ex. `{player}`, `{map}`).
Un champ vide reprend les variables ci-dessous, puis le texte par défaut.

| Variable | Défaut | Description |
|---|---|---|
| `DISCORD_WEBHOOK_URL` | — | Webhook global (fallback) |
| `DISCORD_WEBHOOK_RESTART` | — | Webhook redémarrages |
| `DISCORD_WEBHOOK_PLAYERS` | — | Webhook connexions joueurs |
| `DISCORD_WEBHOOK_MODS` | — | Webhook uploads mods et changements de carte |
| `DISCORD_SERVER_URL` | — | Lien invitation Discord dans le panel |
| `DISCORD_NOTIFY_JOIN` | `true` | Notifier connexions (avec rang par ancienneté — Bronze/Argent/Or/Platine) |
| `DISCORD_NOTIFY_LEAVE` | `true` | Notifier déconnexions |
| `DISCORD_NOTIFY_MOD_UPLOAD` | `true` | Notifier uploads de mods |
| `DISCORD_NOTIFY_MAP_CHANGE` | `true` | Notifier les changements de carte active |
| `DISCORD_NOTIFY_RESTART` | `true` | Notifier redémarrages, mises à jour et plantages |

### Public

| Variable | Description |
|---|---|
| `SERVER_DESCRIPTION` | Description affichée sur la page publique |
| `KOFI_URL` | Lien Ko-fi affiché dans le panel |

---

## Rôles et comptes

| Rôle | Permissions |
|---|---|
| `superadmin` | Tout — gestion utilisateurs, validation de comptes, réinitialisation de mot de passe, import |
| `admin` | Mods, maps, configuration, logs, cohérence BDD, import, redémarrage serveur |
| `moderator` | Consultation uniquement — pas d'accès aux logs serveur, aucune action de mutation |

Un changement de rôle ou une suppression de compte prend effet **immédiatement**
sur les sessions déjà ouvertes (le rôle est revérifié en base à chaque requête,
pas seulement lu depuis le cookie de session) — pas besoin d'attendre l'expiration
du cookie (7 jours) ni de déconnecter l'utilisateur.

### Création de compte joueur

1. Le joueur se connecte au serveur BeamMP → enregistré automatiquement
2. Il visite le panel → **"Demander un compte"** → saisit son pseudo BeamMP exact
3. Le SuperAdmin valide la demande dans *Administration* → définit un mot de passe initial.
   Le compte est créé en rôle `moderator` par défaut (moindre privilège) ;
   promotion en `admin` via une action explicite du SuperAdmin.
4. Le joueur peut se connecter

### Mot de passe

Tout utilisateur connecté peut changer son propre mot de passe via l'icône
clé à côté du bouton de déconnexion (mot de passe actuel requis).

Un SuperAdmin peut aussi réinitialiser le mot de passe de n'importe quel
compte existant depuis *Administration → Utilisateurs* (icône clé), sans
avoir à supprimer puis recréer le compte — utile en cas de perte, ou pour
fixer un mot de passe temporaire à un compte nouvellement créé.

---

## Sécurité

- Sessions httpOnly + SameSite=Strict (pas de token en localStorage), rôle
  revérifié en base à chaque requête (pas de session périmée après un
  changement de rôle ou une suppression de compte)
- Cookie `Secure` activé via `COOKIE_SECURE=true` derrière HTTPS
- Mots de passe bcrypt coût 12 — migration transparente depuis les anciens hashes scrypt
- Uploads validés par magic bytes (signature ZIP `PK\x03\x04`)
- Conteneur non-root (UID 1000)
- Headers de sécurité identiques à la v2 (CSP sans `unsafe-inline` sur les scripts,
  X-Frame-Options, nosniff…)
- Rate limiting par IP : `/api/auth/login` et `/api/auth/request-account`
  (5 req/min chacun), redémarrage serveur (3 req/min) — voir `TRUST_PROXY`
  si le panel est derrière un reverse proxy, sinon le rate-limit reste basé
  sur l'IP directe
- Toutes les opérations fichier (upload, cohérence, import) sanitisent les
  noms de fichiers et vérifient que le chemin résolu reste dans le dossier attendu
- beammp-agent (redémarrage) : token dans un fichier dédié en 600 (jamais dans
  le unit systemd, lisible par défaut), lié à l'IP de la passerelle Docker du
  projet (pas `0.0.0.0` ni l'IP LAN), aucun endpoint fichier exposé au-delà
  du strict nécessaire

---

## Soutenir le projet

Le panel est développé sur le temps libre, distribué gratuitement et maintenu activement.
Si vous l'utilisez pour votre serveur ou votre communauté, le soutien sur Patreon aide à financer les prochaines fonctionnalités.

<a href="https://patreon.com/Zyphro"><strong>Soutenir Zyphro sur Patreon</strong></a>

---

## Licence

[Elastic License 2.0](LICENSE) — vous pouvez utiliser, copier, modifier et redistribuer le panneau, y compris pour une communauté ou un club qui encaisse des inscriptions. Il est interdit de le proposer à des tiers comme service hébergé ou géré et de retirer les mentions de licence. © 2026 Florian Praturlon. Même licence que [AC EVO Server Panel](https://github.com/Zyphro3D/pannel-ac-evo-server).
