"""Fiche joueur (P6) : historique des passages, note et suivi."""

from __future__ import annotations

import asyncio

from beammp_panel import config as C
from beammp_panel import logwatch
from beammp_panel.db import db


def _passage(username: str, secondes: float = 0.0) -> None:
    """Une arrivée puis un départ, comme le surveillant de journal les voit."""
    inst = C.config.instances[0]
    asyncio.run(logwatch.handle_join(inst, username))
    if secondes:
        logwatch._sessions[f"{inst.id}:{username}"] -= secondes
    asyncio.run(logwatch.handle_leave(inst, username))


def test_fiche_d_un_joueur_inconnu(admin):
    assert admin.get("/api/admin/i/default/players/Fantome").status_code == 404


def test_la_fiche_donne_les_totaux_et_les_passages(admin):
    _passage("Pilote01", secondes=120)
    _passage("Pilote01", secondes=60)
    f = admin.get("/api/admin/i/default/players/Pilote01").json()
    assert f["player"]["connection_count"] == 2
    assert f["player"]["total_seconds"] >= 180
    assert len(f["sessions"]) == 2
    # Le plus récent d'abord, et chaque passage porte sa durée.
    assert all(s["seconds"] is not None and s["left_at"] for s in f["sessions"])
    assert f["online"] is False
    assert f["note"] == "" and f["watched"] is False


def test_un_passage_en_cours_n_invente_pas_de_duree(admin):
    inst = C.config.instances[0]
    asyncio.run(logwatch.handle_join(inst, "Pilote02"))
    f = admin.get("/api/admin/i/default/players/Pilote02").json()
    assert f["online"] is True
    assert f["sessions"][0]["left_at"] is None
    assert f["sessions"][0]["seconds"] is None


def test_note_et_suivi_sont_enregistres_avec_leur_auteur(admin):
    _passage("Pilote03")
    r = admin.patch("/api/admin/i/default/players/Pilote03",
                    json={"note": "conduit à l'envers", "watched": True})
    assert r.status_code == 200, r.text
    f = admin.get("/api/admin/i/default/players/Pilote03").json()
    assert f["note"] == "conduit à l'envers"
    assert f["watched"] is True
    assert f["noteUpdatedBy"] == "boss" and f["noteUpdatedAt"]
    ligne = db().one("SELECT * FROM player_notes WHERE beammp_username = ?", ["Pilote03"])
    assert ligne["watched"] == 1


def test_une_note_trop_longue_est_refusee(admin):
    _passage("Pilote04")
    r = admin.patch("/api/admin/i/default/players/Pilote04", json={"note": "x" * 2001})
    assert r.status_code == 400


def test_noter_un_joueur_inconnu_ne_cree_rien(admin):
    assert admin.patch("/api/admin/i/default/players/Fantome", json={"note": "coucou"}).status_code == 404
    assert db().one("SELECT COUNT(*) AS n FROM player_notes WHERE beammp_username = ?", ["Fantome"])["n"] == 0
