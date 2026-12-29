"""Contrat de l'API : mêmes routes, mêmes formes de réponse que la v2."""

from __future__ import annotations

import asyncio
import json
import struct
from pathlib import Path

import jwt
import pytest

from beammp_panel import config as C
from beammp_panel import logwatch, status
from beammp_panel.db import db
from beammp_panel.security import hash_password

from .conftest import SECRET, login, map_zip, png_bytes, vehicle_zip


def upload(client, data: bytes, filename: str, name: str, type_: str, **extra):
    fields = {"name": name, "type": type_, **extra}
    return client.post("/api/i/default/mods/upload", data=fields,
                       files={"file": (filename, data, "application/zip")})


# ── Public ─────────────────────────────────────────────────────

def test_public_routes(client):
    assert client.get("/api/instances").json() == [{"id": "default", "name": "BeamMP Server", "canRestart": False}]
    st = client.get("/api/i/default/status").json()
    assert set(st) >= {"online", "playerCount", "maxPlayers", "players", "map", "mapName", "serverName", "uptimeMs"}
    assert st["maxPlayers"] == 8 and st["serverName"] == "Serveur test"
    assert client.get("/api/i/nope/status").json()["online"] is False
    from beammp_panel import VERSION
    assert client.get("/api/info").json() == {"discordUrl": "", "kofiUrl": "", "serverDescription": "", "version": VERSION}
    assert client.get("/api/i/default/mods/active").json() == []
    assert client.get("/api/activity").json() == []


def test_public_catalog(admin, env):
    upload(admin, map_zip("black_hills"), "hills.zip", "Hills", "map", map_id="black_hills")
    upload(admin, map_zip("italy"), "italy.zip", "Italie", "map", map_id="italy")
    upload(admin, vehicle_zip(), "car.zip", "Car", "vehicle")
    admin.cookies.clear()  # page publique : sans session
    cat = admin.get("/api/i/default/catalog").json()
    assert [(m["type"], m["name"], m["active"]) for m in cat] == [
        ("map", "Hills", True), ("map", "Italie", False), ("vehicle", "Car", True)]
    assert all("filename" not in m for m in cat)
    assert cat[2]["metadata"]["vehicle"]["brand"] == "Gavril"


def test_security_headers_and_version(client):
    r = client.get("/api/instances")
    assert r.headers["x-beammp-panel-version"].startswith("3.")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "SAMEORIGIN"


def test_unknown_api_is_json_404(client):
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404 and r.json() == {"error": "Not found"}


# ── Authentification ───────────────────────────────────────────

def test_login_cookie_and_v2_token_compat(client):
    r = client.post("/api/auth/login", json={"username": "boss", "password": "motdepasse-boss"})
    assert r.status_code == 200
    assert r.json()["user"]["role"] == "superadmin"
    cookie = r.cookies.get("beammp_token")
    payload = jwt.decode(cookie, SECRET, algorithms=["HS256"])
    assert payload["username"] == "boss" and payload["exp"] - payload["iat"] == 7 * 86400
    assert "httponly" in r.headers["set-cookie"].lower() and "samesite=strict" in r.headers["set-cookie"].lower()


def test_login_failures_and_rate_limit(client):
    assert client.post("/api/auth/login", json={"username": "boss", "password": "faux"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "inconnu", "password": "x"}).json() == \
        {"error": "Identifiants invalides"}
    assert client.post("/api/auth/login", json={"username": "", "password": "x"}).status_code == 400
    codes = [client.post("/api/auth/login", json={"username": "boss", "password": "faux"}).status_code for _ in range(5)]
    assert codes[-1] == 429


def test_legacy_scrypt_hash_is_migrated(client):
    import hashlib
    legacy = hashlib.scrypt(b"ancienmdp", salt=b"beammp-salt", n=16384, r=8, p=1, dklen=64).hex()
    db().run("INSERT INTO users (username, password, role, created_at) VALUES ('vieux', ?, 'admin', 'x')", [legacy])
    login(client, "vieux", "ancienmdp")
    assert db().one("SELECT password FROM users WHERE username = 'vieux'")["password"].startswith("$2b$")


def test_roles(client):
    """Deux rôles depuis la 3.6 : l'admin tient le jeu, le super-admin tient la machine."""
    db().run("INSERT INTO users (username, password, role, created_at) VALUES ('chef', ?, 'admin', 'x')",
             [hash_password("motdepasse-chef")])
    login(client, "chef", "motdepasse-chef")
    # Ce qui est le métier de l'admin : mods, cartes, journaux, réglages du serveur de jeu.
    assert client.get("/api/i/default/mods").status_code == 200
    assert client.get("/api/i/default/logs").status_code == 200
    assert client.patch("/api/i/default/config", json={"Name": "x"}).status_code == 200
    # Ce qui reste au super-admin : les comptes, la clé du serveur, la mise à jour du panneau.
    assert client.get("/api/admin/users").status_code == 403
    assert client.get("/api/admin/install").status_code == 403
    assert client.patch("/api/i/default/config", json={"AuthKey": "vole"}).status_code == 403
    assert client.post("/api/panel/update/install").status_code == 403
    client.cookies.clear()
    assert client.get("/api/i/default/mods").status_code == 401


def test_role_moderator_is_refused(admin):
    """Le rôle n'existe plus : ni à la création d'un compte, ni par changement de rôle."""
    assert admin.post("/api/admin/users",
                      json={"username": "Modo", "password": "motdepasse-modo",
                            "role": "moderator"}).status_code == 400
    zed = admin.post("/api/admin/users", json={"username": "Zed", "password": "motdepasse-zed"}).json()
    assert admin.patch(f"/api/admin/users/{zed['id']}/role", json={"role": "moderator"}).status_code == 400


