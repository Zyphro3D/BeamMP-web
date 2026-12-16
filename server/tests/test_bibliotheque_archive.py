"""Bibliothèque (P7) : ranger de côté plutôt que supprimer."""

from __future__ import annotations

import os
import sys

import pytest
from starlette.testclient import TestClient

from beammp_panel import config as C
from beammp_panel import library, supervisor
from beammp_panel.app import create_app

from .conftest import login
from .test_runner import make_exe

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="exécutable factice")


@pytest.fixture()
def biblio(env, monkeypatch):
    """La bibliothèque commune n'existe que si les serveurs tournent sous le panneau."""
    chemin = env / "bibliotheque"
    chemin.mkdir()
    monkeypatch.setenv("BEAMMP_SERVER_EXE", str(make_exe(env / "srv" / "BeamMP-Server")))
    monkeypatch.setenv("BEAMMP_SERVERS_PATH", str(env / "servers"))
    monkeypatch.setenv("BEAMMP_LIBRARY_PATH", str(chemin))
    C.set_config(C.load_config())
    supervisor._servers.clear()
    (chemin / "paquet.zip").write_bytes(b"PK\x03\x04 contenu d'essai")
    return chemin


@pytest.fixture()
def admin(biblio):
    with TestClient(create_app(start_watchers=False, frontend_dir="")) as c:
        login(c)
        yield c


def test_ranger_sort_le_zip_sans_l_effacer(admin, biblio):
    r = admin.post("/api/library/paquet.zip/archive")
    assert r.status_code == 200, r.text
    assert not (biblio / "paquet.zip").exists()
    # Le fichier est toujours là, dans le dossier d'archive, avec son contenu.
    range_ = biblio / library.ARCHIVE_DIR / "paquet.zip"
    assert range_.read_bytes() == b"PK\x03\x04 contenu d'essai"
    # Et il n'apparaît plus dans la bibliothèque.
    assert admin.get("/api/library").json()["items"] == []
    assert admin.get("/api/library/archived").json()["items"] == [
        {"filename": "paquet.zip", "size": os.path.getsize(range_)}]


def test_remettre_un_zip_range(admin, biblio):
    admin.post("/api/library/paquet.zip/archive")
    assert admin.post("/api/library/paquet.zip/restore").status_code == 200
    assert (biblio / "paquet.zip").exists()
    assert admin.get("/api/library/archived").json()["items"] == []


def test_remettre_n_ecrase_jamais_un_zip_du_meme_nom(admin, biblio):
    admin.post("/api/library/paquet.zip/archive")
    (biblio / "paquet.zip").write_bytes(b"PK\x03\x04 un autre paquet")
    assert admin.post("/api/library/paquet.zip/restore").status_code == 409
    assert (biblio / "paquet.zip").read_bytes() == b"PK\x03\x04 un autre paquet"


def test_ranger_un_zip_encore_utilise_est_refuse(admin, biblio):
    from beammp_panel.db import db, now_iso
    db().run("INSERT INTO mods (instance_id, filename, name, type, active, created_at) "
             "VALUES ('default', 'paquet.zip', 'Paquet', 'mod', 1, ?)", [now_iso()])
    assert admin.post("/api/library/paquet.zip/archive").status_code == 409
    assert (biblio / "paquet.zip").exists()


def test_un_zip_absent_de_la_bibliotheque_est_refuse(admin, biblio):
    assert admin.post("/api/library/inconnu.zip/archive").status_code == 404
    assert admin.post("/api/library/inconnu.zip/restore").status_code == 404


def test_un_nom_qui_sort_du_dossier_est_refuse(admin, biblio):
    """Le nom reçu doit être un simple nom de fichier, sinon la route refuse avant tout accès disque.

    Le routeur ne laisse déjà pas passer un chemin avec des séparateurs ; le filet de la route
    (`safe_basename`) est éprouvé ici directement, c'est lui qui garantit le refus."""
    from beammp_panel.files import safe_basename
    # (Pas de cas avec des antislashs : sur Linux ce n'est pas un séparateur, et le panneau
    #  qui sert la bibliothèque commune tourne sous Linux.)
    for mauvais in ("../../etc/passwd", "/etc/passwd", "..", ".", ""):
        assert safe_basename(mauvais) is None, mauvais
    assert safe_basename("paquet.zip") == "paquet.zip"
