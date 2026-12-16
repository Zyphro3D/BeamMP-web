"""Charte §5 : une cible cliquable fait au moins 36 px à la souris (44 px au doigt).

Le contrôle de référence est la mesure au vrai navigateur (`tools/mesure/mesurer.py`), mais elle
ne tourne pas dans la suite de tests. Ce test fige la règle là où elle a été cassée le plus
souvent : le **bouton d'icône**, un `<button>` dont le contenu entier est une icône. Sa taille ne
vient alors que de l'icône (12 à 18 px) et d'un éventuel petit `p-1`/`p-1.5` : 24 à 30 px, loin
des 36 px demandés.

C'est la famille de défaut trouvée le 16/12/2026 sur les écrans Mods et Cartes (todo #7341,
71 cibles), puis sur la croix de fermeture de `Modal` — 18 px, et elle ferme toutes les fenêtres
du panneau. Cette croix-là montre pourquoi la règle ne peut pas se borner au padding : ce bouton
n'en avait aucun, donc une règle visant `p-1.5` le laissait passer.

La règle : un bouton d'icône porte `cible` (36 px), ou `cible-dense` pour une grille serrée qu'on
ne peut pas étaler (palette de couleurs du chat, boutons de mise en forme), ou `data-cible-etendue`
quand la zone est agrandie par un calque `::after`. Les classes `btn*` portent déjà `cible`.
"""
from __future__ import annotations

import re
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2] / "frontend" / "src"

# `Sidebar.tsx` n'est plus référencé (remplacé par `TopBar`) et attend sa suppression, todo #7296.
EXCLUS = {"components/layout/Sidebar.tsx"}

# Un bouton entier : la balise ouvrante, puis son contenu jusqu'au </button> correspondant.
# (Aucun `<button>` imbriqué dans un autre : le HTML l'interdit.)
# `=>` est reconnu comme un tout : sans cela, la flèche d'un `onClick={() => …}` serait prise
# pour la fin de la balise, et la quasi-totalité des boutons échapperait au contrôle.
BOUTON = re.compile(r"<button\b((?:=>|[^>])*)>(.*?)</button>", re.S)

# Contenu qui n'est qu'une icône : un seul élément auto-fermant, du genre <Trash2 size={14} />.
# Les accolades d'un attribut JSX ne contiennent pas de `>` dans ce dépôt (vérifié).
ICONE_SEULE = re.compile(r"^\s*\{?\s*<[A-Z]\w*(?:\s[^<>]*)?/>\s*\}?\s*$", re.S)


def _fichiers() -> list[Path]:
    gardes = [
        p
        for p in sorted(RACINE.rglob("*.tsx"))
        if p.relative_to(RACINE).as_posix() not in EXCLUS
    ]
    assert gardes, "aucun fichier à contrôler : le chemin a changé ?"
    return gardes


def test_un_bouton_d_icone_porte_toujours_une_taille_de_cible():
    fautifs: list[str] = []
    vus = 0
    for p in _fichiers():
        source = p.read_text(encoding="utf-8")
        for m in BOUTON.finditer(source):
            attributs, contenu = m.group(1), m.group(2)
            # Un commentaire JSX avant l'icône ne change rien au fait qu'il n'y a pas de texte.
            contenu = re.sub(r"\{/\*.*?\*/\}", "", contenu, flags=re.S)
            if not ICONE_SEULE.match(contenu):
                continue
            vus += 1
            # `btn`, `btn-accent`, `btn-ghost`, `btn-danger` appliquent déjà `cible`.
            if re.search(r"\bbtn(?:-\w+)?\b", attributs):
                continue
            if "cible" in attributs:  # cible, cible-dense, data-cible-dense, data-cible-etendue
                continue
            ligne = source[: m.start()].count("\n") + 1
            fautifs.append(f"{p.relative_to(RACINE).as_posix()}:{ligne}")
    # Garde-fou contre un test devenu muet : si l'écriture des boutons change et que la
    # reconnaissance ne trouve plus rien, le vert ne voudrait plus rien dire.
    assert vus >= 20, f"seulement {vus} boutons d'icône reconnus : la règle ne reconnaît plus rien"
    assert not fautifs, (
        "boutons d'icône sans taille de cible (charte §5) : " + ", ".join(fautifs)
    )
