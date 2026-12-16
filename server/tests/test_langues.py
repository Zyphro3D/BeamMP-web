"""Les 8 langues portent les mêmes clés, aucune vide, placeholders intacts.

Ce contrôle existe à cause de deux incidents : une traduction déléguée au modèle
local est revenue tronquée (russe incomplet) avec une clé mal orthographiée, qui
serait partie en production ; et la refonte a laissé 60 clés absentes dans six
langues pendant plusieurs lots sans que rien ne le signale.

`fr.json` fait référence : c'est la langue dans laquelle les écrans sont écrits.
Une clé présente ailleurs mais absente de `fr.json` est un reste d'un écran
retiré — toléré (elle n'est plus affichée nulle part), mais pas l'inverse : une
clé de `fr.json` absente d'une langue affiche la clé brute à l'écran.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

LOCALES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "locales"
PLACEHOLDER = re.compile(r"\{\w+\}")


def _plat(valeur: dict, prefixe: str = "") -> dict[str, str]:
    plat: dict[str, str] = {}
    for cle, v in valeur.items():
        if isinstance(v, dict):
            plat.update(_plat(v, f"{prefixe}{cle}."))
        else:
            plat[f"{prefixe}{cle}"] = v
    return plat


def _langues() -> dict[str, dict[str, str]]:
    fichiers = sorted(LOCALES.glob("*.json"))
    assert len(fichiers) == 8, f"8 langues attendues, {len(fichiers)} trouvées : le chemin a changé ?"
    return {f.stem: _plat(json.loads(f.read_text(encoding="utf-8"))) for f in fichiers}


def test_aucune_cle_ne_manque_dans_une_langue():
    langues = _langues()
    reference = langues["fr"]
    assert len(reference) > 500, "référence suspecte : fr.json paraît vide"
    manquantes = {
        nom: sorted(k for k in reference if k not in t)
        for nom, t in langues.items()
        if any(k not in t for k in reference)
    }
    assert not manquantes, f"clés absentes : {manquantes}"


def test_aucune_traduction_vide():
    langues = _langues()
    vides = {
        nom: sorted(k for k, v in t.items() if isinstance(v, str) and not v.strip())
        for nom, t in langues.items()
        if any(isinstance(v, str) and not v.strip() for v in t.values())
    }
    assert not vides, f"traductions vides : {vides}"


def test_les_placeholders_survivent_a_la_traduction():
    """Un {v} perdu en route affiche une phrase amputée, jamais une erreur : rien ne le dirait."""
    langues = _langues()
    reference = langues["fr"]
    casses: dict[str, list[str]] = {}
    for nom, t in langues.items():
        fautifs = [
            k
            for k, v in reference.items()
            if isinstance(v, str)
            and PLACEHOLDER.search(v)
            and k in t
            and set(PLACEHOLDER.findall(v)) != set(PLACEHOLDER.findall(t[k]))
        ]
        if fautifs:
            casses[nom] = sorted(fautifs)
    assert not casses, f"placeholders perdus ou renommés : {casses}"
