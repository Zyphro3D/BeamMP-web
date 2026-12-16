# Mesurer la mise en page du panneau (refonte 12/2026)

Deux outils pour **mesurer** le rendu au navigateur au lieu de l'estimer : 2 thèmes × 4 largeurs
(390, 1440, 2560, 3840), erreurs JS, débordement horizontal, trous dans les grilles (écart de
hauteur dans une même rangée), cibles cliquables sous 34 px, largeur réellement occupée.

```bash
cd frontend && npm run build
python3 tools/mesure/faux-api.py frontend/dist 8099 &     # fausse API, données fictives
.venv/bin/python tools/mesure/mesurer.py http://127.0.0.1:8099/ /chemin/captures
```

- `faux-api.py` sert `frontend/dist` avec une API bouchonnée : **données fictives uniquement**
  (charte §8), aucune connexion à un serveur réel, rien qui touche la prod.
- `mesurer.py` a besoin de Playwright (il est dans le `.venv` du dépôt). Si le navigateur
  téléchargé ne correspond pas à la version de Playwright, `executable_path` en tête de script
  pointe vers le Chromium déjà présent dans `~/.cache/ms-playwright`.
- Pour mesurer un écran du tableau de bord : 4e argument `session`, 5e l'identifiant de l'écran
  (`overview`, `logs`, `library`, `audit`, `backup`, `install`…), 6e un sélecteur à cliquer ensuite.

```bash
.venv/bin/python tools/mesure/mesurer.py http://127.0.0.1:8099/ /chemin/captures library session library
```

- La navigation se fait par l'attribut `data-ecran` du grand menu, **pas** en tapant un mot dans la
  palette : un mot sans résultat (« library » n'existe pas en français) laissait mesurer l'écran
  précédent en croyant mesurer le bon. L'outil compare maintenant le titre de la page au libellé du
  bouton cliqué et **refuse de mesurer** plutôt que de mesurer le mauvais écran.
- `install-modifiable.py` vérifie que les champs de l'écran « Fichier d'installation » agissent
  vraiment (bouton éteint sans modification, requête `PATCH` partie avec la bonne clé, aucune
  variable en lecture seule dotée d'un champ) :

```bash
.venv/bin/python tools/mesure/install-modifiable.py http://127.0.0.1:8099/ /chemin/captures 1440
```

## Contrôler le greffon Lua

`tools/greffon/verifier.py` contrôle la **structure** d'un greffon sans interpréteur Lua :
équilibre des blocs et des parenthèses, fonctions inscrites réellement déclarées, minuteurs
reliés à un événement, et les garde-fous propres à un serveur de production — dont la forme
« échec = on laisse entrer » du gestionnaire `onPlayerAuth`, le seul endroit où une faute
fermerait le serveur à tout le monde.

```bash
python3 tools/greffon/verifier.py server/beammp_panel/greffon/ZyphroConsole/main.lua
```

Il est aussi lancé par la suite de tests (`test_console_greffon.py`), pour qu'une faute de
structure ne parte pas sur un serveur. **Limite assumée** : il ne prouve pas que le greffon
s'exécute. L'exécution réelle demande un interpréteur Lua, qui n'est pas disponible ici.

### Éprouver le comportement du greffon (demande un interpréteur Lua)

`tools/greffon/essai.lua` bouchonne l'API du serveur (MP, Util, FS) et **fait tourner le greffon**
pour éprouver ce que la structure ne dit pas : qu'un blocage refuse avec sa raison, qu'une erreur
d'évaluation **laisse entrer** au lieu de fermer le serveur, qu'un `bannis.json` absent ne bloque
personne et qu'un illisible garde la liste, que le chat n'est pas censuré, que les ordres passent
dans l'ordre de leur numéro sans être rejoués, et qu'un réglage part du bon type.

```bash
tools/greffon/essayer.sh            # ou : tools/greffon/essayer.sh /un/dossier/de/travail
```

Il lui faut `lua5.4` (ou 5.3). **Sans interpréteur, il s'arrête avec le code 2 et le dit** : le
test correspondant de la suite est alors ignoré avec sa raison écrite, jamais vert en silence.
Au 16/12/2026 il n'y a pas d'interpréteur Lua sur la machine de développement, donc le
comportement du greffon **n'a pas encore été éprouvé** — seule sa structure l'est.
