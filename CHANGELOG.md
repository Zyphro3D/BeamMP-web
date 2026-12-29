# Changelog

Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.0.0/).
`X-BeamMP-Panel-Version` (header HTTP sur chaque réponse API) reflète la
dernière entrée de ce fichier.

## [3.6.5] — 2026-12-29

### Corrigé

- Configuration du serveur, avec plusieurs serveurs : une clé AuthKey (ou un autre réglage) saisie pour un
  serveur restait dans le champ en passant à un autre, et y était écrite à l'enregistrement suivant. Les deux
  serveurs finissaient sur la même clé et l'un disparaissait de la liste publique. L'écran repart maintenant
  de zéro à chaque changement de serveur, et le champ de la clé se vide après l'enregistrement.
- Même remise à zéro pour les écrans Cartes, Presets, Console, Cohérence, Import et BeamNG.Earth.

## [3.6.4] — 2026-12-29

### Corrigé

- Deux serveurs sur la même clé AuthKey : le panel refuse une clé déjà utilisée par un autre de ses
  serveurs, à l'ajout comme dans « Configuration du serveur ». BeamMP n'affiche qu'un serveur par clé :
  avec la même clé, l'un des deux disparaissait de la liste publique sans aucune erreur dans son journal.
- Cartes : quand `Map =` de ServerConfig.toml désigne une carte que le panel ne connaît pas (ligne
  modifiée à la main), l'écran « Cartes » n'affiche plus l'ancienne carte comme active. Elle peut être
  réactivée d'un clic.
- BeamNG.Earth sous Docker ou Podman : le serveur n'apparaissait pas dans la liste des serveurs
  BeamNG.Earth. L'image du conteneur n'avait pas `curl`, dont le plugin se sert pour s'annoncer.
- Configuration du serveur : une clé AuthKey mal formée, un nombre de places ou de voitures illisible ou
  négatif sont refusés avec un message, au lieu d'être écrits tels quels ou remplacés par 0.
- Cartes : activer une carte dont le fichier a disparu, ou quand ServerConfig.toml est vide, est refusé
  avec un message. Avant, l'activation « réussissait » et le serveur pointait sur une carte introuvable.
- Cartes : si le déplacement des fichiers échoue en cours d'activation (disque plein, droits), le panel
  remet la carte précédente au lieu de rester à moitié changé.
- Journaux : l'adresse du webhook Discord n'est plus écrite dans les journaux du conteneur à chaque
  notification. Si vos journaux ont été partagés, régénérez le webhook dans Discord.

## [3.6.3] — 2026-12-27

### Ajouté

- Discord : la langue des messages publiés (français ou anglais) se choisit dans « Configuration du
  serveur ». Elle reste le français tant que vous n'y touchez pas ; vos textes personnalisés ne changent pas.

### Corrigé

- Panel dans une autre langue que le français : les messages d'erreur, l'écran « Installation », l'ajout
  d'un serveur, le contrôle de cohérence et la vérification des sauvegardes restaient en français. Ils
  s'affichent en anglais. Les alertes de clé AuthKey, le journal d'audit, les tailles (MB, GB) et les
  puissances (hp, PS…) suivent la langue choisie.
- Mods : l'interrupteur et les boutons des cartes ne sont plus coupés sur le bord droit.
- Configuration du serveur : les champs et la palette de couleurs ne dépassent plus du bord de la carte
  « Le serveur de jeu » sur un écran de 1920 px.
- Sauvegarde : « 1 archive » s'écrit au singulier.

## [3.6.2] — 2026-12-26

### Modifié

- Mise à jour du panel : quand une nouvelle version existe, un avis s'affiche en haut de tous les écrans,
  avec le bouton d'installation et un lien vers les nouveautés. Le bloc était caché sous les logs, dans
  « Configuration du serveur » ; il est maintenant en haut de cet écran, avec le bouton « Vérifier ».

### Corrigé

- Le panel cherche les nouvelles versions au démarrage puis toutes les 6 heures. Il ne le faisait qu'au
  démarrage : un panel allumé depuis des jours ne voyait pas les versions sorties entre-temps.

## [3.6.1] — 2026-12-26

### Corrigé

- Appli Windows, premier lancement : le bouton « Terminer » de l'assistant n'affiche plus « Internal
  Server Error », et le serveur BeamMP démarre aussitôt. En 3.6.0, les réglages étaient enregistrés
  mais le serveur ne démarrait qu'après avoir relancé le panel.

### Modifié