def test_role_change_applies_immediately(admin):
    db().run("UPDATE users SET role = 'admin' WHERE username = 'boss'")
    assert admin.get("/api/admin/users").status_code == 403


def test_change_password(admin):
    assert admin.patch("/api/auth/password", json={"currentPassword": "faux", "newPassword": "nouveau-mdp"}).status_code == 401
    assert admin.patch("/api/auth/password", json={"currentPassword": "motdepasse-boss", "newPassword": "court"}).status_code == 400
    assert admin.patch("/api/auth/password", json={"currentPassword": "motdepasse-boss", "newPassword": "nouveau-mdp"}).json() == {"ok": True}
    admin.cookies.clear()
    login(admin, "boss", "nouveau-mdp")


# ── Demandes de compte et utilisateurs ─────────────────────────

def test_superadmin_creates_an_account(client, admin):
    """Compte créé dans Admin sans demande d'un joueur connu (#4932)."""
    r = admin.post("/api/admin/users", json={"username": " Copilote ", "password": "motdepasse-copi"})
    assert r.status_code == 200, r.text
    assert r.json()["username"] == "Copilote" and r.json()["role"] == "admin"
    assert admin.post("/api/admin/users", json={"username": "copilote", "password": "motdepasse-copi"}).status_code == 409
    assert admin.post("/api/admin/users", json={"username": "x", "password": "court"}).status_code == 400
    assert admin.post("/api/admin/users", json={"username": "y", "password": "motdepasse-y", "role": "dieu"}).status_code == 400
    assert admin.post("/api/admin/users", json={"username": "a\nb", "password": "motdepasse-y"}).status_code == 400
    r = admin.post("/api/admin/users", json={"username": "Chef", "password": "motdepasse-chef", "role": "admin"})
    assert r.json()["role"] == "admin"
    admin.cookies.clear()
    login(client, "Copilote", "motdepasse-copi")
    assert client.post("/api/admin/users", json={"username": "z", "password": "motdepasse-z"}).status_code == 403


def test_account_requests_are_gone(admin):
    """3.6 : plus de demande de compte publique, ni d'écran d'approbation."""
    db().run("INSERT INTO known_players (instance_id, beammp_username, connection_count, first_seen)"
             " VALUES ('default', 'Zed', 3, 'x')")
    # 404 ou 405 selon ce que la route attrape : dans les deux cas, plus aucun traitement.
    assert admin.post("/api/auth/request-account", json={"beammp_username": "Zed"}).status_code in (404, 405)
    assert admin.get("/api/admin/requests").status_code in (404, 405)
    assert admin.post("/api/admin/requests/1", json={"action": "approve"}).status_code in (404, 405)
    assert db().one("SELECT COUNT(*) AS n FROM account_requests")["n"] == 0
    # Aucune demande ne peut donc plus créer de compte.
    assert all(u["username"] != "Zed" for u in admin.get("/api/admin/users").json())


def test_superadmin_manages_accounts(admin):
    """Le seul chemin qui reste : le super-admin crée, change le rôle, remet le mot de passe."""
    zed = admin.post("/api/admin/users", json={"username": "Zed", "password": "motdepasse-zed"}).json()
    assert zed["role"] == "admin" and set(zed) == {"id", "username", "role", "created_at"}
    assert admin.patch(f"/api/admin/users/{zed['id']}/role", json={"role": "superadmin"}).json()["role"] == "superadmin"
    assert admin.patch(f"/api/admin/users/{zed['id']}/role", json={"role": "roi"}).status_code == 400
    assert admin.patch(f"/api/admin/users/{zed['id']}/password", json={"password": "encore-un-mdp"}).status_code == 200
    moi = next(u for u in admin.get("/api/admin/users").json() if u["username"] == "boss")
    assert admin.delete(f"/api/admin/users/{moi['id']}").status_code == 400  # on ne se supprime pas
    assert admin.delete(f"/api/admin/users/{zed['id']}").json() == {"deleted": True}


# ── Mods ───────────────────────────────────────────────────────

def test_upload_vehicle_and_metadata(admin, env):
    r = upload(admin, vehicle_zip(), "Gavril Dynamo.zip", "Dynamo", "vehicle", description="Une voiture")
    assert r.status_code == 200, r.text
    mod = r.json()
    assert mod["filename"] == "Gavril_Dynamo.zip" and mod["active"] is True and mod["is_official"] is False
    assert mod["description"] == {"fr": "Une voiture"}
    v = mod["metadata"]["vehicle"]
    assert v["brand"] == "Gavril" and v["yearMin"] == 1960
    # la config livrée seulement en .pc est comptée, le SJSON sans virgules est lu
    assert v["configCount"] == 2 and "Sport (M)" in v["configurations"] and "race" in v["configurations"]
    assert v["drivetrains"] == ["RWD"] and v["powerMin"] == 180
    assert mod["image"] == "default_Gavril_Dynamo.webp"
    assert (Path(C.config.images_path) / mod["image"]).is_file()
    assert (env / "res" / "Client" / "Gavril_Dynamo.zip").is_file()
    assert upload(admin, vehicle_zip(), "Gavril Dynamo.zip", "Dynamo", "vehicle").status_code == 409


