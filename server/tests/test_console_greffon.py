"""Lot 5 : le greffon ZyphroConsole et l'échange de fichiers avec lui.

Ce qui est éprouvé ici est la moitié Python : poser le greffon, numéroter les ordres, recopier la
liste de blocage, lire l'état et le chat. Le Lua est contrôlé à deux niveaux :
- `tools/greffon/verifier.py` : la structure, sans interpréteur. Toujours lancé.
- `tools/greffon/essayer.sh` : le **comportement**, en faisant tourner le greffon sur des bouchons
  de l'API BeamMP. Il demande un interpréteur Lua ; quand il n'y en a pas, le test est **ignoré
  avec sa raison écrite**, jamais vert en silence.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from beammp_panel import config as C, console


@pytest.fixture()
def inst(env):
    return C.config.instances[0]


def test_la_source_du_greffon_est_livree_avec_le_panneau():
    assert Path(console.SOURCE_LUA).is_file()
    assert console.version_livree()          # VERSION se lit bien dans main.lua


def test_le_lua_passe_le_controle_de_structure():
    verifier = Path(__file__).resolve().parents[2] / "tools" / "greffon" / "verifier.py"
    r = subprocess.run([sys.executable, str(verifier), console.SOURCE_LUA],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_le_lua_fait_vraiment_ce_qu_il_annonce(tmp_path):
    """Le greffon tourné pour de vrai : blocage qui refuse, erreur qui LAISSE ENTRER, chat non
    censuré, ordres ni rejoués ni perdus, réglage du bon type. Sans interpréteur Lua, le test est
    ignoré — un vert sans interpréteur ne voudrait rien dire."""
    depot = Path(__file__).resolve().parents[2]
    r = subprocess.run([str(depot / "tools" / "greffon" / "essayer.sh"), str(tmp_path / "srv")],
                       capture_output=True, text=True)
    if r.returncode == 2 and "Aucun interprét" in r.stderr:
        pytest.skip("pas d'interpréteur Lua ici : le COMPORTEMENT du greffon n'est pas éprouvé, "
                    "seulement sa structure (voir tools/greffon/essayer.sh)")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "0 en échec" in r.stdout, r.stdout
    # Garde-fou contre un banc devenu muet : s'il ne déroule plus ses contrôles, un « 0 en échec »
    # ne voudrait plus rien dire. Le banc en compte 32.
    passes = int(re.search(r"(\d+) contrôles passés", r.stdout).group(1))
    assert passes >= 30, r.stdout


def test_poser_met_le_greffon_sous_server_et_l_echange_ailleurs(inst):
    assert not console.installe(inst)
    console.poser(inst)
    assert console.installe(inst)
    assert console.version_installee(inst) == console.version_livree()

    greffon = Path(console._dossier_greffon(inst))
    echange = Path(console._dossier_echange(inst))
    assert echange.is_dir()
    # Piège #4836 : le surveillant de rechargement de BeamMP inspecte Resources/Server/ et
    # remplit le journal d'avertissements pour tout fichier d'échange qui s'y trouve.
    assert "Server" in greffon.parts
    assert "Server" not in echange.parts


def test_une_action_inconnue_est_refusee(inst):
    with pytest.raises(ValueError):
        console.envoyer_ordre(inst, "formater_le_disque")


def _file(inst) -> list[dict]:
    return json.loads(Path(console._chemin(inst, console.ORDRES_FILE)).read_text())["ordres"]


def test_les_ordres_s_empilent_sans_s_ecraser(inst):
    console.poser(inst)
    assert console.envoyer_ordre(inst, "dire", texte="bonjour") == 1
    assert console.envoyer_ordre(inst, "expulser", id=3) == 2
    file = _file(inst)
    assert [o["action"] for o in file] == ["dire", "expulser"]
    assert file[0]["texte"] == "bonjour"


def _ecrire_etat(inst, **champs):
    Path(console._chemin(inst, console.ETAT_FILE)).write_text(json.dumps(champs))


def test_un_ordre_execute_quitte_la_file(inst):
    console.poser(inst)
    console.envoyer_ordre(inst, "dire", texte="un")
    _ecrire_etat(inst, horodatage=1_000, dernier_seq=1, executions=[{"seq": 1, "action": "dire"}])
    console.envoyer_ordre(inst, "dire", texte="deux", maintenant=1_000)
    assert [o["texte"] for o in _file(inst)] == ["deux"]


def test_un_ordre_jamais_pris_est_perime_au_lieu_d_etre_rejoue(inst):
    """Un serveur rallumé le lendemain ne doit pas déverser d'un coup les annonces de la veille."""
    console.poser(inst)
    console.envoyer_ordre(inst, "dire", texte="hier", maintenant=1_000)
    console.envoyer_ordre(inst, "dire", texte="aujourd'hui",
                          maintenant=1_000 + console.ORDRE_PERIME_S + 1)
    assert [o["texte"] for o in _file(inst)] == ["aujourd'hui"]