- Langue du panel à la première ouverture : celle du navigateur si le panel la parle, sinon l'anglais
  (c'était toujours le français). Le choix fait ensuite dans le panel reste gardé. La page annonce aussi
  sa vraie langue : le navigateur ne propose plus de « traduire depuis le français » un panel en anglais.
- Installation sous Linux : `install.sh` parle anglais ou français. Il prend la langue de la machine
  (anglais si elle n'est pas en français), et `--lang fr` ou `--lang en` l'impose. Questions, messages,
  erreurs et écran final sont traduits ; l'écran final n'affiche plus les deux langues à la fois.

## [3.6.0] — 2026-12-21

### À lire avant la mise à jour

- Il n'y a plus que deux rôles : super-admin (machine, ports, comptes) et admin (jeu, mods, joueurs).
  **Un compte « modérateur » devient admin** et gagne donc des droits : vérifiez vos comptes avant de
  mettre à jour, et supprimez ceux qui ne doivent pas en avoir. Chaque compte changé est nommé dans le
  journal du panneau.
- Le formulaire public « demander un compte » disparaît : un super-admin crée les comptes.

### Ajouté

- Modération en jeu : l'écran Console montre le chat, parle aux joueurs, expulse un joueur ou le
  bloque. Un joueur bloqué est refusé à la connexion et voit la raison. Un super-admin pose le greffon
  ZyphroConsole depuis cet écran ; il se charge au redémarrage du serveur de jeu.
- Nouveaux écrans : vue d'ensemble des serveurs, journaux du panneau et du jeu avec filtres, fiche
  joueur, journal des actions des administrateurs, sauvegarde et restauration.
- Recherche Ctrl+K : elle trouve aussi les réglages, par leur nom.
- Premier démarrage sans fichier `.env` : le panneau crée sa clé de session et un compte « admin » avec
  un mot de passe tiré au sort. Un `.env` déjà en place garde la priorité.
- Cartes : bouton « Carte du jeu » pour mettre sur un serveur une carte livrée avec BeamNG
  (West Coast USA, Utah, Italy…), sans fichier à envoyer. Le champ suggère les cartes connues et
  accepte n'importe quel autre nom de niveau. (#5078)
- Installation : le moteur de conteneurs se choisit au lancement — `--docker`, `--podman` ou
  `--portainer`. Sans l'un de ces mots, `install.sh` reprend le moteur de l'installation déjà en
  place (une mise à jour ne change jamais de moteur) et, s'il n'y en a pas, il pose la question.
  Podman s'installe comme Docker s'il manque, avec Docker Compose v2 (l'outil seul, sans Docker).
  `podman-compose` n'est pas utilisé : il garde l'ancien panneau quand seule son image a changé.
- Podman : le panneau et le conteneur « jeu » s'installent sur une machine sans Docker, y compris
  dans un conteneur LXC non privilégié, et reviennent seuls après un redémarrage de la machine.
- Installation : `--portainer` n'installe et ne démarre rien. Les fichiers sont préparés, puis le
  script s'arrête en indiquant la pile à déployer depuis Portainer — deux outils qui pilotent les
  mêmes conteneurs se gêneraient. Le mot est refusé avec `--from-panel` : le bouton de mise à jour
  du panneau attend une pile réellement déployée.

### Modifié

- Interface refaite : nouvelle charte, pleine largeur, menu commun à tous les écrans, boutons plus
  grands sur téléphone.
- Réglages : noms en clair, réglages avancés repliés, et ce que le panneau ne peut pas changer est
  affiché en lecture seule.
- Les 8 langues sont complètes.

### Corrigé

- BeamNG.Earth : le numéro de version affiché suit toujours le fichier installé.
- Écran Serveurs : plus de page blanche quand la réponse du serveur est incomplète.

## [3.5.2] — 2026-12-01

### Sécurité

- Installation : quand Docker manque, `install.sh` l'installe depuis le dépôt officiel de Docker
  (apt sur Debian, Ubuntu et dérivées ; dnf sur Fedora, RHEL, Rocky, Alma), après avoir contrôlé
  l'empreinte de sa clé de signature. Il ne télécharge plus de script pour l'exécuter en root
  (`curl get.docker.com | sh`). Autres systèmes : lien vers la doc d'installation de Docker.
- Interface : react-router et react-router-dom passent en 7.18.7 (correctifs de sécurité de
  gravité modérée sur la validation des URL et des chemins).

### Ajouts

- Admin : bouton « Créer un compte » (nom, mot de passe initial, rôle), sans attendre la demande
  d'un joueur déjà vu sur le serveur.
- Cartes : sur un serveur qui n'a pas BeamNG.Earth (serveur ajouté depuis le panel), un bouton
  l'installe depuis sa dernière release. Il arrive dans la liste comme carte inactive, à activer
  comme les autres.

### Corrections

- Cohérence : un zip rangé dans le dossier inactif de l'autre type (une carte dans `inactive_mod/`,
  ou l'inverse) n'est plus signalé « introuvable » ; activer ou ranger le mod le retrouve aussi.
- Linux : une mise à jour du panel ne retire plus les droits d'écriture donnés par l'admin
  (ACL) sur `servers/` et `bibliotheque/`.
- Interface : le nom de serveur proposé à l'installation suit la langue choisie.
- Déconnexion : l'utilisateur gardé par le navigateur est oublié dès que la
  déconnexion est demandée, même si le serveur ne répond pas. La page publique
  demande au serveur (`GET /api/auth/me`) si la session vit encore : après une
  déconnexion faite ailleurs (autre onglet, autre appareil, révocation), elle
  ne se croit plus connectée.
- Linux : la mise à jour depuis le panel ne reste plus bloquée sur « Téléchargement ».
  Sa sauvegarde de retour arrière ne prend plus que le code : les mods de `servers/`
  et de `bibliotheque/` n'y sont plus compressés (une heure avec un gros catalogue),
  et un retour arrière ne réécrit plus d'anciennes copies par-dessus les mods ajoutés
  entre-temps. Les téléchargements de l'installation ont un délai maximal.

## [3.5.1] — 2026-11-29

### Modifications

- Migration d'un serveur géré à la main : un dossier d'arrivée `Resources/import/`
  (créé par l'installation, au démarrage et à l'ajout d'un serveur). On y copie
  tous ses mods, sous-dossiers compris ; « Run import » crée chaque entrée (nom,
  type, image, métadonnées) et range chaque fichier à sa place. Un nom déjà pris
  ou une archive illisible reste dans `import/`, rien n'est écrasé. Le rapport dit
  pourquoi une ligne est ignorée ou en erreur, dans la langue du panel.
- Nom des mods importés : le titre du dépôt BeamNG ou de la carte quand l'archive
  le contient, sinon un nom de fichier lisible (« Earthng Midi Pyrenees Area » au
  lieu de « earthng midi pyrenees area ad2d14f1cdeab8da »).
- La page Scan & Import liste les plugins Lua du serveur (`Resources/Server/`), en
  lecture seule : ceux d'un ancien serveur se copient tels quels.
- La police du panel (Archivo) est servie par le panel lui-même : plus aucun appel
  à Google Fonts, ni depuis la page publique ni depuis l'administration.

### Corrections

- Cohérence : « Corriger » (et « Tout corriger ») sur un fichier orphelin l'importe
  au lieu de le supprimer. Un serveur géré à la main garde tous ses mods ; une
  archive illisible est signalée et laissée en place.
- Scan & Import prend aussi les fichiers `.pak`, comme l'envoi.
- Scan & Import suit `Map =` de ServerConfig.toml : quand un serveur géré à la main
  a plusieurs cartes dans Client/, seule celle de la configuration reste active,
  les autres sont rangées (les joueurs ne les téléchargent plus).
- Les miniatures des aperçus dont le nom contient une virgule, une espace ou un
  accent (« Cote_Est,_USA.webp ») s'affichent à nouveau sur la page publique et
  dans le catalogue, au lieu d'une image cassée.

## [3.5.0] — 2026-11-28

### Plusieurs serveurs

- **Bouton « Ajouter un serveur »** (onglet *Serveurs*, SuperAdmin) : un nom,
  un port (le suivant libre est proposé) et une clé AuthKey, et le serveur
  démarre aussitôt, sans rien écrire dans `.env`. Il apparaît partout dans le
  panel et sur la page publique, qui liste tous les serveurs. Linux et Windows.
- **Retrait sans perte** : un serveur ajouté puis retiré est arrêté, et son
  dossier (mods, réglages) est rangé dans `servers/_archives/`, jamais effacé.
- **Linux : conteneur « jeu »** : les BeamMP-Server tournent dans un second
  conteneur (réseau de l'hôte, uid 1000, sans privilège, ni `docker.sock` ni
  sudo), avec un seul exécutable pour tous. Une installation neuve n'a plus de
  service systemd, d'agent ni de règle sudo.
- **Installation existante** : après la mise à jour, le bouton « Activer
  l'ajout de serveurs » passe le serveur dans le conteneur, avec le même
  dossier, les mêmes mods et le même port. L'ancien service est désactivé
  (rien n'est effacé) et revient tout seul si le serveur ne repart pas ; la
  raison d'un refus s'affiche au-dessus du bouton, qui reste là pour réessayer
  une fois la cause corrigée. Voir le README, section *Plusieurs serveurs*.
- **Bibliothèque de mods commune** : chaque zip (mod, véhicule, carte) est
  rangé une seule fois pour tous les serveurs, et ajouté à un autre serveur en
  un clic, sans le renvoyer. Un mod désactivé reste dans la bibliothèque ; un
  zip n'est effacé que lorsque plus aucun serveur ne l'utilise. Les mods
  existants y sont rangés au premier démarrage (doublons exacts fusionnés).
  Active quand le panel fait tourner les serveurs lui-même (conteneur « jeu »
  ou Windows) ; BeamNG.Earth reste propre à chaque serveur.
- **Chaque serveur garde ses réglages** : configuration, mods actifs, carte,
  préréglages, joueurs connus, Discord et BeamNG.Earth se choisissent par la
  liste déroulante en haut du tableau de bord.

### Corrections

- **Accueil public** : la carte « Active map » montre la carte que le serveur
  charge vraiment (`Map =`). Quand il tourne sur un niveau qui n'est pas une
  carte du panel (BeamNG.Earth), l'ancienne carte n'est plus affichée à tort.
- **Cohérence** : `mods.json` (écrit par BeamMP-Server) et la copie de retour
  arrière de BeamNG.Earth ne sont plus signalés comme orphelins dans `Client/`
  (« Corriger » les aurait supprimés, et Earth aurait perdu son retour arrière).
- **Barre latérale** : la vraie version du panel (`/api/info` la donne) au lieu
  de « BeamMP-Web v2 » écrit en dur.
- **Activité récente** : les messages suivent la langue choisie (8 langues) ;
  le serveur joint à chaque événement ses valeurs (joueur, carte, version…),
  le texte français reste en secours pour les anciens événements.

### Mise à jour du serveur BeamMP

- **Canal au choix** (Configuration → Mise à jour du serveur) : **Stable** (par
  défaut, comme avant), **Préversion** (la plus récente, préversions comprises,
  pour tester ce que BeamMP prépare) ou **Version précise** (n'importe quelle
  release installable de la liste, y compris plus ancienne : le bouton devient
  « Revenir à vX »). Le choix est gardé par instance ; les brouillons et les
  releases sans binaire pour ce système ne sont jamais proposés, et l'empreinte
  sha256 reste vérifiée comme avant.

### Cartes

- **Le niveau est lu dans le zip** : à l'ajout d'une carte, le champ « identifiant »
  peut rester vide, le panel lit `levels/<nom>/` dans le zip. Au démarrage, les
  cartes déjà enregistrées sans identifiant le reçoivent de la même façon.
- **BeamNG.Earth est une carte du panel** : il apparaît dans la liste des cartes
  dès qu'il est installé. Activer une autre carte range son zip (`inactive_map/`)
  et son plugin serveur (`inactive_plugins/`), que BeamMP ne charge plus ; le
  réactiver les remet. La section BeamNG.Earth ne s'affiche que quand il est la
  carte active ; rangé, ses réglages, ses packs et sa version restent intacts.
  Il ne se supprime pas depuis la liste.
- **Changement de carte** : tous les zips de cartes restés dans `Client/` sont
  rangés, même ceux que la base ne croyait plus actifs (les joueurs les
  téléchargeaient pour rien).
- **« Activer » marche toujours** : la carte est désignée par son id (deux zips
  du même niveau ne sont plus confondus). Un identifiant absent ou faux est repris
  du zip ; un pack à plusieurs niveaux propose le choix ; un zip sans niveau dit
  pourquoi. Avant, le clic ne faisait rien.

### Performances de la page publique

- **Miniatures des grilles** : les cartes de mods et le catalogue chargent un
  aperçu réduit à 400 px de large (`/images/thumb/<nom>`, fabriqué une fois et
  gardé dans `images/.thumbs`), au lieu de l'image entière (jusqu'à 70 Ko pour
  une vignette). Les images hors de l'écran se chargent à l'approche.
- **Cache du navigateur** : les fichiers du build (`/assets/`, nom à empreinte)
  sont gardés un an, les aperçus une semaine ; la page d'entrée est toujours
  relue, si bien qu'une nouvelle version s'affiche tout de suite.
- **CSP derrière Cloudflare** : un jeton aléatoire (`nonce`) différent à chaque
  réponse est ajouté à `script-src`. Le script de détection des robots que
  Cloudflare injecte n'est plus bloqué en console ; aucun script inline n'est
  autorisé pour autant.

## [3.4.0] — 2026-11-24

### BeamNG.Earth

- **Nouvelle section « BeamNG.Earth »** (admins, visible quand le plugin est
  installé dans `Resources/Server/BeamNGEarth`) : heure (réelle ou fixe, avec
  son écoulement), météo, liste BeamNG.Earth, taille et débit du stock partagé,
  distance de regroupement. Le panel écrit `settings.json` à côté du plugin,
  qui l'applique en 2 secondes sans redémarrage ; `main.lua` n'est jamais
  modifié, une mise à jour du plugin garde donc les réglages. Seules les
  valeurs différentes de celles du plugin sont écrites.
- **État du plugin** lu dans `state.json` : en marche ou non, temps de
  fonctionnement, joueurs dans le monde, avertissements du plugin sur les
  réglages.
- **Où les joueurs trouvent le serveur** : liste BeamNG.Earth, liste publique
  BeamMP ou connexion directe, avec l'explication de « Serveur privé », qui
  change de sens avec BeamNG.Earth.
- **Stock partagé** : taille, nombre d'éléments, échanges avec les joueurs, et
  bouton « Vider le stock ». C'est le plugin qui vide le stock, à la demande
  du panel, pour que son index reste juste.
- **Packs compilés** (`bake/*.bnge`) : liste avec la zone, la date et le
  nombre d'éléments, signalement des packs illisibles ou pas encore servis,
  ajout (en-tête vérifié, pas d'écrasement) et retrait ; le plugin relit ses
  packs dans les 2 secondes. Un gros pack (plus de 100 Mo, limite du proxy
  Cloudflare) se copie dans `bake/`, puis le bouton « Relire les packs ».
- **Assistant de partage** : interrupteur (1 processus de calcul) ;
  état lu chez son superviseur (en marche, mémoire, données de carte, dernier
  arrêt, dernières lignes du journal). Le panel écrit seulement `helper.json` :
  aucun droit en plus. Demande le rôle Ansible `bnge-helper` sur l'hôte.
- **Version et mise à jour** : version du mod installé (lue dans
  `beamng_earth.zip`) et dernière release du fork ; « Installer » télécharge
  le zip serveur de la release, vérifie son empreinte sha256 (donnée par
  GitHub : sans elle, rien n'est installé) et la version qu'il contient, puis
  remplace le mod et le plugin en gardant la version précédente (bouton de
  retour arrière). Réglages, stock et packs restent ; le panel propose ensuite
  le redémarrage. Dépôt des releases : `EARTH_RELEASES_REPO`
  (`Zyphro3D/BeamNG.Earth` par défaut). L'assistant de partage signale une
  version différente de celle du mod.
- **Carte des joueurs en direct** (admins seulement : la position d'un joueur
  lui appartient) : flèches orientées selon le cap, cadrage automatique sur
  les joueurs, zoom et déplacement, liste avec coordonnées et temps de jeu.
  Fond OpenStreetMap relayé et gardé 14 jours par le panel (la CSP n'autorise
  que ses propres images), sans nouvelle dépendance.
- Section traduite dans les 8 langues du panel.
- Demande un plugin BeamNG.Earth qui lit `settings.json` (fork Zyphro3D,
  24/11/2026) ; avec un plugin plus ancien, la page le signale et n'écrit rien.

## [3.3.3] — 2026-11-20

### Carte active

- **La carte affichée suit `ServerConfig.toml`** : après un `Map =` changé hors
  du panel (fichier édité à la main, carte déposée dans `Client/`), le statut
  et les messages Discord gardaient l'ancienne carte. La carte du fichier fait
  désormais foi ; la liste des cartes se réaligne quand la carte est connue du
  panel, sinon son identifiant de niveau s'affiche.

## [3.3.2] — 2026-11-20

### Changement de carte et de config sous Docker

- **Changer de carte ou modifier la config échouait sous Docker** (« internal
  error ») : `ServerConfig.toml` est monté seul dans le conteneur et ne peut
  pas être remplacé par renommage (`EBUSY`). Le panel réécrit désormais le
  fichier sur place dans ce cas, après avoir préparé le contenu complet.
- Un changement de carte écrit d'abord la config : en cas d'échec, ni la base
  ni les fichiers ne bougent (avant, la nouvelle carte passait active en base
  et l'ancienne était rangée, avec `Map =` resté sur l'ancienne).
- **Import depuis le disque** : une carte posée à la main dans `Client/` reçoit
  son identifiant de niveau (`map_id`) et peut être activée. Relancer l'import
  complète les cartes déjà importées sans identifiant.
- Activer une carte range toutes les autres cartes actives, pas seulement la
  première.

## [3.3.1] — 2026-10-29

### Messages Discord revus

- Le nom du serveur passe en en-tête de chaque message (utile avec plusieurs
  serveurs) et l'heure est celle de Discord, affichée dans le fuseau de chaque
  lecteur.
- Arrivées et départs tiennent en une ligne, avec le nombre de joueurs en
  ligne ; le rang d'ancienneté passe en sous-ligne. Un départ est gris (ce
  n'est pas une alerte) ; une session de moins de 2 min garde son conseil,
  en plus discret.
- Redémarrage : joueurs qui étaient connectés et carte en cours. Mise à jour
  de BeamMP-Server : ancienne et nouvelle version.
- **Plantages signalés** (serveur lancé par le panel) : « Plantage, relance
  automatique », qui passe au vert (« Relancé après plantage ») quand le
  serveur repart, avec le délai et le nombre de plantages des 10 dernières
  minutes. Un message dédié prévient quand la relance automatique est
  suspendue.
- Changement de carte : « Prochaine carte » au lieu de « carte active »
  (elle s'applique au prochain redémarrage), ancienne carte barrée et
  vignette de la nouvelle, envoyée en pièce jointe (aucune adresse publique
  du panel n'est nécessaire).
- Mod ajouté : type, taille, actif ou non. Config appliquée : carte, nombre
  de mods actifs, et si le serveur a été redémarré.

### Ajouté

- **Configuration → Discord** (superadmin) : un webhook par salon et par
  serveur (général, serveur, joueurs, mods et cartes), bouton « Tester » pour
  chaque webhook, et textes des messages personnalisables avec variables
  (`{player}`, `{map}`, `{server}`…). Un champ vide reprend le `.env` ou le
  texte par défaut ; les variables `DISCORD_*` du `.env` restent valables.

## [3.3.0] — 2026-10-28

### Ajouté

- **Installation en une commande sous Linux** :
  `curl -fsSL https://raw.githubusercontent.com/Zyphro3D/BeamMP-web/HEAD/install.sh -o beammp-install.sh && sudo bash beammp-install.sh`.
  Docker (proposé s'il manque), release vérifiée (manifeste signé Ed25519 +
  empreinte SHA-256), `.env` avec clé de session et mot de passe aléatoires,
  BeamMP-Server et son service, beammp-agent limité au réseau Docker du
  panel, démarrage et attente que le panel réponde. Voir le README,
  [Installation](README.md#installation).
- **Mise à jour depuis le panel en Docker** : le bouton « Mettre à jour »
  dépose une demande que l'hôte traite (le panel n'a toujours aucun droit sur
  l'hôte). Signature revérifiée par l'hôte, version plus ancienne refusée,
  retour automatique à la version précédente si la nouvelle ne répond pas.
  Avancement affiché dans la carte « Mise à jour du panel ».
- Chaque release publie un paquet Docker (`beammp-panel-docker-X.Y.Z.zip`)
  dans son manifeste signé.

### Migration d'une installation faite avec git

Relancer `install.sh` avec `--dir` (dossier existant) et `--server-dir`
(dossier de BeamMP-Server) : `.env`, base, mods, services BeamMP et unité de
l'agent sont gardés, seul le code est remplacé. Ensuite, ne plus faire
`git pull` dans ce dossier. Modifications locales de `docker-compose.yml` :
les reporter dans `docker-compose.override.yml` avant.

> **Attention : dossier d'installation appartenant à un utilisateur.**
> L'unité de mise à jour lance `install.sh` de ce dossier en root : un
> utilisateur qui peut y écrire peut obtenir les droits root. Sans effet s'il
> est déjà administrateur (`sudo`, groupe `docker`) ; sinon, donner le dossier
> à root (détail dans le README).

## [3.2.1] — 2026-10-28

**Correctifs de sécurité** issus de l'audit complet du 27/10/2026.

### Sécurité

- **Valeurs d'exemple refusées** : le panel ne démarre plus si `JWT_SECRET`
  contient « change-me » (la valeur de `.env.example` passait le contrôle et
  permettait de forger une session SuperAdmin), et ne crée plus le SuperAdmin
  initial avec un mot de passe d'exemple connu (`changeme123`…).
  `.env.example` laisse ces deux valeurs vides. **Si votre `.env` contient
  encore la valeur d'exemple, générez-en une (`openssl rand -hex 32`) avant
  la mise à jour : sinon le panel refuse de démarrer.**
- **Sessions révocables** : la déconnexion, le changement de mot de passe, la
  réinitialisation par un SuperAdmin et le changement de rôle invalident les
  jetons déjà émis (copie de cookie comprise). Les sessions ouvertes avant la
  mise à jour restent valides jusqu'au prochain de ces gestes.
- **Connexion** : un mot de passe de plus de 72 octets ne révèle plus si le
  compte existe (erreur 500 avec bcrypt 5) et peut de nouveau être choisi.
  Changement de mot de passe limité à 5 essais par minute.
- **ServerConfig.toml** : l'identifiant de carte (`map_id`) est validé
  (lettres, chiffres, `. _ -`) et échappé ; il ne peut plus ajouter des clés
  réservées (`AllowGuests`, `InformationPacket`…). Tous les caractères de
  contrôle sont retirés des valeurs ; nombres négatifs ramenés à 0.
- **Assistant de premier lancement** : refusé si l'en-tête `Host` ou
  `Origin` n'est pas local (page web d'un autre site, rebinding DNS),
  SuperAdmin exigé dès qu'un compte existe, dossier sur un partage réseau
  refusé. `GET /api/setup` ne donne plus le dossier une fois configuré.
- **API** : les corps JSON doivent être envoyés en `application/json` et
  sont limités à 1 Mo.
- **Journal du serveur** : une ligne sans en-tête `[date] [niveau]` (suite
  d'un message de chat) ne compte plus comme une arrivée de joueur ; noms
  limités à 100 caractères sans caractère de contrôle. Notifications
  Discord : aucune mention ne notifie, mise en forme des noms neutralisée.
- **Agent hôte** (`agent/beammp-agent.py`, à recopier dans
  `/opt/beammp-agent`) : l'adresse du binaire est analysée (plus de `../`),
  l'empreinte est confirmée auprès de l'API GitHub de la release, redirections
  limitées à GitHub, 200 Mo au plus, une mise à jour à la fois, jeton comparé
  en temps constant, `/health` ne liste plus les services.
- **Divers** : une seule mise à jour de BeamMP-Server à la fois (fichier
  temporaire supprimé en cas d'échec) ; images de plus de 64 Mpx refusées ;
  dernier SuperAdmin non rétrogradable ; homonyme à la casse près refusé à
  l'approbation d'un compte ; import v2 limité aux colonnes connues ; rôle par
  défaut `moderator` pour les nouvelles bases.

## [3.2.0] — 2026-10-23

**Appli Windows prête à l'emploi.** Un zip à décompresser (Python embarqué,
aucune installation), un double-clic, un assistant. Sous Linux, le panel
reste en Docker ; Linux sans Docker n'est plus pris en charge.

### Ajouté

- **Assistant de premier lancement** (`/setup`) : dossier du serveur BeamMP,
  téléchargement automatique de BeamMP-Server (release officielle, empreinte
  vérifiée), nom et clé d'authentification du serveur, compte
  administrateur. Accepté seulement depuis le PC du panel et tant qu'il n'est
  pas configuré. Réglages dans `%APPDATA%\BeamMP Panel\settings.json`, secret
  de session généré tout seul.
- **Le panel gère BeamMP-Server lui-même** (sans systemd ni agent) : démarrage
  avec le panel, relance automatique en cas de plantage (5 fois au plus en
  10 min), boutons Démarrer / Arrêter, redémarrage et mise à jour du serveur
  par les boutons existants ; le serveur s'arrête toujours avec le panel
  (rattachement à un « job » Windows).
- **Mise à jour du panel en un clic** (Configuration → Mise à jour du panel) :
  manifeste signé Ed25519 publié dans chaque release GitHub, paquet de code
  d'environ 200 Ko, échange au redémarrage ; si la nouvelle version ne démarre
  pas, la précédente revient au lancement suivant et la version fautive n'est
  plus proposée.
- Port déjà pris sur le PC (3000) : le panel prend le suivant libre et s'en
  souvient ; un second lancement ouvre simplement la page.
- Alerte « clé AuthKey absente » quand BeamMP-Server refuse de démarrer.
- Fabrication et publication : `build/make_windows.sh`, `tools/release.py`
  (signature locale, jamais en CI), tests sur un vrai Windows
  (`build/windows-test/`).

### Supprimé

- Lancement Linux sans Docker (section « Sans Docker » du README).

## [3.1.0] — 2026-10-23

### Ajouté

- **Catalogue public du serveur** sur la page d'accueil, en lecture seule :
  toutes les cartes, véhicules et mods disponibles (pas seulement ceux en
  jeu), en onglets avec compteurs, recherche (nom, description, marque),
  badge « En jeu » sur les éléments actifs, fiches analysées (marque,
  carrosserie, puissance, taille de carte…), affichage par pages de 24.
  Nouvelle route publique `GET /api/i/:instanceId/catalog` (sans les noms de
  fichiers). Textes dans les 8 langues.

### Corrigé

- Bandeau cookies : titre illisible en thème clair (blanc sur blanc).

## [3.0.0] — 2026-10-22

Nouveau moteur : le backend Node.js/Fastify + PostgreSQL est réécrit en
Python (Starlette) + SQLite. L'interface et l'API HTTP ne changent pas
(mêmes routes, mêmes réponses, même cookie de session). Objectif : pouvoir
livrer une appli prête à l'emploi sous Linux et Windows, sans Docker ni base
à installer. Passage depuis une v2 en place : `scripts/upgrade-to-v3.sh`.

### Ajouté

- **Statut en direct par le port de jeu** : le panel interroge le serveur
  BeamMP en local (paquet « I », réponse native du serveur) avant la liste
  publique BeamMP. Joueurs, carte, mods et poids total des mods à jour sans
  les 15 à 30 s de retard de la liste publique, et aussi pour un serveur
  privé. Nouvelle variable `BEAMMP_INFO_HOST`.
- **Import de la v2** : `python -m beammp_panel.importer` lit une sauvegarde
  `pg_dump` (ou une connexion PostgreSQL) et la recopie dans SQLite, mêmes
  identifiants, mots de passe conservés.
- `scripts/backup-db.sh` : sauvegarde à chaud de la base SQLite ;
  `backup-postgres.sh` l'appelle, les crons existants continuent de marcher.
- Lancement sans Docker : `python -m beammp_panel --env .env`.
- Suite de tests de l'API (27 tests : routes, rôles, formats, import).

### Corrigé

- **Suivi des joueurs** : les expressions de la v2 (`Connected: x (`,
  `Disconnected: x`) ne correspondaient à aucune ligne de BeamMP-Server 3.x
  (`x : Connected`, `x Connection Terminated`) : arrivées, départs, temps de
  jeu, joueurs connus et notifications Discord ne fonctionnaient plus. Les
  deux formats sont reconnus ; une connexion refusée n'est plus comptée
  comme un départ, et un message de chat n'est plus pris pour une arrivée.
- Une carte envoyée alors qu'une autre est active va dans `inactive_map/`
  (elle était écrite dans `Client/`, donc téléchargée par les joueurs).
- `Map =` n'est plus doublé (`/levels//levels/x/info.json/info.json`) quand
  le map_id saisi est déjà un chemin complet.
- Une clé de config absente du fichier est ajoutée dans `[General]`, plus en
  fin de fichier (où elle tombait dans `[Misc]`, que BeamMP ignore).
- Uptime : celui du serveur BeamMP (dernier démarrage lu dans le journal),
  plus celui du panel. Le conteneur prend le fuseau de l'hôte (`TZ`, défaut
  `Europe/Paris`) pour lire les heures du journal comme BeamMP les écrit.
- Multi-instance : la vérification de cohérence ne signale plus comme
  orphelines, et ne supprime plus, les images d'une autre instance.
- Remplacer l'image d'un mod supprime l'ancienne au lieu de la laisser
  orpheline.
- `GET /api/admin/requests` : une ligne par demande (la jointure par pseudo
  la dupliquait pour chaque instance).
- Supprimer un compte qui a validé des demandes ne bloque plus.
- Envoi de mod en flux vers le disque (le zip entier passait en mémoire).
- Activation d'une carte en transaction ; `ServerConfig.toml` écrit de façon
  atomique.
- Analyse des mods : lecture du format SJSON de BeamNG (virgules
  facultatives, commentaires), configurations livrées en `.pc` comptées,
  aperçu `default.png` accepté, clés de traduction du jeu ignorées.
- Lecture des journaux par la fin du fichier (plus de chargement complet de
  `Server.log`).

### Supprimé

- `backend/` (Node.js/TypeScript) et le service PostgreSQL (gardé dans
  `docker-compose.yml` sous le profil `legacy`, jamais démarré, pour un
  retour arrière ; le volume `postgres_data` n'est pas supprimé).
- `scripts/migrate-v1-to-v2.mjs` et `migrate-runner.mjs` : restent dans la
  branche `v2`.

## [1.3.2] — 2026-10-07

Passage du frontend à Tailwind CSS 4 pour solder la dernière alerte
Dependabot (`postcss-selector-parser`, tirée par Tailwind 3). Aucun
changement de configuration ni d'API.

### Modifié

- **Tailwind CSS 3.4 → 4.3** (outil officiel `@tailwindcss/upgrade`) :
  `tailwind.config.js` supprimé, thème (`accent`, `surface`, police) déclaré
  en CSS via `@theme` dans `src/index.css` ; classes de composants (`card`,
  `btn-*`, `input`, `badge-*`, `nav-item`…) converties en `@utility` ;
  `darkMode: 'class'` remplacé par `@custom-variant dark` ; PostCSS passe par
  `@tailwindcss/postcss` (`autoprefixer` retiré, intégré à Tailwind 4).
- Classes renommées par Tailwind 4 : `rounded` → `rounded-sm`,
  `backdrop-blur-sm` → `backdrop-blur-xs`, `shadow` → `shadow-sm`,
  `flex-shrink-0` → `shrink-0`, `outline-none` → `outline-hidden`.
- Comportements par défaut de Tailwind 3 conservés explicitement : couleur
  de bordure par défaut, couleur des placeholders, curseur « main » sur les
  boutons.
- Libellés de formulaire passés en `inline-block` : avec Tailwind 4,
  `space-y-*` pose la marge sous chaque élément et non plus au-dessus, ce qui
  collait les champs à leur libellé (vérifié par comparaison de captures
  avant/après sur toutes les pages, thèmes clair et sombre).
- Barre latérale : les marges `mt-4`/`mt-3` au-dessus de « Administration »
  et de « Discord » sont désormais appliquées (Tailwind 3 les écrasait par
  `space-y-0.5`) — espacement légèrement plus aéré, conforme au code.

### Sécurité

- Frontend : `npm audit` à 0 vulnérabilité (`braces`, `micromatch`,
  `postcss-selector-parser` disparaissent avec Tailwind 3).

## [1.3.1] — 2026-10-07

Version corrective de sécurité : mise à jour des dépendances pour solder les
alertes Dependabot ouvertes depuis la 1.3.0. Aucun changement fonctionnel ni
de configuration.

### Sécurité

- **Backend** (`npm audit fix`, aucune montée majeure) :
  - `fastify` 5.12.3 → 5.12.5 — déni de service via les trailers HTTP/2
    (GHSA-4mh8-r7rc-xpvc) ;
  - `ip-address` 10.7.0 → 10.7.3 (via `@fastify/rate-limit`) — comparaison
    IPv4/IPv6 erronée dans `isInSubnet()` (GHSA-j6r3-76f7-8jcv) et
    diagnostic de parsing non borné (GHSA-h3mg-xc3c-68pw) ;
  - `brace-expansion` 5.0.9 → 5.0.12 (via `@fastify/static`) — récursion non
    bornée ;
  - `fast-uri` 4.1.4 → 4.2.1 et 3.1.7 → 3.1.8 (via `fastify` / `ajv`) —
    normalisation de casse de l'hôte (GHSA-hrr3-gc8f-f4qj) et injection
    d'en-têtes `mailto` (GHSA-jvvf-x445-j334) ;
  - `sharp` 0.35.4 → 0.35.5 — librsvg embarquée vulnérable
    (GHSA-wq5f-xc86-pv6w).
- **Frontend** : `source-map-js` mis à jour (outillage de build uniquement).
  Restent signalés par `npm audit` : `braces`, `micromatch` et
  `postcss-selector-parser` tirés par Tailwind CSS 3 — outillage de build qui
  ne traite que les sources du projet, rien n'est exposé à l'exécution ; la
  correction impose la migration vers Tailwind 4.

## [1.3.0] — 2026-09-26

> **Changement de configuration** — `TRUST_PROXY_HOPS` est remplacé par
> `TRUST_PROXY` (IP/CIDR du reverse proxy) et l'ancienne variable est
> désormais ignorée : à mettre à jour dans `.env` avant de redéployer (voir
> *Sécurité* ci-dessous et la section *Mise à jour* du README).

Mot de passe en libre-service, mise à jour du serveur BeamMP depuis le panel,
alertes critiques, configs pré-établies, analyse automatique du contenu des
mods ; montée de version majeure des dépendances (Fastify 5, React Router 7)
pour solder toutes les alertes Dependabot ; correctifs issus d'un audit
complet (sécurité, backend, qualité, devops, performance, UI) du périmètre
de la 1.2.0.

### Ajouté

- **`agent/beammp-agent.py` et `agent/beammp-agent.service` versionnés** — le
  README demandait de copier ces deux fichiers pour activer le redémarrage et
  la mise à jour du serveur, mais ils n'avaient jamais été ajoutés au dépôt.
  Le unit est fourni comme modèle (valeurs à adapter) ; le README documente
  aussi la règle sudoers minimale nécessaire à l'agent.

- **Changement de mot de passe en libre-service** (`PATCH /api/auth/password`,
  icône clé à côté de la déconnexion) — jusqu'ici seul un SuperAdmin pouvait
  réinitialiser le mot de passe d'un compte via *Administration*, aucun
  utilisateur ne pouvait changer le sien une fois connecté.
- **Mise à jour du serveur BeamMP depuis le panel** (*Configuration*, sous le
  bouton de redémarrage) — télécharge et installe la dernière release
  officielle depuis GitHub via beammp-agent, vérifie son sha256 avant toute
  installation, sauvegarde le binaire précédent. Nécessite `BEAMMP_BINARY_PATH`
  côté agent et `BEAMMP_AGENT_ASSET` côté panel (les deux optionnels — sans
  eux, redémarrage seul reste disponible comme avant).
- **Détection automatique des erreurs critiques dans `Server.log`** (ex.
  `Backend REFUSED the auth key`) avec bannière d'alerte visible depuis
  n'importe quelle section — jusqu'ici il fallait lire le log à la main pour
  s'apercevoir qu'une AuthKey invalide rendait le serveur invisible dans la
  liste BeamMP officielle. Pattern repris du code source de BeamMP-Server
  (`THeartbeatThread.cpp`) pour rester exact et stable.
- **Configs pré-établies** (nouvelle section *Configs*) — bascule d'un
  scénario serveur à l'autre (tel jeu de mods/véhicules + telle carte) en un
  clic au lieu de cocher chaque élément à la main : active exactement ce que
  décrit la config, désactive le reste, change de carte, redémarre le
  serveur. Un mod/véhicule supprimé depuis la sauvegarde d'une config est
  ignoré à l'application plutôt que de la rendre inutilisable. Nouvelle table
  `config_presets` ; logique de bascule mod/carte extraite de
  `POST /mods/:id/toggle` et `POST /maps/activate` vers `lib/modState.ts`
  pour être réutilisée sans duplication.
- **`scripts/migrate-v1-to-v2.mjs` reprend aussi les cartes officielles
  BeamNG** (`map_officielle` en V1) — un concept que le schéma V2 prévoyait
  déjà (`is_official`, convention `__official__:<id>`) mais qu'aucun chemin
  de création ne peuplait jamais ; 14 cartes du jeu de base totalement
  absentes du catalogue V2 avant ce correctif, créées inactives.

- **Analyse automatique du contenu des mods** — à l'upload, à l'import
  (*Scan & import*) et rétroactivement pour le catalogue existant (bouton
  *Analyser les mods existants*), le zip est inspecté pour en extraire des
  informations pratiques sans aucune saisie manuelle : pour un véhicule,
  marque, style de carrosserie, drivetrain(s), plage de puissance et score
  tout-terrain BeamNG (indicatif — un "Rally" peut scorer aussi bas qu'un
  "Street Drag" du même véhicule, vérifié sur un mod réel du catalogue) ;
  pour une carte, taille et résumé de l'auteur si le mod vient du repository
  officiel BeamNG ; pour un script/son/mod UI, sa catégorie. Affiché en
  badges sur les cartes de mods et, avec vignette, dans le sélecteur de
  *Configs* (jusqu'ici texte seul — la config voulait des infos visuelles,
  pas juste des noms). Nouvelle colonne `mods.metadata` (JSONB,
  `lib/modAnalyzer.ts`) ; `null` pour tout mod uploadé avant cette
  fonctionnalité jusqu'à ré-analyse.

### Sécurité

- **Montée de version majeure pour corriger toutes les alertes Dependabot
  ouvertes** (fastify 4→5, react-router 6→7, bcrypt 5→6, sharp 0.33→0.35,
  plus le lot habituel de transitives) :
  - `fastify` 4.28→5.12.1 (CVE-2026-18504 — schéma body primitif à la
    racine ; ce projet n'utilise que des schémas `object`, non affecté en
    pratique, mais autant être sur la version corrigée). Tous les plugins
    `@fastify/*` montés en parallèle vers leur première version majeure
    compatible v5 (`cookie` 9→11, `cors` 9→11, `helmet` 11→13, `jwt` 8→10,
    `multipart` 8→10, `rate-limit` 9→11, `static` 7→10).
  - **`TRUST_PROXY_HOPS` (nombre de sauts) remplacé par `TRUST_PROXY`
    (IP/CIDR)** — Fastify v5 a supprimé le support d'un simple compte de
    sauts (non vérifiable contre le pair direct, donc jugé non sûr) ; un
    nombre y est désormais silencieusement traité comme "ne faire confiance
    à personne" plutôt que de lever une erreur. Repéré en isolant chaque
    erreur de compilation une par une plutôt qu'en forçant `--force` à
    l'aveugle — ce changement-là ne se serait vu qu'en prod, derrière un
    vrai reverse proxy, sous forme de rate-limit partagé entre tous les
    utilisateurs du proxy.
  - `node:20-alpine` → `node:22-alpine` dans `Dockerfile` (les trois
    stages) : `@fastify/cookie` 11.1.1+ exige Node ≥22 en interne.
  - `bcrypt` 5→6 (corrige une vulnérabilité critique du `tar` embarqué par
    `@mapbox/node-pre-gyp`, uniquement utilisée à l'installation — jamais
    exécutée par l'app en service, mais aucune raison de la laisser).
  - `sharp` 0.33→0.35 (CVE libvips héritées : CVE-2026-33327/33328/35590/35591).
  - `react-router-dom` 6→7 (redirections via cibles `Link`/`navigate`
    contrôlées par un attaquant — ce projet n'utilise que des chemins en
    dur, non affecté en pratique ; et `deserializeErrors()` en SSR, jamais
    utilisé, cette app étant 100% cliente). Usage de `react-router-dom`
    limité au strict mode déclaratif (`BrowserRouter`/`Routes`/`Route`/
    `Navigate`/`useNavigate`/`useSearchParams`), resté compatible sans
    changement de code.
  - `nanoid`/`postcss`/`postcss-selector-parser` (frontend, transitives de
    build `postcss`/`tailwindcss`) — jamais présentes dans l'image de
    production de toute façon (le stage de build frontend est jeté après
    avoir copié `dist/`), corrigées par sécurité de forme.
  - Non touché, volontairement : `vite`/`esbuild` (uniquement le serveur de
    dev, jamais servi en production ; corriger demanderait de sauter 3
    versions majeures de Vite d'un coup — hors scope de cette passe).
  - Vérifié en conditions réelles après déploiement : CSP/helmet, cookie +
    JWT (login), rate-limit (429 après 5 tentatives), upload multipart,
    fichiers statiques (SPA + `/images/`) — tous testés sur le serveur live,
    `npm audit` à 0 vulnérabilité sur le backend et le frontend (hors
    vite/esbuild, assumé).

- **Traversée de chemin potentielle dans `scripts/migrate-v1-to-v2.mjs`** —
  les noms de fichier image/description venant de la base V1 n'étaient pas
  validés avant d'être utilisés dans un chemin de lecture local et dans la
  destination d'un `docker compose cp` ; une valeur contenant `../` aurait pu
  faire sortir la lecture de `DATA/images`/`DATA/descriptions`, ou faire
  écrire hors de `/app/images` dans le conteneur. Corrigé avec le même
  garde-fou que `backend/src/routes/admin.ts` (`safeBasename` : rejette toute
  valeur contenant un séparateur de chemin plutôt que de la nettoyer).
- **Construction SQL par concaténation de chaînes** dans le script de
  migration (`sqlEscape`) — non exploitable dans la configuration Docker
  actuelle (PostgreSQL 16, `standard_conforming_strings=on` par défaut), mais
  seul point du projet à ne pas utiliser de requêtes paramétrées. Remplacé :
  les écritures passent désormais par `scripts/migrate-runner.mjs`, exécuté
  dans le conteneur `app` via le module `pg` déjà présent, avec des requêtes
  `$1, $2…` et aucune valeur jamais insérée dans du texte SQL.
- **Mot de passe MariaDB V1 passé en argument `mysql -p<mot de passe>`** —
  visible par tout utilisateur local via `ps`/`/proc/<pid>/cmdline` le temps
  de l'exécution. Remplacé par un fichier `--defaults-extra-file` temporaire
  en `600`, supprimé juste après usage.
- **Limite de taille absente sur l'extraction de preview** (`lib/zipPreview.ts`)
  — un zip pouvait déclarer une entrée `preview.jpg` fortement compressée qui,
  une fois décompressée en mémoire par `sharp`, pouvait saturer le process
  Fastify partagé par toutes les instances (déni de service). Rejette
  désormais toute entrée de plus de 20 Mio non compressés avant décompression.

### Corrigé

- **`Private = "true"` écrit comme chaîne au lieu d'un booléen TOML** — le
  formulaire *Configuration* citait systématiquement chaque valeur avant
  écriture dans `ServerConfig.toml`, y compris les booléens/nombres
  (`Private`, `LogChat`, `Debug`, `MaxPlayers`, `MaxCars`), silencieusement
  invalides pour le parseur TOML de BeamMP-Server dès la première
  modification faite depuis le panel. Corrigé avec un typage par clé
  (`CONFIG_KEY_TOML_TYPE`) : seules `Name`/`Description`/`Tags` sont
  réellement des chaînes.
- **Statut "Hors ligne" affiché à tort pour un serveur privé** — un serveur
  avec `Private = true` n'apparaît jamais dans la liste publique BeamMP par
  design ; le fallback de statut traitait pourtant cette absence comme une
  preuve d'indisponibilité. Un serveur privé sain, fraîchement redémarré et
  sans joueur connecté, n'avait alors plus aucun signal positif possible.
  Ajout d'un signal "vu vivant" (`markServerAlive`, déclenché sur la ligne de
  log `ALL SYSTEMS STARTED SUCCESSFULLY`) en plus des connexions/déconnexions
  de joueurs, et l'absence dans la liste publique n'est plus décisive pour un
  serveur privé.
- **Suivi des logs interrompu à chaque redémarrage réel du serveur BeamMP**
  (joueurs, alertes critiques) — bug à deux niveaux :
  1. `fs.watch()`/inotify reste accroché à l'ancien inode d'un fichier
     supprimé puis recréé au même chemin (au lieu d'être tronqué sur place) ;
     BeamMP-Server fait exactement ça (`Server.log` → `Server.old.log` +
     nouveau `Server.log`) à chaque démarrage. `watchLog()` passe donc en
     sondage (`setInterval`, 2s) avec comparaison explicite de l'inode.
  2. Plus profond : le volume Docker montait le **fichier** `Server.log`
     directement (`${BEAMMP_LOG_PATH}:/beammp/server.log`), un bind mount
     Docker sur un fichier unique restant accroché à l'inode existant au
     moment du montage — aucun code applicatif ne peut voir au-delà. Le
     conteneur ne revoyait alors plus jamais aucune écriture après un
     redémarrage du serveur BeamMP, silencieusement, jusqu'au prochain
     redémarrage du conteneur du panel lui-même. Corrigé en montant le
     **dossier** contenant `Server.log` (`BEAMMP_LOG_DIR`) plutôt que le
     fichier — voir README pour le détail. Vérifié en conditions réelles :
     redémarrage du serveur BeamMP déclenché depuis le panel, nouvel inode de
     `Server.log` visible côté conteneur sans redémarrer celui-ci, statut
     "en ligne" retrouvé correctement.
- **Panneau de logs qui arrachait la lecture en cours** (*Configuration*) —
  le défilement automatique vers le bas se déclenchait à chaque poll (5s),
  y compris quand l'utilisateur avait remonté pour lire un log plus ancien.
  Ne recolle en bas que si l'utilisateur y était déjà.
- **Carte active mal identifiée** — `ServerConfig.toml` pointait vers
  `Black_Hills_Battle` (le mod carte `Black_Hills_Battle_Ultra_4.zip`, déjà
  en base mais jamais marqué actif ni lié par `map_id`), pendant que le
  dashboard affichait "Aucune carte active" faute de correspondance.

- **Application SQL non atomique en cas d'échec partiel** — `psql -f` sans
  `ON_ERROR_STOP` continuait après une ligne en erreur et retournait un code
  de sortie 0 : une migration pouvait être appliquée à moitié tout en
  s'affichant comme réussie. Chaque lot d'opérations s'exécute désormais dans
  une transaction unique (tout ou rien), et un échec fait maintenant échouer
  le script de façon visible.
- **Import joueurs non rejouable sans risque** — la fusion des statistiques
  est additive par nature (périodes V1/V2 disjointes) ; relancer l'étape pour
  le même site V1 aurait doublé les compteurs déjà migrés. Un garde-fou local
  (`scripts/.migrate-v1-to-v2.state.json`, propre à la machine) bloque
  désormais une seconde exécution par site V1 + instance sauf `--force-players`
  explicite.
- **Identifiants PostgreSQL V2 codés en dur** (`beammp`/`beammp`) dans le
  script de migration — cassait si les identifiants par défaut avaient été
  changés (recommandé en production). Lus depuis les variables d'environnement
  du conteneur `postgres` lui-même.
- **Fichier temporaire du script de migration non nettoyé en cas d'échec** —
  le nettoyage côté conteneur ne s'exécutait qu'après un `psql -f` réussi ;
  englobé dans un `finally` pour s'exécuter dans tous les cas.
- **Collision de nom d'image entre instances** — le nom de fichier extrait
  automatiquement d'un zip (`<nom>.webp`) ne dépendait que du nom du mod, pas
  de l'instance, alors que le dossier d'images est un volume partagé entre
  toutes les instances : deux instances avec un mod de même nom de fichier
  pouvaient silencieusement écraser l'image l'une de l'autre. Préfixé par
  l'identifiant d'instance.
- **Upload d'image échouant silencieusement** — `ModCard`/`MapCard`
  n'avaient aucune gestion d'erreur sur l'upload d'image (contrairement au
  reste de l'app) : un échec (fichier invalide, session expirée…) ne
  produisait aucun retour visible. Erreur maintenant affichée sous la carte,
  et le backend renvoie un message clair (`Fichier image invalide`) au lieu
  d'un 500 générique quand le fichier envoyé n'est pas une image valide.
- **Sections Upload/Configuration visibles pour `moderator`** dans le menu et
  au rendu direct, alors que toutes les mutations qu'elles proposent sont
  bloquées côté backend (`requireAdmin`) — un moderator pouvait ouvrir ces
  pages, remplir un formulaire, puis échouer en 403 sans comprendre pourquoi.
  Masquées comme le sont déjà Cohérence/Import pour ce rôle.
- Contraste insuffisant en mode clair sur les boutons d'action de `MapCard`
  (repris d'un défaut déjà présent sur le bouton description, maintenant
  dupliqué sur le nouveau bouton image) ; badge de rang sans `role="img"`,
  ignoré par certains lecteurs d'écran ; indicateur de chargement peu visible
  pendant l'upload d'image (remplacé par une icône animée, cohérent avec le
  reste de l'app) ; ordre des boutons harmonisé entre `ModCard`/`MapCard`.

### Corrigé (données)

- **Comptes admin V1 non migrés** — deux comptes `Admin` de la V1 (le
  SuperAdmin, lui, était déjà présent) ont
  été recréés côté V2 avec le même rôle (`admin`) et un mot de passe
  temporaire à faire changer via la nouvelle fonctionnalité ci-dessus —
  volontairement non repris par `scripts/migrate-v1-to-v2.mjs` (schéma de
  mot de passe différent), documenté dans le README, mais jamais recréé
  manuellement avant ce jour.
- **14 cartes officielles BeamNG récupérées depuis la V1** via le nouveau
  support de `migrate-v1-to-v2.mjs` (voir ci-dessus) : Automation Test Track,
  Centre de formation ETK, Circuit Hirochi, Côte Est/Ouest USA, Derby,
  Gridmap v2, Ile Jungle Rock, Ile Small USA, Italie, Johnson Valley, Petite
  grille, Site industriel, Utah USA.
- **Serveur BeamMP mis à jour** de v3.9.0 à v3.9.3 (durcissements inclus :
  limitation par IP, validation de la longueur des messages de chat, parsing
  durci contre les paquets véhicule malformés).

## [1.2.0] — 2026-08-26

### Ajouté

- **Modification de l'image d'un mod/véhicule/carte après upload** — l'endpoint
  `POST /mods/:id/image` existait déjà côté backend mais n'était appelé par
  aucune interface ; une icône dédiée sur chaque carte (`ModCard`, `MapCard`)
  permet désormais de choisir sa propre image à tout moment.
- **Extraction automatique de l'image de prévisualisation sur l'upload manuel**
  (formulaire simple, hors Scan & Import) — reprend les mêmes conventions
  (`preview.jpg`, `icon.png`, texture par défaut d'un véhicule…) via un module
  partagé `lib/zipPreview.ts`, au lieu d'être limitée au Scan & Import.
- **Badge de rang** (🥉 Bronze / 🥈 Argent / 🥇 Or / 💎 Platine, par
  `connection_count`) affiché à côté de chaque joueur dans *Joueurs* — jusqu'ici
  visible uniquement dans le message Discord de connexion.
- **`scripts/migrate-v1-to-v2.mjs`** — outil de migration réutilisable pour
  quiconque passe de la V1 à la V2 : resynchronise images et descriptions,
  fusionne les statistiques joueurs depuis l'ancienne base MariaDB, signale
  les mods sans équivalent V2 à traiter via Scan & Import. Mode aperçu par
  défaut. Remplace `migrate/migrate.js` et `migrate/import.js` (présents
  depuis le tout premier commit du dépôt, mais cassés depuis le passage
  multi-instance : `ON CONFLICT` sur `beammp_username`/`filename` seuls,
  alors que la contrainte réelle est désormais `(instance_id, ...)` —
  dossier `migrate/` supprimé, remplacé par cet outil unique et testé.
- Import des **descriptions** de mods/véhicules/cartes depuis la V1
  (`DATA/descriptions/*.json`) dans `scripts/migrate-v1-to-v2.mjs` — ne
  remplit que les descriptions V2 actuellement vides (jamais d'écrasement,
  contrairement aux images), ignore les descriptions V1 auto-générées sans
  contenu réel ("Description non fournie.", "Description pour X").

### Corrigé

- **Images de tous les mods/véhicules/cartes resynchronisées avec la V1** —
  l'extraction automatique (Scan & Import comme upload manuel) tire l'image
  depuis le contenu du zip, ce qui donne parfois un résultat de moins bonne
  qualité qu'une image choisie à la main (texture technique, angle non
  représentatif…). Les 256 mods de l'instance ont été réassociés à l'image
  d'origine de la V1 (`/var/www/.../DATA/images`, ancienne base MariaDB
  `beammp_Officiel`), sur la base d'une correspondance exacte de nom de
  fichier (256/256 retrouvées) — pas seulement ceux qui n'avaient aucune
  image.
- Fichiers copiés depuis la V1 avec des permissions Unix héritées de
  l'ancien serveur web (`www-data`, non lisibles par le process Node du
  panel) — provoquait des `500` sur `/images/*` pour les fichiers concernés ;
  propriété et permissions corrigées.
- **`known_players` était vide côté V2** — la section *Joueurs* n'avait jamais
  affiché aucune donnée depuis la bascule. Les 335 joueurs de la V1
  (connexions, temps de jeu, dernière activité) ont été importés.
- **Descriptions jamais migrées depuis la V1** — 36 mods/véhicules/cartes de
  l'instance avaient un texte descriptif réel en V1 (hors placeholders
  auto-générés), perdu lors de la bascule vers la V2 ; réimportés.
- **`package.json` (backend et frontend) resté à `1.0.0`** alors que
  `PANEL_VERSION`/le changelog étaient déjà à `1.1.0` — remis en cohérence.
- **`GET /api/admin/players` exigeait `superadmin`** alors que le lien
  *Joueurs* est visible dans le menu pour tous les rôles — un `admin` ou
  `moderator` tombait sur une erreur 403 en cliquant dessus. Abaissé à
  `requireAuth`, cohérent avec le reste des données en lecture seule
  (aucune donnée sensible dans cette liste — pseudos et statistiques déjà
  publiques en jeu).

## [1.1.0] — 2026-08-07

Passe complète suite à deux audits indépendants (sécurité, backend, qualité,
devops, performance, UI) : correctifs de sécurité critiques, parité
fonctionnelle avec la V1, restructuration du frontend, durcissement de
l'infrastructure de redémarrage.

### Sécurité

- **Traversée de chemin** sur `POST /api/admin/i/:instanceId/consistency/fix` —
  le nom de fichier et le dossier cible venaient du body client sans
  sanitisation ; re-dérivés depuis la base de données.
- **Traversée de chemin + IDOR** sur `POST /api/i/:instanceId/mods/:id/image` —
  `id` n'était pas validé comme numérique avant de construire un chemin
  fichier, et l'écriture en base ne filtrait pas par instance.
- **Fuite de `ServerConfig.toml`** — le `GET` renvoyait le fichier entier
  sans filtre (un `AuthKey` aurait été lisible par tout compte connecté),
  alors que le `PATCH` restreignait déjà l'écriture à une whitelist.
- **Injection TOML** via retour chariot et séparateurs de ligne Unicode
  (`\r`, `\n`, `U+2028`, `U+2029`) dans les valeurs de configuration.
- **Rôle `moderator` réellement appliqué** — un nouveau `requireAdmin`
  bloque désormais `moderator` sur toutes les routes de mutation (mods,
  maps, config, logs, cohérence, import, redémarrage) ; jusqu'ici `moderator`
  avait les mêmes droits qu'`admin` malgré ce que documentait le README.
- Les comptes approuvés via **"Demander un compte"** sont créés en
  `moderator` par défaut (avant : `admin` par défaut, contraire au moindre
  privilège).
- **Fraîcheur de session** — le rôle est revérifié en base de données à
  chaque requête authentifiée au lieu d'être figé dans le JWT ; un
  changement de rôle ou une suppression de compte prend effet
  immédiatement, plus besoin d'attendre l'expiration du cookie (7 jours).
- `trustProxy` conditionnel (`TRUST_PROXY_HOPS`) au lieu de `true` en dur —
  le rate-limit de login était contournable en forgeant `X-Forwarded-For`
  tant qu'aucun reverse proxy de confiance n'écrasait l'en-tête.
- Rate limiting ajouté sur `/api/auth/request-account` et
  `POST /api/i/:instanceId/server/restart` (3 req/min).
- CSP : `unsafe-inline` retiré de `script-src` (le build ne contient aucun
  script inline ; `style-src` le garde, nécessaire pour les styles React).
- Garde symlink (`realpath`) en défense en profondeur sur les opérations
  fichier de la vérification de cohérence.
- `.env` verrouillé en `600` (était lisible par tout utilisateur du host).
- **beammp-agent** (host, hors dépôt) : le token de redémarrage vit
  maintenant dans un fichier dédié `600 root:root` au lieu du unit systemd
  (lisible par défaut par tout le monde) ; l'agent n'écoute plus que sur
  l'IP de la passerelle du réseau Docker du projet au lieu de `0.0.0.0`
  (injoignable depuis le réseau local) ; les endpoints de lecture/écriture/
  suppression de fichiers (jamais appelés par le panel) ont été retirés,
  ne restent que `/health` et `/restart`.

### Ajouté

- **Redémarrage réel du serveur** via beammp-agent (renvoyait
  systématiquement `501` auparavant).
- **Rangs Discord par ancienneté** (Bronze/Argent/Or/Platine + note sur les
  sessions anormalement courtes) dans les notifications de connexion,
  repris du bot de la V1.
- Notification Discord manquante pour le **changement de carte active**
  (`DISCORD_NOTIFY_MAP_CHANGE`).
- `PATCH /api/admin/users/:id/password` — réinitialisation du mot de passe
  d'un compte existant (jusqu'ici : suppression puis recréation obligatoire).
- `Tags` et `Debug` éditables dans la configuration du serveur (whitelist
  étendue à 8 clés).
- `scripts/backup-postgres.sh` — sauvegarde PostgreSQL (aucune n'existait
  jusque-là), cron planifié, section README dédiée.
- Variables d'environnement : `TRUST_PROXY_HOPS`, `DISCORD_NOTIFY_MAP_CHANGE`,
  `BEAMMP_AGENT_URL`/`_TOKEN`/`_SERVICE`, `PORT`/`IMAGES_PATH`/`INSTANCE_NAME`
  (avancé) — toutes documentées dans `.env.example` et le README.

### Modifié

- **Frontend restructuré** : `Dashboard.tsx` (1660 lignes, toute
  l'interface d'administration) éclaté en `pages/dashboard/*.tsx` par
  section, `components/{mods,admin}/*.tsx`, `hooks/useModUpload.ts`,
  `lib/{format,sortMods}.ts`.
- `known_players` scopé par instance (`instance_id` + contrainte unique) —
  les statistiques d'un même pseudo BeamMP ne s'agrègent plus entre
  instances en mode multi-instance.
- Classement "top players" trié par `total_seconds` (temps de jeu réel) au
  lieu de `last_seen` — un joueur historique n'est plus éclipsé par des
  connexions récentes plus courtes.
- `GET /api/admin/players` plafonné à 200 lignes + index dédié.
- `fileService.listDir()` passé en async (`fs.promises.readdir`) — le scan
  de cohérence tourne réellement en parallèle sur ses 4 dossiers au lieu de
  bloquer l'event-loop en série.
- `GET /logs` passé en lecture async — était synchrone, bloquant pour
  toutes les requêtes en cours à chaque poll de 5 s pendant que l'onglet
  Config est ouvert.
- `getServerStatus()` déduplique les appels concurrents en vol par
  instance (effet troupeau évité sur plusieurs viewers SSE simultanés).
- Upload par lot plafonné à 2 en concurrence (traitement d'image CPU-bound).
- `scan-import` : une seule requête préchargée au lieu d'une par fichier
  zip scanné.
- Nettoyage de `/opt/app-docker` : copie intégrale et redondante de la V1
  supprimée ; `CONTRIBUTING.md`/`SECURITY.md` déplacés dans le dépôt qu'ils
  documentent.

### Corrigé

- Upload de mod : le fichier était écrasé sur disque avant l'écriture en
  base, sans gestion de conflit — corruption silencieuse possible sur une
  collision de nom sanitizé.
- `POST /mods/:id/toggle` acceptait à tort une carte, créant des
  incohérences (0 ou 2+ cartes actives) que la vérification de cohérence
  est censée détecter.
- `PATCH` de configuration silencieusement sans effet si la clé était
  absente du fichier — répond maintenant en ajoutant la ligne.
- Approbation de demande de compte marquée "approuvée" même quand un
  conflit de nom d'utilisateur annulait silencieusement la création.
- Cascade de statut serveur (API publique → API locale → logs) qui
  affichait "hors ligne" trop tôt sur une simple absence transitoire de
  l'API publique.
- `?lines=abc` sur les logs renvoyait le fichier entier au lieu de la
  valeur par défaut (100).
- Healthcheck Docker en échec permanent (`localhost` résolu en IPv6 par
  wget côté image alpine, alors que Fastify n'écoute qu'en IPv4).
- Titre de section "Import" affichant "Admin" (case manquante dans la
  ternaire du header après l'éclatement de `Dashboard.tsx`).
- `Avatar` et `formatUptime` dupliqués avec un rendu divergent dans
  `Sidebar.tsx` (non touché par la restructuration initiale).
- Bouton de redémarrage de `SectionConfig` toujours cliquable sans
  vérifier si l'agent est configuré, erreur avalée silencieusement —
  remonté en prop unique depuis `Dashboard.tsx`, erreur affichée à
  l'utilisateur.
- Contrastes en mode clair sur plusieurs badges/couleurs de statut sans
  variante `dark:`.
- `aria-label` manquants sur `Modal`, `ErrorBanner`, `Toggle` ;
  `htmlFor`/`id` manquants sur plusieurs formulaires.
- `scripts/backup-postgres.sh` pouvait "réussir" silencieusement sur un
  dump vide (pipe direct vers `gzip`, qui masque l'échec de `pg_dump`) et
  purger ensuite les sauvegardes valides existantes — détection explicite
  ajoutée avant toute écriture ou purge.
- Entrée cron de sauvegarde avec chemin relatif (cron ne démarre pas dans
  le dossier du projet) et destination de log `/var/log/` non accessible
  en écriture pour un utilisateur non-root.
- **Détection du type "véhicule" au Scan & Import** — un zip contenant le
  moindre fichier sous `vehicles/` (y compris `vehicles/common/`, dossier
  de pièces partagées entre véhicules) était classé `vehicle`, ce qui
  classait aussi bien des packs de jantes/pneus/moteurs que des packs de
  configuration comme des véhicules sélectionnables. Un zip n'est
  désormais classé `vehicle` que s'il contient un `vehicles/<nom>/info.json`
  propre à ce dossier (signal fiable qu'il définit un véhicule, par
  opposition à `info_<variante>.json` qui ne fait qu'ajouter des
  configurations à un véhicule existant). 30 des 199 lignes `mods` déjà
  classées `vehicle` en base ont été corrigées rétroactivement (script
  ponctuel, pas de migration automatique — le heuristique ne s'applique
  qu'aux futurs imports).

## [1.0.0] — antérieur

Version de référence avant cette passe : réécriture V2 du panel (Fastify +
PostgreSQL + React), multi-instance, gestion des mods/maps/config/logs,
migration depuis la V1 (MariaDB/PHP). Historique détaillé non tenu avant
ce fichier.