def test_upload_size_checked_on_received_bytes(admin, env, monkeypatch):
    """La limite ne repose pas que sur l'en-tête Content-Length : la taille reçue est comparée elle aussi."""
    import beammp_panel.routes_dashboard as rd
    monkeypatch.setattr(rd, "MAX_UPLOAD_BYTES", 1000)
    r = upload(admin, vehicle_zip() + b"\0" * 5000, "Gros.zip", "Gros", "vehicle")
    assert r.status_code == 413, r.text
    assert not (env / "res" / "Client" / "Gros.zip").exists()


def test_upload_rejects_bad_files(admin):
    assert upload(admin, b"not a zip at all", "x.zip", "X", "mod").status_code == 400
    assert upload(admin, vehicle_zip(), "x.exe", "X", "mod").status_code == 400
    assert upload(admin, vehicle_zip(), "x.zip", "", "mod").status_code == 400


def test_toggle_delete_official_description_image(admin, env):
    mod = upload(admin, vehicle_zip(), "car.zip", "Car", "vehicle").json()
    off = admin.post(f"/api/i/default/mods/{mod['id']}/toggle").json()
    assert off["active"] is False and off["needsRestart"] is True
    assert (env / "res" / "inactive_mod" / "car.zip").is_file()
    assert admin.post(f"/api/i/default/mods/{mod['id']}/toggle").json()["active"] is True
    assert (env / "res" / "Client" / "car.zip").is_file()

    d = admin.patch(f"/api/i/default/mods/{mod['id']}/description", json={"lang": "en", "text": "A car"}).json()
    assert d["description"] == {"en": "A car"}
    d = admin.patch(f"/api/i/default/mods/{mod['id']}/description", json={"lang": "en", "text": ""}).json()
    assert d["description"] == {}
    assert admin.patch(f"/api/i/default/mods/{mod['id']}/description", json={"lang": "FR!", "text": "x"}).status_code == 400

    img = admin.post(f"/api/i/default/mods/{mod['id']}/image", files={"file": ("a.png", png_bytes(), "image/png")})
    assert img.json() == {"image": f"{mod['id']}.webp"}
    assert not (Path(C.config.images_path) / "default_car.webp").exists()  # ancienne image retirée
    assert admin.post(f"/api/i/default/mods/{mod['id']}/image", files={"file": ("a.png", b"zz", "image/png")}).status_code == 400

    assert admin.patch(f"/api/i/default/mods/{mod['id']}/official").json()["is_official"] is True
    assert admin.delete(f"/api/i/default/mods/{mod['id']}").status_code == 403
    admin.patch(f"/api/i/default/mods/{mod['id']}/official")
    assert admin.delete(f"/api/i/default/mods/{mod['id']}").json() == {"deleted": True}
    assert not (env / "res" / "Client" / "car.zip").exists()
    assert admin.delete("/api/i/default/mods/9999").status_code == 404


def test_maps_activation_and_inactive_upload(admin, env):
    m1 = upload(admin, map_zip("black_hills"), "hills.zip", "Hills", "map", map_id="black_hills").json()
    m2 = upload(admin, map_zip("italy"), "italy.zip", "Italie", "map", map_id="/levels/italy/info.json").json()
    assert m1["active"] is True and m2["active"] is False
    # une carte qui arrive inactive ne part plus dans Client/
    assert (env / "res" / "inactive_map" / "italy.zip").is_file()
    assert admin.post(f"/api/i/default/mods/{m1['id']}/toggle").status_code == 400

    r = admin.post("/api/i/default/maps/activate", json={"map_id": "/levels/italy/info.json"})
    assert r.json() == {"activated": "/levels/italy/info.json", "needsRestart": True}
    cfg = (env / "ServerConfig.toml").read_text()
    assert 'Map = "/levels/italy/info.json"' in cfg  # pas de chemin doublé
    assert (env / "res" / "Client" / "italy.zip").is_file()
    assert (env / "res" / "inactive_map" / "hills.zip").is_file()
    assert admin.post("/api/i/default/maps/activate", json={"map_id": "nope"}).status_code == 404
    active = admin.get("/api/i/default/mods/active").json()
    assert [m["name"] for m in active] == ["Italie"]


def test_reactivating_a_map_already_in_client_moves_nothing(admin, env):
    """`Map =` changé à la main vers une carte inconnue, le zip de la carte du panel resté dans Client/ (en production,
    29/12/2026) : la réactiver remet `Map =` et la base, sans déplacer ni perdre le fichier."""
    upload(admin, map_zip("black_hills"), "hills.zip", "Hills", "map", map_id="black_hills")
    zip_path = env / "res" / "Client" / "hills.zip"
    content = zip_path.read_bytes()
    cfg = env / "ServerConfig.toml"
    cfg.write_text(cfg.read_text().replace("gridmap_v2", "west_coast_usa"))
    from beammp_panel import status
    status.invalidate_cache("default")
    assert admin.get("/api/i/default/status").json()["map"] == "west_coast_usa"
    assert zip_path.read_bytes() == content                      # le réalignement de la base ne touche à aucun fichier

    r = admin.post("/api/i/default/maps/activate", json={"map_id": "black_hills"})
    assert r.status_code == 200, r.text
    assert zip_path.read_bytes() == content and not (env / "res" / "inactive_map" / "hills.zip").exists()
    assert 'Map = "/levels/black_hills/info.json"' in cfg.read_text()
    assert [m["name"] for m in admin.get("/api/i/default/mods/active").json()] == ["Hills"]


