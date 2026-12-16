"""Lot 5 : les routes de la console en jeu.

Ce qui compte ici n'est pas que les gestes marchent, c'est qu'ils soient **refusés** quand le
greffon ne tourne pas : un panneau n'offre pas un geste qu'il ne peut pas tenir (règle du lot 2).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from beammp_panel import config as C, console
from beammp_panel.db import db

URL = "/api/i/default/console"


@pytest.fixture()
def inst(env):
    return C.config.instances[0]


def _greffon_en_marche(inst, joueurs=None):
    """Greffon posé et état frais : l'API doit accepter les gestes."""
    console.poser(inst)
    Path(console._chemin(inst, console.ETAT_FILE)).write_text(json.dumps({
        "horodatage": int(time.time()),
        "version": console.version_livree(),
        "dernier_seq": 0,
        "executions": [],
        "nombre": len(joueurs or []),
        "joueurs": joueurs or [],
        "bannis": {"nombre": 0, "erreur": None},
    }))


JOUEUR = {"id": 3, "nom": "Pilote03", "identifiants": {"beammp": "9981"},
          "invite": False, "vehicules": 1}


# --- qui peut quoi -----------------------------------------------------------

def test_poser_le_greffon_demande_le_super_admin(admin, client, inst):
    zed = admin.post("/api/admin/users", json={"username": "Zed", "password": "motdepasse-zed"}).json()
    assert zed["role"] == "admin"      # admin et super-admin sont les deux seuls rôles (3.6)
    admin.post("/api/auth/logout")
    from .conftest import login
    login(client, "Zed", "motdepasse-zed")
    # Un admin voit la console…
    assert client.get(URL).status_code == 200
    # … mais ne dépose pas de fichier dans Resources/Server.
    assert client.post(f"{URL}/install").status_code == 403


# --- la promesse : pas de geste dans le vide ---------------------------------

def test_sans_greffon_les_gestes_sont_refuses(admin, inst):
    vu = admin.get(URL).json()
    assert vu["installe"] is False and vu["joueurs"] == []
    for chemin, corps in ((f"{URL}/dire", {"texte": "coucou"}),
                          (f"{URL}/expulser", {"id": 3})):
        r = admin.post(chemin, json=corps)
        assert r.status_code == 409, chemin
        assert "pas posé" in r.json()["error"]


def test_greffon_pose_mais_muet_les_gestes_sont_refuses(admin, inst):
    """Posé n'est pas chargé : BeamMP ne lit un greffon qu'au démarrage du serveur."""
    console.poser(inst)
    r = admin.post(f"{URL}/dire", json={"texte": "coucou"})
    assert r.status_code == 409
    assert "ne répond pas" in r.json()["error"]


def test_sans_session_rien_n_est_lisible(client):
    assert client.get(URL).status_code == 401
    assert client.post(f"{URL}/dire", json={"texte": "coucou"}).status_code == 401


def test_un_etat_perime_vaut_un_greffon_arrete(admin, inst):
    _greffon_en_marche(inst)
    chemin = Path(console._chemin(inst, console.ETAT_FILE))
    vieux = json.loads(chemin.read_text())
    vieux["horodatage"] = int(time.time()) - console.ETAT_FRAIS_S - 5
    chemin.write_text(json.dumps(vieux))
    assert admin.post(f"{URL}/dire", json={"texte": "coucou"}).status_code == 409


# --- les gestes ---------------------------------------------------------------

def test_poser_le_greffon_dit_qu_il_faut_redemarrer(admin, inst):
    r = admin.post(f"{URL}/install")
    assert r.status_code == 200
    assert r.json()["redemarrage_requis"] is True
    assert console.installe(inst)
    # La liste de blocage part avec, même vide : le greffon la lit dès son premier tour.
    assert json.loads(Path(console._chemin(inst, console.BANNIS_FILE)).read_text()) == {
        "version": 1, "bannis": []}


def test_dire_et_expulser_deposent_un_ordre_et_passent_au_journal(admin, inst):
    _greffon_en_marche(inst, [JOUEUR])
    assert admin.post(f"{URL}/dire", json={"texte": "On ferme dans 10 min"}).status_code == 200
    assert admin.post(f"{URL}/expulser", json={"id": 3, "raison": "pare-chocs"}).status_code == 200
    file = json.loads(Path(console._chemin(inst, console.ORDRES_FILE)).read_text())["ordres"]
    assert [o["action"] for o in file] == ["dire", "expulser"]
    assert file[1]["raison"] == "pare-chocs"
    actions = {l["action"] for l in db().all("SELECT action FROM audit_log")}
    assert {"console_message", "joueur_expulse"} <= actions


def test_un_texte_vide_est_refuse(admin, inst):
    _greffon_en_marche(inst)
    assert admin.post(f"{URL}/dire", json={"texte": "   "}).status_code == 400
    assert admin.post(f"{URL}/dire", json={"texte": "x" * 401}).status_code == 400


