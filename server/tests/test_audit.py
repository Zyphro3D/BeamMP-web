"""Journal d'audit (P8) : qui a fait quoi, d'où — et jamais un secret."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from beammp_panel import audit
from beammp_panel.db import db


def test_le_journal_est_reserve_au_super_admin(client, admin):
    assert admin.get("/api/admin/audit").status_code == 200
    client.post("/api/auth/logout")
    assert client.get("/api/admin/audit").status_code == 401


def test_une_creation_de_compte_laisse_une_trace(admin):
    admin.post("/api/admin/users", json={"username": "copilote", "password": "motdepasse-1", "role": "admin"})
    lignes = admin.get("/api/admin/audit").json()["lines"]
    ligne = next(l for l in lignes if l["action"] == "compte_cree")
    assert ligne["username"] == "boss"        # qui
    assert ligne["target"] == "copilote"      # sur qui
    assert '"role": "admin"' in ligne["details"]
    assert ligne["at"]


def test_le_mot_de_passe_n_entre_jamais_dans_le_journal(admin):
    r = admin.post("/api/admin/users", json={"username": "copilote2", "password": "secret-en-clair-1", "role": "admin"})
    assert r.status_code == 200, r.text
    uid = r.json()["id"]
    admin.patch(f"/api/admin/users/{uid}/password", json={"password": "un-autre-secret-2"})
    tout = admin.get("/api/admin/audit").text
    assert "secret-en-clair-1" not in tout
    assert "un-autre-secret-2" not in tout
    assert "mot_de_passe_change" in tout


def test_une_authkey_ne_sort_pas_meme_dans_les_details(admin):
    r = admin.patch("/api/i/default/config", json={"AuthKey": "cle-tres-secrete-9999", "MaxPlayers": "12"})
    assert r.status_code == 200, r.text
    tout = admin.get("/api/admin/audit").text
    assert "cle-tres-secrete-9999" not in tout
    ligne = next(l for l in admin.get("/api/admin/audit").json()["lines"] if l["action"] == "reglages_serveur")
    # Le journal dit que la clé a changé, pas ce qu'elle vaut.
    assert '"AuthKey": "défini"' in ligne["details"]
    assert "MaxPlayers" in ligne["details"]


def test_les_filtres_et_l_export(admin):
    admin.post("/api/admin/users", json={"username": "pilote-x", "password": "motdepasse-1", "role": "admin"})
    assert all(l["action"] == "compte_cree"
               for l in admin.get("/api/admin/audit?action=compte_cree").json()["lines"])
    assert admin.get("/api/admin/audit?q=pilote-x").json()["lines"]
    assert admin.get("/api/admin/audit?q=jamais-vu").json()["lines"] == []
    csv = admin.get("/api/admin/audit/export")
    assert csv.status_code == 200
    assert "attachment" in csv.headers["content-disposition"]
    assert csv.text.splitlines()[0] == "quand;qui;quoi;sur;serveur;adresse;details"
    assert "pilote-x" in csv.text


def test_les_lignes_trop_vieilles_partent(admin):
    vieux = (datetime.now(timezone.utc) - timedelta(days=400)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    db().run("INSERT INTO audit_log (at, username, action) VALUES (?, 'ancien', 'compte_cree')", [vieux])
    avant = len(admin.get("/api/admin/audit").json()["lines"])
    assert audit.purge() >= 1
    apres = admin.get("/api/admin/audit").json()["lines"]
    assert len(apres) == avant - 1
    assert all(l["username"] != "ancien" for l in apres)


def test_un_journal_cassé_ne_casse_pas_l_action(admin, monkeypatch):
    """Écrire une ligne ne doit jamais faire échouer le geste qu'elle décrit."""
    def explose(*a, **k):
        raise RuntimeError("base indisponible")
    monkeypatch.setattr(audit, "_sans_secret", explose)
    r = admin.post("/api/admin/users", json={"username": "malgre-tout", "password": "motdepasse-1"})
    assert r.status_code == 200, r.text