def test_scan_import_map_gets_level_and_activates(admin, env):
    """Carte posée à la main dans Client/ (cas EarthNG en production, 08/11/2026)."""
    upload(admin, map_zip("black_hills"), "hills.zip", "Hills", "map", map_id="black_hills")
    (env / "res" / "Client" / "earthng_planet.zip").write_bytes(map_zip("e2r_world"))
    rep = admin.post("/api/admin/i/default/scan-import").json()
    planet = next(r for r in rep["results"] if r["filename"] == "earthng_planet.zip")
    assert planet["status"] == "imported" and planet["type"] == "map"
    maps = {m["filename"]: m for m in admin.get("/api/i/default/mods").json() if m["type"] == "map"}
    assert maps["earthng_planet.zip"]["map_id"] == "e2r_world"

    r = admin.post("/api/i/default/maps/activate", json={"map_id": "e2r_world"})
    assert r.status_code == 200
    assert 'Map = "/levels/e2r_world/info.json"' in (env / "ServerConfig.toml").read_text()
    assert (env / "res" / "inactive_map" / "hills.zip").is_file()
    assert (env / "res" / "Client" / "earthng_planet.zip").is_file()
    assert admin.get("/api/admin/i/default/consistency").json()["summary"]["errors"] == 0


def test_scan_import_follows_map_setting(admin, env):
    """Serveur géré à la main : plusieurs cartes dans Client/, la vraie est celle de `Map =` (#4990)."""
    cfg = env / "ServerConfig.toml"
    import re as _re
    cfg.write_text(_re.sub(r"(?m)^Map\s*=.*$", 'Map = "/levels/utah_x/info.json"', cfg.read_text())
                   if "Map" in cfg.read_text() else cfg.read_text() + '\nMap = "/levels/utah_x/info.json"\n')
    (env / "res" / "Client" / "a_hills.zip").write_bytes(map_zip("hills_x"))
    (env / "res" / "Client" / "b_utah.zip").write_bytes(map_zip("utah_x"))
    rep = admin.post("/api/admin/i/default/scan-import").json()
    assert rep["imported"] == 2 and rep["activeMap"] == "utah_x"
    maps = {m["filename"]: m for m in admin.get("/api/i/default/mods").json() if m["type"] == "map"}
    assert maps["b_utah.zip"]["active"] and not maps["a_hills.zip"]["active"]
    assert not (env / "res" / "Client" / "a_hills.zip").exists()       # plus téléchargée par les joueurs
    assert (env / "res" / "Client" / "b_utah.zip").exists()
    assert admin.get("/api/admin/i/default/consistency").json()["summary"]["errors"] == 0


def test_scan_import_drop_folder(admin, env):
    """Migration d'un serveur géré à la main : tout est copié dans Resources/import/, « Run import » range (#4989)."""
    import re as _re
    cfg = env / "ServerConfig.toml"
    cfg.write_text(_re.sub(r"(?m)^Map\s*=.*$", 'Map = "/levels/utah_x/info.json"', cfg.read_text())
                   if "Map" in cfg.read_text() else cfg.read_text() + '\nMap = "/levels/utah_x/info.json"\n')
    drop = env / "res" / "import"
    (drop / "cars" / "old").mkdir(parents=True)
    (drop / "maps").mkdir()
    (drop / "cars" / "old" / "dynamo.zip").write_bytes(vehicle_zip())
    (drop / "cars" / "pack.pak").write_bytes(vehicle_zip())
    (drop / "maps" / "hills.zip").write_bytes(map_zip("hills_x"))
    (drop / "maps" / "utah.zip").write_bytes(map_zip("utah_x"))
    (drop / "broken.zip").write_bytes(b"PK\x03\x04")
    (drop / "notes.txt").write_text("pas un mod")
    (env / "res" / "Client" / "taken.zip").write_bytes(vehicle_zip())
    (drop / "taken.zip").write_bytes(vehicle_zip())

    rep = admin.post("/api/admin/i/default/scan-import").json()
    by = {r["filename"]: r for r in rep["results"]}
    assert by["import/cars/old/dynamo.zip"]["status"] == "imported" and by["import/cars/old/dynamo.zip"]["type"] == "vehicle"
    assert by["import/cars/pack.pak"]["status"] == "imported"
    assert by["import/maps/utah.zip"]["type"] == "map"
    assert by["import/broken.zip"]["status"] == "error" and by["import/broken.zip"]["reason"] == "bad_archive"
    assert by["import/taken.zip"]["status"] == "skipped"        # même nom qu'un fichier du serveur : laissé en place
    assert by["import/taken.zip"]["reason"] == "exists"
    assert by["taken.zip"]["status"] == "imported"              # celui de Client/, importé par le scan habituel
    assert rep["activeMap"] == "utah_x"
    names = [r["filename"].rsplit("/", 1)[-1] for r in rep["results"] if r["status"] != "skipped"]
    assert len(names) == len(set(names)) and "dynamo.zip" not in [r["filename"] for r in rep["results"]]  # une ligne par fichier

    mods = {m["filename"]: m for m in admin.get("/api/i/default/mods").json()}
    assert mods["dynamo.zip"]["active"] and mods["pack.pak"]["active"]
    assert mods["utah.zip"]["active"] and not mods["hills.zip"]["active"]
    assert (env / "res" / "Client" / "dynamo.zip").exists() and (env / "res" / "Client" / "utah.zip").exists()
    assert not (env / "res" / "Client" / "hills.zip").exists()
    # import/ vidé de ce qui est rangé ; restent le fichier cassé, le doublon et ce qui n'est pas un mod
    restants = sorted(str(p.relative_to(drop)) for p in drop.rglob("*") if p.is_file())
    assert restants == ["broken.zip", "notes.txt", "taken.zip"]
    assert not (drop / "cars").exists() and not (drop / "maps").exists()
    assert admin.get("/api/admin/i/default/consistency").json()["summary"]["errors"] == 0
    assert admin.post("/api/admin/i/default/scan-import").json()["imported"] == 0