def test_la_console_montre_les_joueurs_et_les_cles_vues(admin, inst):
    _greffon_en_marche(inst, [JOUEUR])
    vu = admin.get(URL).json()
    assert [j["nom"] for j in vu["joueurs"]] == ["Pilote03"]
    assert vu["etat"]["frais"] is True
    # Les clés proposées sont celles que le greffon a vraiment vues, plus `nom`.
    assert vu["cles_identifiants"] == ["beammp", "nom"]


# --- les blocages ---------------------------------------------------------------

def test_un_blocage_est_enregistre_et_recopie_au_greffon(admin, inst):
    _greffon_en_marche(inst)
    r = admin.post(f"{URL}/blocages", json={"cle": "beammp", "valeur": "9981",
                                            "nom": "Pilote03", "raison": "insultes"})
    assert r.status_code == 200
    assert [b["valeur"] for b in r.json()["blocages"]] == ["9981"]
    ecrit = json.loads(Path(console._chemin(inst, console.BANNIS_FILE)).read_text())
    assert ecrit["bannis"][0]["raison"] == "insultes"
    assert ecrit["bannis"][0]["jusqu_a"] is None


def test_bloquer_un_joueur_connecte_le_fait_partir_tout_de_suite(admin, inst):
    _greffon_en_marche(inst, [JOUEUR])
    r = admin.post(f"{URL}/blocages", json={"cle": "beammp", "valeur": "9981", "id": 3,
                                            "raison": "insultes"})
    assert r.json()["expulse_maintenant"] is True
    file = json.loads(Path(console._chemin(inst, console.ORDRES_FILE)).read_text())["ordres"]
    assert file[0]["action"] == "bannir" and file[0]["id"] == 3


def test_bloquer_un_joueur_absent_n_est_pas_une_erreur(admin, inst):
    """Le blocage agira à sa prochaine connexion : c'est tout l'intérêt de la liste."""
    _greffon_en_marche(inst)
    r = admin.post(f"{URL}/blocages", json={"cle": "beammp", "valeur": "9981", "id": 3})
    assert r.status_code == 200
    # Pas de greffon pour l'expulser ? Il n'y a pas de joueur non plus : rien à faire.
    assert r.json()["expulse_maintenant"] is True


def test_un_blocage_marche_meme_sans_greffon_pose(admin, inst):
    """La liste est la propriété du panneau : on peut la préparer avant de poser le greffon."""
    r = admin.post(f"{URL}/blocages", json={"cle": "nom", "valeur": "Gêneur"})
    assert r.status_code == 200
    assert r.json()["expulse_maintenant"] is False


def test_le_meme_blocage_deux_fois_est_refuse(admin, inst):
    admin.post(f"{URL}/blocages", json={"cle": "beammp", "valeur": "9981"})
    r = admin.post(f"{URL}/blocages", json={"cle": "beammp", "valeur": "9981"})
    assert r.status_code == 409


def test_une_date_de_fin_illisible_est_refusee_avant_d_ecrire(admin, inst):
    r = admin.post(f"{URL}/blocages", json={"cle": "beammp", "valeur": "9981",
                                            "jusqu_a": "la semaine prochaine"})
    assert r.status_code == 400
    assert db().all("SELECT id FROM blocages") == []


def test_une_date_de_fin_part_en_secondes_au_greffon(admin, inst):
    _greffon_en_marche(inst)
    admin.post(f"{URL}/blocages", json={"cle": "beammp", "valeur": "9981",
                                        "jusqu_a": "2027-01-01T00:00:00+00:00"})
    ecrit = json.loads(Path(console._chemin(inst, console.BANNIS_FILE)).read_text())
    assert ecrit["bannis"][0]["jusqu_a"] == 1_798_761_600


def test_deblocage(admin, inst):
    _greffon_en_marche(inst)
    cree = admin.post(f"{URL}/blocages", json={"cle": "beammp", "valeur": "9981"}).json()
    ident = cree["blocages"][0]["id"]
    assert admin.delete(f"{URL}/blocages/{ident}").status_code == 200
    assert json.loads(Path(console._chemin(inst, console.BANNIS_FILE)).read_text())["bannis"] == []
    assert admin.delete(f"{URL}/blocages/{ident}").status_code == 404
    actions = {l["action"] for l in db().all("SELECT action FROM audit_log")}
    assert {"joueur_bloque", "joueur_debloque"} <= actions


# --- le chat ---------------------------------------------------------------

def test_le_chat_se_lit_par_tranches(admin, inst):
    console.poser(inst)
    Path(console._chemin(inst, console.CHAT_FILE)).write_text(json.dumps({
        "dernier": 2,
        "messages": [{"n": 1, "id": 1, "nom": "A", "texte": "un", "horodatage": 1},
                     {"n": 2, "id": 1, "nom": "A", "texte": "deux", "horodatage": 2}],
    }))
    assert [m["texte"] for m in admin.get(f"{URL}/chat").json()["messages"]] == ["un", "deux"]
    assert [m["texte"] for m in admin.get(f"{URL}/chat?depuis=1").json()["messages"]] == ["deux"]
    assert admin.get(f"{URL}/chat?depuis=abc").status_code == 400
