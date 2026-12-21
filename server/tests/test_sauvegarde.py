"""Sauvegarde et restauration (P9) : vérifiée avant, filet pris juste avant."""

from __future__ import annotations

import os
import sqlite3
import zipfile
from pathlib import Path

import pytest

from beammp_panel import backup
from beammp_panel import config as C
from beammp_panel.db import db


def test_creer_une_archive_lisible(admin):
    r = admin.post("/api/admin/backups")
    assert r.status_code == 201, r.text
    nom = r.json()["name"]
    chemin = Path(backup.chemin(nom))
    assert chemin.is_file()
    with zipfile.ZipFile(chemin) as zf:
        assert backup.NOM_BASE in zf.namelist()
        assert zf.testzip() is None
    assert [a["name"] for a in admin.get("/api/admin/backups").json()["items"]] == [nom]


def test_la_base_sauvegardee_est_ouvrable_et_complete(admin):
    nom = admin.post("/api/admin/backups").json()["name"]
    bilan = admin.post(f"/api/admin/backups/{nom}/verify").json()
    assert bilan["ok"] is True
    # Le compte super-admin de l'essai est bien dedans : l'archive n'est pas vide.
    assert bilan["tables"]["users"] >= 1


def test_une_archive_abimee_est_refusee_et_ne_restaure_rien(admin):
    nom = admin.post("/api/admin/backups").json()["name"]
    Path(backup.chemin(nom)).write_bytes(b"ceci n'est pas un zip")
    assert admin.post(f"/api/admin/backups/{nom}/verify").json()["ok"] is False
    r = admin.post(f"/api/admin/backups/{nom}/restore")
    assert r.status_code == 409
    # La base en service n'a pas bougé : le panneau répond toujours.
    assert admin.get("/api/admin/users").status_code == 200


def test_restaurer_remet_les_donnees_et_prend_un_filet(admin):
    admin.post("/api/admin/users", json={"username": "avant-archive", "password": "motdepasse-1"})
    nom = admin.post("/api/admin/backups").json()["name"]
    # Un changement après l'archive : il doit disparaître à la restauration.
    admin.post("/api/admin/users", json={"username": "apres-archive", "password": "motdepasse-1"})
    assert db().one("SELECT id FROM users WHERE username = 'apres-archive'")

    r = admin.post(f"/api/admin/backups/{nom}/restore")
    assert r.status_code == 200, r.text
    bilan = r.json()
    assert bilan["restored"] == nom
    # Le filet existe vraiment, et il contient l'état d'avant la restauration.
    filet = Path(backup.chemin(bilan["safety"]))
    assert filet.is_file()
    with zipfile.ZipFile(filet) as zf, zf.open(backup.NOM_BASE) as source:
        copie = filet.with_suffix(".verif.db")
        copie.write_bytes(source.read())
    with sqlite3.connect(copie) as cx:
        noms = {r[0] for r in cx.execute("SELECT username FROM users")}
    assert "apres-archive" in noms      # le filet garde ce qui allait être écrasé
    copie.unlink()

    assert db().one("SELECT id FROM users WHERE username = 'avant-archive'")
    assert db().one("SELECT id FROM users WHERE username = 'apres-archive'") is None


def test_les_images_voyagent_avec_la_base(admin, env):
    image = Path(C.config.images_path)
    image.mkdir(parents=True, exist_ok=True)
    (image / "vignette.webp").write_bytes(b"RIFF....WEBP")
    nom = admin.post("/api/admin/backups").json()["name"]
    (image / "vignette.webp").unlink()
    admin.post(f"/api/admin/backups/{nom}/restore")
    assert (image / "vignette.webp").read_bytes() == b"RIFF....WEBP"


def test_les_vieilles_archives_sont_purgees(admin):
    for _ in range(backup.GARDEES + 2):
        backup.creer()
    assert len(backup.lister()) == backup.GARDEES


def test_telechargement_et_nom_d_archive(admin):
    nom = admin.post("/api/admin/backups").json()["name"]
    r = admin.get(f"/api/admin/backups/{nom}/download")
    assert r.status_code == 200
    assert r.content[:2] == b"PK"
    assert nom in r.headers["content-disposition"]
    assert admin.get("/api/admin/backups/inconnue.zip/download").status_code == 404


def test_tout_est_reserve_au_super_admin(client, admin):
    client.post("/api/auth/logout")
    for chemin_api in ("/api/admin/backups",):
        assert client.get(chemin_api).status_code == 401
    assert client.post("/api/admin/backups").status_code == 401


@pytest.mark.skipif(not os.path.isdir("/proc/self/fd"), reason="lit les fichiers ouverts dans /proc")
def test_aucun_fichier_efface_encore_ouvert(admin, monkeypatch):
    """Windows refuse d'effacer un fichier ouvert : la sauvegarde y rendait une erreur 500 (essai du 21/12/2026).
    Linux laisse faire, donc on regarde ici ce qui est ouvert au moment d'effacer."""
    fautifs = []
    vrai = os.remove

    def remove(chemin):
        ouverts = set()
        for fd in os.listdir("/proc/self/fd"):
            try:
                ouverts.add(os.readlink(f"/proc/self/fd/{fd}"))
            except OSError:
                pass
        if os.path.realpath(chemin) in ouverts:
            fautifs.append(os.path.basename(chemin))
        vrai(chemin)

    monkeypatch.setattr(os, "remove", remove)
    nom = backup.creer()["name"]
    assert backup.verifier(nom)["ok"]
    backup.restaurer(nom)
    assert fautifs == []