def test_plugins_listed_read_only(admin, env):
    """Plugins Lua d'un serveur géré à la main : listés, jamais modifiés (#4991)."""
    plug = env / "res" / "Server" / "CobaltEssentials"
    (plug / "lua").mkdir(parents=True)
    (plug / "main.lua").write_text("print('hi')")
    (plug / "lua" / "util.lua").write_text("--")
    (plug / "config.json").write_text("{}")
    (env / "res" / "inactive_plugins" / "Old").mkdir(parents=True)
    rows = {p["name"]: p for p in admin.get("/api/admin/i/default/plugins").json()}
    assert rows["CobaltEssentials"]["active"] and rows["CobaltEssentials"]["luaFiles"] == 2
    assert rows["Old"]["active"] is False and rows["Old"]["luaFiles"] == 0
    assert (plug / "main.lua").read_text() == "print('hi')"
    admin.cookies.clear()
    assert admin.get("/api/admin/i/default/plugins").status_code == 401


def test_scan_import_backfills_missing_map_id(admin, env):
    """Une carte importée par la 3.3.1 (sans map_id) le reçoit au prochain import."""
    (env / "res" / "Client" / "earthng_planet.zip").write_bytes(map_zip("e2r_world"))
    admin.post("/api/admin/i/default/scan-import")
    from beammp_panel.db import db
    db().run("UPDATE mods SET map_id = NULL WHERE filename = 'earthng_planet.zip'")
    rep = admin.post("/api/admin/i/default/scan-import").json()
    assert rep["updated"] == 1 and rep["results"][0]["mapId"] == "e2r_world"
    assert admin.post("/api/admin/i/default/scan-import").json()["updated"] == 0


def test_write_text_on_single_file_mount(tmp_path, monkeypatch):
    """ServerConfig.toml monté seul sous Docker : os.replace lève EBUSY (en production, 08/11/2026)."""
    import errno
    import os as _os
    from beammp_panel import files
    target = tmp_path / "ServerConfig.toml"
    target.write_text('Map = "/levels/a/info.json"\n')

    def busy(src, dst):
        raise OSError(errno.EBUSY, "Device or resource busy")
    monkeypatch.setattr(files.os, "replace", busy)
    files.write_text(str(target), 'Map = "/levels/e2r_world/info.json"\n')
    assert target.read_text() == 'Map = "/levels/e2r_world/info.json"\n'
    assert not (tmp_path / "ServerConfig.toml.tmp-panel").exists()

    def other(src, dst):
        raise OSError(errno.EACCES, "Permission denied")
    monkeypatch.setattr(files.os, "replace", other)
    with pytest.raises(OSError):
        files.write_text(str(target), "x")
    assert _os.path.exists(target)


def test_activate_map_changes_nothing_when_config_unwritable(admin, env, monkeypatch):
    """Échec d'écriture de ServerConfig.toml : base et fichiers restent tels quels."""
    upload(admin, map_zip("black_hills"), "hills.zip", "Hills", "map", map_id="black_hills")
    upload(admin, map_zip("italy"), "italy.zip", "Italie", "map", map_id="italy")
    from beammp_panel import modstate

    def boom(path, content):
        raise OSError(13, "Permission denied")
    monkeypatch.setattr(modstate, "write_text", boom)
    with pytest.raises(OSError):
        admin.post("/api/i/default/maps/activate", json={"map_id": "italy"})
    assert (env / "res" / "Client" / "hills.zip").is_file()
    assert (env / "res" / "inactive_map" / "italy.zip").is_file()
    active = [m["name"] for m in admin.get("/api/i/default/mods").json() if m["type"] == "map" and m["active"]]
    assert active == ["Hills"]


def test_activate_map_refuses_when_it_cannot_finish(admin, env):
    """Zip disparu ou ServerConfig.toml vide : l'activation « réussissait » à moitié (29/12/2026). Refus, rien ne bouge."""
    upload(admin, map_zip("black_hills"), "hills.zip", "Hills", "map", map_id="black_hills")
    m2 = upload(admin, map_zip("italy"), "italy.zip", "Italie", "map", map_id="italy").json()
    cfg = env / "ServerConfig.toml"

    def state():
        actives = [m["name"] for m in admin.get("/api/i/default/mods").json() if m["type"] == "map" and m["active"]]
        return actives, sorted(p.name for p in (env / "res" / "Client").iterdir()), cfg.read_text()

    avant = state()
    parked = env / "res" / "inactive_map" / "italy.zip"
    parked.rename(env / "italy.ailleurs")
    r = admin.post("/api/i/default/maps/activate", json={"mod_id": m2["id"]})
    assert r.status_code == 409 and "italy.zip" in r.json()["error"]
    assert state() == avant
    (env / "italy.ailleurs").rename(parked)

    cfg.write_text("")
    assert admin.post("/api/i/default/maps/activate", json={"mod_id": m2["id"]}).status_code == 409
    assert state() == (avant[0], avant[1], "")


