"""Le panneau démarre et se règle sans fichier .env (chantier 12/2026).

Trois promesses tenues ici : la clé de session se fabrique toute seule et tient
d'un démarrage à l'autre ; le premier compte existe avec un mot de passe écrit
dans un fichier privé, qui disparaît quand il change ; et les réglages rangés en
base l'emportent sur l'environnement, qui reste le repli.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from beammp_panel import config as C
from beammp_panel import premier_demarrage, reglages_panneau
from beammp_panel.db import db

from .conftest import login


# ── Clé de session ────────────────────────────────────────────

def test_cle_fabriquee_puis_relue(tmp_path: Path):
    cle = premier_demarrage.cle_de_session(tmp_path)
    assert len(cle) == 64
    assert premier_demarrage.cle_de_session(tmp_path) == cle, "les sessions doivent survivre au redémarrage"


def test_cle_lisible_par_le_seul_proprietaire(tmp_path: Path):
    premier_demarrage.cle_de_session(tmp_path)
    mode = (tmp_path / premier_demarrage.FICHIER_CLE).stat().st_mode
    assert not mode & (stat.S_IRGRP | stat.S_IROTH), "la clé ne doit pas être lisible par les autres comptes"


def test_cle_trop_courte_remplacee(tmp_path: Path):
    (tmp_path / premier_demarrage.FICHIER_CLE).write_text("court")
    assert len(premier_demarrage.cle_de_session(tmp_path)) == 64


def test_demarrage_sans_jwt_secret(env, monkeypatch, tmp_path):
    """Sans JWT_SECRET, le panneau ne refuse plus de démarrer : il fabrique sa clé."""
    from beammp_panel.app import check_startup
    monkeypatch.delenv("JWT_SECRET", raising=False)
    C.set_config(C.load_config())
    check_startup()
    assert len(C.config.jwt_secret) == 64
    assert (Path(C.config.data_dir) / premier_demarrage.FICHIER_CLE).is_file()


def test_jwt_secret_du_depot_toujours_refuse(env, monkeypatch):
    """Une valeur posée à la main et recopiée du dépôt reste une erreur : on ne l'ignore pas en silence."""
    from beammp_panel.app import check_startup
    monkeypatch.setenv("JWT_SECRET", "change-me-generate-with-openssl-rand-hex-32")
    C.set_config(C.load_config())
    with pytest.raises(SystemExit):
        check_startup()


# ── Premier compte ────────────────────────────────────────────

def test_compte_fabrique_et_mot_de_passe_dans_un_fichier(env, monkeypatch):
    from beammp_panel.app import create_app, create_initial_superadmin
    monkeypatch.delenv("SUPERADMIN_USERNAME", raising=False)
    monkeypatch.delenv("SUPERADMIN_PASSWORD", raising=False)
    with TestClient(create_app(start_watchers=False, frontend_dir="")) as client:
        compte = db().one("SELECT username, role FROM users")
        assert compte["username"] == premier_demarrage.COMPTE_PAR_DEFAUT
        assert compte["role"] == "superadmin"
        fichier = Path(C.config.data_dir) / premier_demarrage.FICHIER_PREMIER_ACCES
        assert fichier.is_file()
        texte = fichier.read_text()
        assert not fichier.stat().st_mode & (stat.S_IRGRP | stat.S_IROTH)
        mot = [l.split(": ", 1)[1] for l in texte.splitlines() if l.startswith("Mot de passe")][0]
        # Le mot de passe écrit là est bien celui qui ouvre le panneau.
        r = client.post("/api/auth/login", json={"username": compte["username"], "password": mot})
        assert r.status_code == 200, r.text
        # Et il disparaît dès qu'on le change.
        r = client.patch("/api/auth/password", json={"currentPassword": mot, "newPassword": "un-vrai-mot-de-passe"})
        assert r.status_code == 200, r.text
        assert not fichier.exists()


def test_compte_non_fabrique_si_la_base_en_a_deja_un(client):
    """Avec SUPERADMIN_* posés (cas du fixture), rien d'autre n'est créé."""
    assert db().one("SELECT COUNT(*) AS n FROM users")["n"] == 1
    assert not (Path(C.config.data_dir) / premier_demarrage.FICHIER_PREMIER_ACCES).exists()


