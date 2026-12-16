"""Vue d'ensemble (P4) : l'agrégat de tous les serveurs, les ennuis en premier."""

from __future__ import annotations

from beammp_panel import logwatch


def test_overview_exige_une_session(client):
    assert client.get("/api/overview").status_code == 401


def test_overview_donne_les_serveurs_et_les_totaux(admin):
    r = admin.get("/api/overview")
    assert r.status_code == 200, r.text
    data = r.json()
    assert [s["name"] for s in data["servers"]] == ["BeamMP Server"]
    s = data["servers"][0]
    # Ce que l'écran affiche, et rien de plus : aucune donnée nouvelle n'est collectée.
    for cle in ("id", "name", "online", "playerCount", "maxPlayers", "mapName",
                "uptimeMs", "activeMods", "alerts", "canRestart"):
        assert cle in s, cle
    assert data["totals"]["servers"] == 1
    assert data["totals"]["alerts"] == 0


def test_overview_ne_laisse_pas_fuir_l_authkey(admin):
    # Le ServerConfig.toml de l'essai contient une AuthKey : elle ne doit apparaître nulle part.
    assert "NE-DOIT-JAMAIS-SORTIR" not in admin.get("/api/overview").text


def test_un_serveur_en_alerte_passe_devant(admin, monkeypatch):
    """Le classement est la raison d'être de l'écran : ce qui demande un geste d'abord."""
    from beammp_panel import routes_overview as O

    serveurs = [
        {"id": "calme", "name": "Calme", "online": True, "playerCount": 9, "alerts": []},
        {"id": "eteint", "name": "Éteint", "online": False, "playerCount": 0, "alerts": []},
        {"id": "crie", "name": "Crie", "online": True, "playerCount": 1,
         "alerts": [{"type": "boucle", "message": "redémarre en boucle", "hint": "regarder le journal"}]},
        {"id": "peuple", "name": "Peuplé", "online": True, "playerCount": 20, "alerts": []},
    ]
    assert [s["id"] for s in sorted(serveurs, key=O._rang)] == ["crie", "eteint", "peuple", "calme"]


def test_une_alerte_du_surveillant_remonte_dans_la_vue(admin):
    logwatch._record_alert("default", "boucle", "Le serveur redémarre en boucle",
                           "Ouvrir le journal du serveur")
    data = admin.get("/api/overview").json()
    assert data["totals"]["alerts"] == 1
    assert data["servers"][0]["alerts"][0]["hint"] == "Ouvrir le journal du serveur"