def test_activate_map_rolls_back_when_files_fail(admin, env, monkeypatch):
    """Panne pendant le déplacement des fichiers : `Map =` revient à sa valeur, l'ancienne carte reste en place."""
    upload(admin, map_zip("black_hills"), "hills.zip", "Hills", "map", map_id="black_hills")
    m2 = upload(admin, map_zip("italy"), "italy.zip", "Italie", "map", map_id="italy").json()
    assert admin.post("/api/i/default/maps/activate", json={"map_id": "black_hills"}).status_code == 200
    cfg = env / "ServerConfig.toml"
    avant = cfg.read_text()
    from beammp_panel import library
    real = library.place

    def place(inst, mod, active):
        if active and mod["filename"] == "italy.zip":
            raise OSError(28, "No space left on device")
        return real(inst, mod, active)
    monkeypatch.setattr(library, "place", place)
    with pytest.raises(OSError):
        admin.post("/api/i/default/maps/activate", json={"mod_id": m2["id"]})
    assert cfg.read_text() == avant
    assert (env / "res" / "Client" / "hills.zip").is_file() and (env / "res" / "inactive_map" / "italy.zip").is_file()
    active = [m["name"] for m in admin.get("/api/i/default/mods").json() if m["type"] == "map" and m["active"]]
    assert active == ["Hills"]


def test_level_id_ambiguous_or_absent():
    from beammp_panel.analyzer import level_id
    assert level_id(["levels/a/info.json", "levels/a/x.dae"]) == "a"
    assert level_id(["levels/a/info.json", "levels/b/info.json"]) is None
    assert level_id(["levels/a/main.level.json"]) == "a"
    assert level_id(["vehicles/x/info.json"]) is None


# ── Config, journaux, alertes ──────────────────────────────────

def test_authkey_write_rules(admin, client, env):
    # Super-admin : la clé s'écrit.
    assert admin.patch("/api/i/default/config", json={"AuthKey": "cle-neuve"}).json() == {"updated": True}
    assert 'AuthKey = "cle-neuve"' in (env / "ServerConfig.toml").read_text()
    # Valeur vide = « je ne la change pas », surtout pas « je l'efface ».
    assert admin.patch("/api/i/default/config", json={"AuthKey": "  "}).json() == {"updated": True}
    assert 'AuthKey = "cle-neuve"' in (env / "ServerConfig.toml").read_text()
    # Un admin ordinaire ne touche pas à la clé du serveur de jeu.
    admin.post("/api/admin/users", json={"username": "Chef", "password": "motdepasse-chef", "role": "admin"})
    admin.post("/api/auth/logout")
    chef = login(client, "Chef", "motdepasse-chef")
    assert chef.patch("/api/i/default/config", json={"AuthKey": "vole"}).status_code == 403
    assert chef.patch("/api/i/default/config", json={"Name": "Renomme"}).json() == {"updated": True}
    assert 'AuthKey = "cle-neuve"' in (env / "ServerConfig.toml").read_text()


def test_config_whitelist_and_types(admin, env):
    cfg = admin.get("/api/i/default/config").json()
    assert "AuthKey" not in cfg and cfg["Name"] == "Serveur test" and cfg["Private"] == "true"
    assert cfg["AuthKeySet"] == "true"  # l'existence de la clé est dite, jamais sa valeur
    assert cfg["Port"] and cfg["Map"]  # lisibles, mais en lecture seule (voir plus bas)
    # Port et Map sont décidés par le panneau : les écrire ici créerait une seconde vérité.
    assert admin.patch("/api/i/default/config", json={"Port": "30999"}).status_code == 400
    assert admin.patch("/api/i/default/config", json={"Map": "/levels/pwn/info.json"}).status_code == 400
    assert admin.patch("/api/i/default/config",
                       json={"Private": "false", "MaxPlayers": "12", "Name": 'Le "Zyphro"\nAuthKey = "pwn"',
                             "Tags": "Freeroam"}).json() == {"updated": True}
    toml = (env / "ServerConfig.toml").read_text()
    assert "Private = false" in toml and "MaxPlayers = 12" in toml
    assert 'Name = "Le \\"Zyphro\\"AuthKey = \\"pwn\\""' in toml
    assert toml.count("AuthKey") == 2  # la vraie clé + le texte échappé, aucune nouvelle ligne
    general = toml.split("[Misc]")[0]
    assert 'Tags = "Freeroam"' in general  # clé absente ajoutée dans [General], pas en fin de fichier


def test_logs_tail_and_alerts(admin, env):
    log = env / "logs" / "Server.log"
    log.write_text("".join(f"[22/10/26 10:00:{i % 60:02d}] [INFO] ligne {i}\n" for i in range(300)))
    lines = admin.get("/api/i/default/logs?lines=5").json()["lines"]
    assert lines == [f"[22/10/26 10:00:{i % 60:02d}] [INFO] ligne {i}" for i in range(295, 300)]
    assert len(admin.get("/api/i/default/logs?lines=abc").json()["lines"]) == 100
    assert admin.get("/api/i/default/alerts").json() == []


def test_server_routes_without_agent(admin):
    assert admin.post("/api/i/default/server/restart").status_code == 501
    assert admin.get("/api/i/default/server/update-check").json()["enabled"] is False
    assert admin.post("/api/i/default/server/update").status_code == 501


# ── Presets ────────────────────────────────────────────────────