def test_un_autre_compte_ne_fait_pas_disparaitre_le_fichier(tmp_path):
    premier_demarrage.noter_premier_acces(tmp_path, "admin", "secret", "http://x/")
    premier_demarrage.oublier_premier_acces(tmp_path, "quelqu-un-dautre")
    assert (tmp_path / premier_demarrage.FICHIER_PREMIER_ACCES).is_file()
    premier_demarrage.oublier_premier_acces(tmp_path, "admin")
    assert not (tmp_path / premier_demarrage.FICHIER_PREMIER_ACCES).exists()


def test_mot_de_passe_jetable_sans_caracteres_ambigus():
    for _ in range(50):
        assert not (set(premier_demarrage.mot_de_passe_jetable()) & set("O0Il1"))


# ── Réglages en base, .env en repli ───────────────────────────

def test_la_base_lemporte_et_le_vide_rend_la_main_au_env(client, monkeypatch):
    monkeypatch.setenv("KOFI_URL", "https://ko-fi.com/depuis-env")
    C.set_config(C.load_config())
    reglages_panneau.appliquer()
    assert C.config.kofi_url == "https://ko-fi.com/depuis-env"

    reglages_panneau.ecrire("kofi_url", "https://ko-fi.com/depuis-la-base")
    reglages_panneau.appliquer()
    assert C.config.kofi_url == "https://ko-fi.com/depuis-la-base"

    reglages_panneau.ecrire("kofi_url", None)
    reglages_panneau.appliquer()
    assert C.config.kofi_url == "https://ko-fi.com/depuis-env", "vider le réglage doit rendre la main au .env"


def test_booleen_range_en_base(client):
    reglages_panneau.ecrire("cookie_secure", "true")
    reglages_panneau.appliquer()
    assert C.config.cookie_secure is True
    reglages_panneau.ecrire("cookie_secure", "false")
    reglages_panneau.appliquer()
    assert C.config.cookie_secure is False


def test_ecran_installation_change_un_reglage(client):
    login(client)
    r = client.patch("/api/admin/install", json={"cle": "SERVER_DESCRIPTION", "valeur": "Serveur entre amis"})
    assert r.status_code == 200, r.text
    assert r.json()["redemarrage"] is False
    assert C.config.server_description == "Serveur entre amis"
    # La page publique le dit tout de suite, sans redémarrage.
    assert client.get("/api/info").json()["serverDescription"] == "Serveur entre amis"
    ligne = [v for v in r.json()["variables"] if v["cle"] == "SERVER_DESCRIPTION"][0]
    assert ligne["modifiable"] and ligne["source"] == "base"


def test_reglage_qui_demande_un_redemarrage_le_dit(client):
    login(client)
    r = client.patch("/api/admin/install", json={"cle": "ALLOWED_ORIGIN", "valeur": "https://panel.exemple.fr"})
    assert r.status_code == 200, r.text
    assert r.json()["redemarrage"] is True


def test_variable_non_modifiable_refusee(client):
    login(client)
    for cle in ("JWT_SECRET", "DATA_DIR", "BEAMMP_SERVER_EXE", "PORT"):
        r = client.patch("/api/admin/install", json={"cle": cle, "valeur": "peu importe"})
        assert r.status_code == 400, f"{cle} ne doit pas se changer depuis le panneau"


def test_un_admin_simple_ne_change_rien(client):
    login(client)
    client.post("/api/admin/users", json={"username": "copain", "password": "motdepasse-copain", "role": "admin"})
    client.post("/api/auth/logout")
    login(client, "copain", "motdepasse-copain")
    r = client.patch("/api/admin/install", json={"cle": "KOFI_URL", "valeur": "https://ko-fi.com/x"})
    assert r.status_code == 403


def test_aucun_secret_ne_sort_de_lecran(client):
    login(client)
    for v in client.get("/api/admin/install").json()["variables"]:
        if v["secret"]:
            assert v["valeur"] == "", f"{v['cle']} ne doit jamais sortir en clair"
            assert not v.get("modifiable")
