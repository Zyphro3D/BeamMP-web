"""Charte Zyphro « Carbone » : le panneau n'utilise que du gris, du rouge et de l'or.

Décision de Florian du 14/12/2026 pour la refonte du panneau : aucune exception, pas même
pour dire qu'un serveur va bien (le rouge ne sert qu'à ce qui demande un geste, ce qui va
bien n'a pas de couleur, l'état est toujours écrit en toutes lettres). Les jetons sont dans
`frontend/src/index.css` ; ce test empêche une teinte interdite de revenir par une classe
Tailwind ou une couleur en dur.
"""
from __future__ import annotations

import re
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2] / "frontend" / "src"

# Familles Tailwind interdites (le rouge passe par `accent`, l'or par `gold`).
FAMILLES = (
    "orange amber yellow lime green emerald teal cyan sky blue indigo violet purple "
    "fuchsia pink rose red"
).split()
CLASSE = re.compile(r"\b(?:" + "|".join(FAMILLES) + r")-(?:\d{2,3})\b")

# Couleurs en dur : on ne garde que le gris (R≈V≈B), le rouge et l'or de la charte.
HEX = re.compile(r"#([0-9a-fA-F]{6})\b")
HEX_AUTORISES = {
    "e8434d", "d92b36", "b3232d", "a81f29", "96222a",  # rouges de la charte
    "d4b06a", "6b4e14",                                 # ors de la charte
    "d6283a",                                           # bande rouge du logo Zyphro (CHARTE-VIDEO.md)
    # Marques de tiers, gardées par Florian le 16/12/2026 : uniquement les liens sortants
    # Discord et Ko-fi (icône + nom de la marque), nulle part ailleurs dans l'interface.
    "5865f2", "7289da",                                 # Discord
    "ff5e5b",                                           # Ko-fi
}

# Les couleurs du jeu (codes de couleur du chat BeamMP) sont des données, pas de l'interface :
# le panneau doit les montrer telles que le jeu les rend.
IGNORES = {"locales"}
FICHIERS_DONNEES = {"components/ui/BeamMPTextEditor.tsx"}


def _fichiers() -> list[Path]:
    gardes = []
    for p in RACINE.rglob("*"):
        if p.suffix not in {".ts", ".tsx", ".css"}:
            continue
        rel = p.relative_to(RACINE)
        if IGNORES & set(rel.parts) or rel.as_posix() in FICHIERS_DONNEES:
            continue
        gardes.append(p)
    assert gardes, "aucun fichier à contrôler : le chemin a changé ?"
    return gardes


def _gris(valeur: str) -> bool:
    r, v, b = (int(valeur[i : i + 2], 16) for i in (0, 2, 4))
    return max(r, v, b) - min(r, v, b) <= 12


def test_aucune_famille_de_couleur_interdite():
    fautes = []
    for p in _fichiers():
        for num, ligne in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            for m in CLASSE.finditer(ligne):
                fautes.append(f"{p.relative_to(RACINE)}:{num} {m.group(0)}")
    assert not fautes, "classes hors charte (gris, rouge `accent`, or `gold`) :\n" + "\n".join(fautes)


def test_aucune_couleur_en_dur_hors_charte():
    fautes = []
    for p in _fichiers():
        for num, ligne in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            for m in HEX.finditer(ligne):
                val = m.group(1).lower()
                if val in HEX_AUTORISES or _gris(val):
                    continue
                fautes.append(f"{p.relative_to(RACINE)}:{num} #{val}")
    assert not fautes, "couleurs en dur hors charte :\n" + "\n".join(fautes)