def test_presets(admin, env):
    car = upload(admin, vehicle_zip(), "car.zip", "Car", "vehicle").json()
    other = upload(admin, vehicle_zip(), "other.zip", "Other", "vehicle").json()
    upload(admin, map_zip("black_hills"), "hills.zip", "Hills", "map", map_id="black_hills")
    upload(admin, map_zip("italy"), "italy.zip", "Italie", "map", map_id="italy")
    p = admin.post("/api/i/default/presets", json={"name": "Course", "mod_ids": [car["id"], 999], "map_id": "italy"}).json()
    assert p["mod_ids"] == [car["id"], 999]
    assert admin.post("/api/i/default/presets", json={"name": "Course", "mod_ids": []}).status_code == 409
    assert admin.post("/api/i/default/presets", json={"name": "X", "mod_ids": ["a"]}).status_code == 400
    r = admin.post(f"/api/i/default/presets/{p['id']}/apply").json()
    assert r["modsActivated"] == 1 and r["modsMissing"] == 1 and r["mapApplied"] == "Italie"
    assert r["needsRestart"] is True and r["restarted"] is False
    mods = {m["name"]: m for m in admin.get("/api/i/default/mods").json()}
    assert mods["Car"]["active"] and not mods["Other"]["active"] and mods["Italie"]["active"]
    upd = admin.put(f"/api/i/default/presets/{p['id']}", json={"name": "Course 2", "mod_ids": [other["id"]], "map_id": None}).json()
    assert upd["name"] == "Course 2" and upd["map_id"] is None
    assert [x["name"] for x in admin.get("/api/i/default/presets").json()] == ["Course 2"]
    assert admin.delete(f"/api/i/default/presets/{p['id']}").json() == {"deleted": True}


# ── Cohérence et scan-import ───────────────────────────────────

def test_scan_import_and_consistency(admin, env):
    (env / "res" / "Client" / "loose_car.zip").write_bytes(vehicle_zip())
    (env / "res" / "inactive_map").mkdir()
    (env / "res" / "inactive_map" / "loose_map.zip").write_bytes(map_zip())
    rep = admin.post("/api/admin/i/default/scan-import").json()
    assert rep["imported"] == 2 and rep["errors"] == 0
    by = {r["filename"]: r for r in rep["results"]}
    assert by["loose_car.zip"]["type"] == "vehicle" and by["loose_car.zip"]["name"] == "Gavril Dynamo"
    assert by["loose_map.zip"]["type"] == "map" and by["loose_map.zip"]["active"] is False
    assert admin.post("/api/admin/i/default/scan-import").json()["skipped"] == 2

    # désordre volontaire : fichier déplacé à la main, orphelins
    (env / "res" / "inactive_mod").mkdir(exist_ok=True)
    (env / "res" / "Client" / "loose_car.zip").rename(env / "res" / "inactive_mod" / "loose_car.zip")
    (env / "res" / "Client" / "orphan.zip").write_bytes(vehicle_zip())
    (env / "res" / "Client" / "orphan.pak").write_bytes(vehicle_zip())
    (Path(C.config.images_path) / "orphan.webp").write_bytes(b"x")
    report = admin.get("/api/admin/i/default/consistency").json()
    types = sorted(i["type"] for i in report["issues"])
    assert types == ["orphan_file", "orphan_file", "orphan_image", "wrong_location"]
    assert report["summary"]["total"] == 4
    for issue in report["issues"]:
        r = admin.post("/api/admin/i/default/consistency/fix", json={"fix": issue["fix"], "meta": issue["meta"]})
        assert r.json()["fixed"] is True, r.text
    assert admin.get("/api/admin/i/default/consistency").json()["issues"] == []
    # « Corriger » un orphelin l'importe : entrée en base, jamais de suppression
    noms = {m["filename"] for m in db().all("SELECT filename FROM mods WHERE instance_id = 'default'")}
    assert {"orphan.zip", "orphan.pak"} <= noms

    # archive illisible : erreur claire, fichier laissé en place
    (env / "res" / "Client" / "casse.zip").write_bytes(b"PK\x03\x04")
    issue = next(i for i in admin.get("/api/admin/i/default/consistency").json()["issues"]
                 if i["meta"].get("filename") == "casse.zip")
    r = admin.post("/api/admin/i/default/consistency/fix", json={"fix": issue["fix"], "meta": issue["meta"]})
    assert r.status_code == 422 and (env / "res" / "Client" / "casse.zip").exists()
    # l'ancienne action de suppression refuse un vrai fichier (page restée ouverte sur l'ancienne version)
    r = admin.post("/api/admin/i/default/consistency/fix",
                   json={"fix": "delete_orphan_file", "meta": {"filename": "casse.zip", "location": "client"}})
    assert r.status_code == 409 and (env / "res" / "Client" / "casse.zip").exists()
    bad = admin.post("/api/admin/i/default/consistency/fix",
                     json={"fix": "delete_orphan_file", "meta": {"filename": "../ServerConfig.toml", "location": "client"}})
    assert bad.status_code == 400 and (env / "ServerConfig.toml").exists()


def test_consistency_finds_zip_parked_in_the_other_inactive_dir(admin, env):
    """Une carte rangée dans inactive_mod/ (ou un mod dans inactive_map/) n'est pas « introuvable » (#4937)."""
    for d in ("inactive_map", "inactive_mod"):
        (env / "res" / d).mkdir(exist_ok=True)
    (env / "res" / "inactive_mod" / "rally.zip").write_bytes(map_zip())
    (env / "res" / "inactive_map" / "car.zip").write_bytes(vehicle_zip())
    db().run("INSERT INTO mods (instance_id, name, type, filename, active, created_at) "
             "VALUES ('default','Project BeamNg rally','map','rally.zip',0,'x')")
    db().run("INSERT INTO mods (instance_id, name, type, filename, active, created_at) "
             "VALUES ('default','c','vehicle','car.zip',1,'x')")
    issues = admin.get("/api/admin/i/default/consistency").json()["issues"]
    assert [i["type"] for i in issues] == ["wrong_location"], issues
    r = admin.post("/api/admin/i/default/consistency/fix", json={"fix": issues[0]["fix"], "meta": issues[0]["meta"]})
    assert r.json()["fixed"] is True, r.text
    assert (env / "res" / "Client" / "car.zip").is_file()
    assert admin.get("/api/admin/i/default/consistency").json()["issues"] == []


