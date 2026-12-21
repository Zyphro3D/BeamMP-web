"""#5078 : une carte livrée avec BeamNG s'ajoute, s'active et se retire sans aucun zip."""
from __future__ import annotations

import pytest

from beammp_panel.db import db

from .conftest import map_zip
from .test_cartes_niveaux import URL, config_map, envoyer


def ajouter(client, level):
    return client.post(f"{URL}/maps/game", json={"level": level})


def test_ajout_puis_activation(admin):
    zip_ = envoyer(admin, map_zip("italy"), "italy.zip", "Italy").json()
    r = ajouter(admin, "/levels/west_coast_usa/info.json")
    assert r.status_code == 200, r.text
    carte = r.json()
    assert (carte["name"], carte["map_id"], carte["active"], carte["is_official"]) == ("West Coast USA", "west_coast_usa", False, True)
    assert 'west_coast_usa' not in config_map()            # ajouter ne change pas la carte du serveur
    assert admin.post(f"{URL}/maps/activate", json={"mod_id": carte["id"]}).status_code == 200
    assert 'Map = "/levels/west_coast_usa/info.json"' in config_map()
    assert [m["id"] for m in db().all("SELECT id FROM mods WHERE type = 'map' AND active = 1")] == [carte["id"]]
    # et retour à la carte à zip
    assert admin.post(f"{URL}/maps/activate", json={"mod_id": zip_["id"]}).status_code == 200
    assert 'Map = "/levels/italy/info.json"' in config_map()


@pytest.mark.parametrize("level", ["", None, 3, "a b", '"\nPort = 1', "../x", "a/b"])
def test_nom_invalide(admin, level):
    assert ajouter(admin, level).status_code == 400
    assert not db().all("SELECT id FROM mods")


def test_doublons(admin):
    envoyer(admin, map_zip("Utah"), "utah.zip", "Utah")
    assert ajouter(admin, "utah").status_code == 409       # niveau déjà apporté par un zip
    assert ajouter(admin, "italy").status_code == 200
    assert ajouter(admin, "ITALY").status_code == 409


def test_se_retire_mais_reste_officielle(admin):
    carte = ajouter(admin, "italy").json()
    assert admin.patch(f"{URL}/mods/{carte['id']}/official").status_code == 400
    assert admin.delete(f"{URL}/mods/{carte['id']}").status_code == 200
    assert not db().all("SELECT id FROM mods")


def test_reserve_aux_admins(client):
    assert ajouter(client, "italy").status_code in (401, 403)