def test_le_numero_repart_de_ce_que_le_greffon_a_deja_vu(inst):
    """Greffon redémarré, file vide, exécutions oubliées : sans `dernier_seq`, le panneau
    repartirait à 1 et le greffon ignorerait l'ordre en silence."""
    console.poser(inst)
    _ecrire_etat(inst, horodatage=1_000, dernier_seq=42, executions=[])
    assert console.envoyer_ordre(inst, "dire", texte="suite", maintenant=1_000) == 43


def test_l_etat_dit_s_il_est_frais(inst):
    console.poser(inst)
    assert console.lire_etat(inst) is None                    # rien d'écrit encore
    _ecrire_etat(inst, horodatage=1_000, version="1.0.0", bannis={"nombre": 3, "erreur": None})
    frais = console.lire_etat(inst, maintenant=1_000 + 2)
    assert frais["frais"] is True and frais["blocages_charges"] == 3
    vieux = console.lire_etat(inst, maintenant=1_000 + console.ETAT_FRAIS_S + 1)
    assert vieux["frais"] is False


def test_un_etat_illisible_ne_fait_pas_tomber_le_panneau(inst):
    console.poser(inst)
    Path(console._chemin(inst, console.ETAT_FILE)).write_text("{ pas du json")
    assert console.lire_etat(inst) is None


def test_le_chat_ne_rend_que_les_messages_nouveaux(inst):
    console.poser(inst)
    Path(console._chemin(inst, console.CHAT_FILE)).write_text(json.dumps({
        "dernier": 3,
        "messages": [{"n": 1, "id": 1, "nom": "A", "texte": "un", "horodatage": 1},
                     {"n": 2, "id": 2, "nom": "B", "texte": "deux", "horodatage": 2},
                     {"n": 3, "id": 2, "nom": "B", "texte": "trois", "horodatage": 3}],
    }))
    tout = console.lire_chat(inst)
    assert [m["texte"] for m in tout["messages"]] == ["un", "deux", "trois"]
    suite = console.lire_chat(inst, depuis=2)
    assert [m["texte"] for m in suite["messages"]] == ["trois"]
    assert suite["dernier"] == 3


def test_la_liste_de_blocage_part_telle_quelle_au_greffon(inst):
    console.poser(inst)
    console.ecrire_bannis(inst, [
        {"cle": "beammp", "valeur": "12345", "nom": "Pilote01", "raison": "insultes",
         "jusqu_a_epoch": 1_700_000_000},
        {"cle": "nom", "valeur": "Gêneur", "nom": "", "raison": "", "jusqu_a_epoch": None},
    ])
    ecrit = json.loads(Path(console._chemin(inst, console.BANNIS_FILE)).read_text())
    assert ecrit["version"] == 1
    assert ecrit["bannis"][0] == {"cle": "beammp", "valeur": "12345", "nom": "Pilote01",
                                  "raison": "insultes", "jusqu_a": 1_700_000_000}
    # Sans fin : le greffon lit `jusqu_a` nul comme « pour toujours ».
    assert ecrit["bannis"][1]["jusqu_a"] is None


def test_la_table_des_blocages_existe(client):
    from beammp_panel.db import db
    noms = {r["name"] for r in db().all("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "blocages" in noms