def test_analyze_existing(admin, env):
    (env / "res" / "Client" / "car.zip").write_bytes(vehicle_zip())
    db().run("INSERT INTO mods (instance_id, name, type, filename, active, created_at) VALUES ('default','c','vehicle','car.zip',1,'x')")
    db().run("INSERT INTO mods (instance_id, name, type, filename, active, created_at) VALUES ('default','g','mod','gone.zip',1,'x')")
    r = admin.post("/api/admin/i/default/mods/analyze-existing").json()
    assert r == {"analyzed": 1, "notFound": 1, "errors": 0, "total": 2, "remaining": False}


# ── Journal du serveur ─────────────────────────────────────────

def test_logwatch_real_beammp_lines(admin, env):
    inst = C.config.instances[0]

    async def feed():
        for line in ["[22/10/26 06:28:15] [INFO] ALL SYSTEMS STARTED SUCCESSFULLY, EVERYTHING IS OKAY",
                     "[22/10/26 20:00:00] [INFO] Zyphro : Connected",
                     "[22/10/26 20:00:01] [CHAT] (0) <Zyphro>  Bob : Connected",
                     "[22/10/26 20:05:00] [INFO] Inconnu Connection Terminated",
                     '[22/10/26 20:06:00] [ERROR] Backend REFUSED the auth key. Reason: invalid']:
            await logwatch.process_line(inst, line)
    asyncio.run(feed())
    assert status.online_players("default") == ["Zyphro"]
    kp = admin.get("/api/admin/players?instanceId=default").json()
    assert [p["beammp_username"] for p in kp] == ["Zyphro"] and kp[0]["connection_count"] == 1
    act = admin.get("/api/i/default/activity").json()
    assert [a["type"] for a in act] == ["player_join"]  # ni le chat ni la connexion refusée
    alerts = admin.get("/api/i/default/alerts").json()
    assert alerts[0]["type"] == "auth_key_invalid"
    assert logwatch.server_started_at("default") is not None
    asyncio.run(logwatch.process_line(inst, "[22/10/26 20:10:00] [INFO] Zyphro Connection Terminated"))
    assert status.online_players("default") == []
    assert admin.get("/api/i/default/activity").json()[0]["type"] == "player_leave"


# ── Statut par le paquet I ─────────────────────────────────────

def test_info_packet_status(client, env):
    info = {"players": "2", "maxplayers": "14", "map": "/levels/x/info.json", "name": "Zyphro", "version": "3.9.4",
            "playerslist": "Alice;Bob;", "modlist": "/a.zip;/b.zip;", "modstotalsize": "123", "desc": "Salut^pmonde"}

    async def run():
        async def handle(reader, writer):
            assert await reader.readexactly(1) == b"I"
            body = json.dumps(info).encode()
            writer.write(struct.pack("<i", len(body)) + body)
            await writer.drain()
            writer.close()
        server = await asyncio.start_server(handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        inst = C.config.instances[0]
        inst.beammp.info_host, inst.server_port = "127.0.0.1", str(port)
        async with server:
            return await status.get_server_status(inst)

    st = asyncio.run(run())
    assert st["online"] is True and st["players"] == ["Alice", "Bob"] and st["playerCount"] == 2
    assert st["maxPlayers"] == 14 and st["modlist"] == ["a.zip", "b.zip"] and st["sdesc"] == "Salut\nmonde"
    assert st["source"] == "local" and st["modsTotalSize"] == 123


@pytest.mark.parametrize("map_id,expected", [
    ("italy", "/levels/italy/info.json"),
    ("/levels/italy/info.json", "/levels/italy/info.json"),
    ("levels/Utah/", "/levels/Utah/info.json"),
])
def test_map_config_value(map_id, expected):
    from beammp_panel.modstate import map_config_value
    assert map_config_value(map_id) == expected


def test_status_map_follows_server_config(admin, env):
    """`Map =` changé hors du panel (en production, 20/11/2026) : le statut suit le fichier, pas la base."""
    upload(admin, map_zip("black_hills"), "hills.zip", "Hills", "map", map_id="black_hills")
    cfg = env / "ServerConfig.toml"
    # carte inconnue du panel : son identifiant de niveau s'affiche
    cfg.write_text(cfg.read_text().replace("gridmap_v2", "beamng_earth"))
    st = admin.get("/api/i/default/status").json()
    assert (st["map"], st["mapName"]) == ("beamng_earth", "beamng_earth")
    # ... et la carte de la base n'est plus donnée active : l'écran Cartes laisse la réactiver (29/12/2026)
    assert not [m for m in admin.get("/api/i/default/mods").json() if m["type"] == "map" and m["active"]]
    # carte connue mais inactive en base : son nom s'affiche et la base se réaligne
    upload(admin, map_zip("italy"), "italy.zip", "Italie", "map", map_id="italy")
    cfg.write_text(cfg.read_text().replace("beamng_earth", "italy"))
    from beammp_panel import status
    status.invalidate_cache("default")  # le statut est gardé 15 s
    st = admin.get("/api/i/default/status").json()
    assert (st["map"], st["mapName"]) == ("italy", "Italie")
    active = [m["name"] for m in admin.get("/api/i/default/mods").json() if m["type"] == "map" and m["active"]]
    assert active == ["Italie"]
