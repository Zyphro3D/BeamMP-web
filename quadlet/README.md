# Unités Quadlet — panneau BeamMP

Même pile que `docker-compose.yml`, décrite en unités systemd. Quadlet (livré avec Podman ≥ 4.4)
lit ces fichiers et engendre un service systemd par conteneur : le panneau démarre au boot, se
relance s'il tombe, se surveille et se journalise comme n'importe quel autre service de la machine,
sans démon ni orchestrateur en plus. Les conteneurs tournent **sans privilège** (rootless).

Essayé sur une VM Debian 13 dédiée (Podman 5.4). Le `docker-compose.yml` reste le mode
d'installation en service ; ces unités sont la piste de remplacement.

## Poser la pile

```bash
# le dépôt doit être dans le HOME du compte qui porte les conteneurs : ~/BeamMP-web
mkdir -p ~/.config/containers/systemd
cp ~/BeamMP-web/quadlet/*.{build,container,network,volume} ~/.config/containers/systemd/
mkdir -p ~/beammp/{main,logs,resources} ~/BeamMP-web/{servers,bibliotheque,update,backups}
systemctl --user daemon-reload
systemctl --user start beammp-panel        # construit l'image au premier démarrage
```

Contrôle : `systemctl --user status beammp-panel`, `podman ps`, puis `curl http://127.0.0.1:3000/api/info`.

Le conteneur « jeu » n'est pas démarré par défaut (il remplace le profil `jeu` du compose) :
`systemctl --user enable --now beammp-jeu`.

## Ce qui change par rapport au compose

| Compose | Quadlet | Pourquoi |
|---|---|---|
| `restart: unless-stopped` | `[Service] Restart=always` | c'est systemd qui surveille, plus le démon |
| `deploy: resources: limits` | `[Service] MemoryMax`, `CPUQuota` | tenu par le noyau, pas par le démon |
| `profiles: ["jeu"]` | unité non activée | Quadlet n'a pas de profils |
| `${VARIABLE}` dans les chemins | chemins en dur sous `~` | **Quadlet n'interpole pas** : voir ci-dessous |
| `user: "1000:1000"` | `UserNS=keep-id` | en rootless, les fichiers appartiennent déjà au compte |
| volumes `app_data`, `app_images` | `.volume` avec `VolumeName=` | sinon Podman préfixe `systemd-` |
| service `postgres` (profil `legacy`) | **non converti** | jamais démarré ; il n'existe que pour refaire un `pg_dump` de la v2 |

**Le seul vrai manque : l'interpolation.** Compose remplace `${BEAMMP_RESOURCES_PATH}` par la valeur
du `.env` ; Quadlet ne connaît que les spécificateurs systemd (`%h` = le home). Les chemins hôte sont
donc fixés ici sous `~/beammp/`. Pour une autre disposition, ajouter un fichier d'appoint plutôt que
modifier l'unité :

```ini
# ~/.config/containers/systemd/beammp-panel.container.d/chemins.conf
[Container]
Volume=/chemin/a/moi/resources:/beammp/resources
```

Le `.env` reste lu entièrement (`EnvironmentFile`) : seuls les chemins **hôte** sortent de son champ.

## Ce qui a été éprouvé sur le banc (19/12/2026)

Construction par l'unité `.build`, démarrage, redémarrage complet de la machine, puis mesure :

- `beammp-panel` : image construite, conteneur **sain**, `GET /` et `GET /api/info` en **200**,
  base créée, sauvegarde quotidienne écrite ;
- après un **redémarrage de la machine**, le service revient seul, sain, sans rien lancer à la main ;
- `beammp-jeu` : démarre et annonce « Conteneur « jeu » prêt : 0 serveur(s) en marche »,
  sans aucune capacité (`--cap-drop ALL`), sur le réseau de l'hôte, avec l'identité du compte
  (`id -u` dans le conteneur = l'uid du compte grâce à `UserNS=keep-id`).

Trois pièges mesurés, corrigés dans les unités :

1. **Un guillemet double fermant est mangé** par systemd dans une valeur Quadlet : le test de santé
   échouait sur « Unterminated quoted string » alors que la même commande rendait 200 à la main.
   Écrire la commande avec des **guillemets simples à l'extérieur**.
2. **Une unité `.build` est tuée au bout de 90 s** (délai par défaut de systemd) : une construction
   avec pip ou Node dépasse largement. D'où `[Service] TimeoutStartSec=0`.
3. **`[Install]` suffit à démarrer au boot** : Quadlet pose lui-même le lien vers `default.target`,
   sans `systemctl enable`. Pour l'équivalent d'un profil Compose, il faut **ne pas** mettre de
   section `[Install]` — c'est le cas de `beammp-jeu.container`.
