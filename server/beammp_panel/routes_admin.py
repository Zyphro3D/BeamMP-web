"""Routes d'administration : comptes, joueurs, cohérence, scan-import, analyse."""

from __future__ import annotations

import csv
import io
import os
import re
import shutil
import zipfile

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, PlainTextResponse
from starlette.routing import Route

from . import config as C
from .analyzer import analyze_metadata, analyze_zip, level_id
from .db import db, dumps, now_iso
from .modstate import activate_map, valid_map_id
from .status import online_players
from . import library
from . import panellog
from . import audit
from . import backup
from . import premier_demarrage
from . import reglages_panneau
from .files import (delete_file, list_files, read_text, resolve_within, safe_basename)
from .install_vars import cle_reglage as cle_reglage_install
from .install_vars import lister as lister_install
from .langue import traduire
from .security import ApiError, hash_password, require_admin, require_auth, require_superadmin, revoke_tokens
from .web import instance_or_404, int_param, json_body, ok, require_str

INACTIVE_DIRS = {"map": "inactive_map", "mod": "inactive_mod", "vehicle": "inactive_mod"}
ANALYZE_EXISTING_BATCH = 300


# Les demandes de compte publiques ont été retirées en 3.6 : avec deux rôles, approuver une
# demande donnerait le panneau entier. Les comptes sont créés par le super-admin plus bas
# (create_user). La table account_requests reste en base, avec son historique.


# ── Joueurs et utilisateurs ────────────────────────────────────

async def list_players(request: Request):
    require_auth(request)
    instance_id = request.query_params.get("instanceId") or C.config.instances[0].id
    # Classement par temps de jeu, pas par date : un ancien joueur fidèle ne
    # disparaît pas de la liste parce qu'il ne s'est pas connecté récemment.
    return ok(db().all("SELECT * FROM known_players WHERE instance_id = ? ORDER BY total_seconds DESC LIMIT 200",
                       [instance_id]))


async def list_users(request: Request):
    require_superadmin(request)
    return ok(db().all("SELECT id, username, role, created_at FROM users ORDER BY created_at"))


async def create_user(request: Request):
    """Compte créé directement par le SuperAdmin (#4932), sans demande d'un joueur connu du serveur."""
    moi = require_superadmin(request)
    body = await json_body(request)
    username = require_str(body, "username", 1, 100).strip()
    password = body.get("password")
    role = body.get("role", "admin")
    if not username or any(ord(c) < 32 for c in username):
        raise ApiError(400, "Nom d'utilisateur invalide")
    if not isinstance(password, str) or not (8 <= len(password) <= 200):
        raise ApiError(400, "Password required (8 to 200 chars)")
    if role not in ("superadmin", "admin"):
        raise ApiError(400, "Invalid role")
    # « Boss » à côté de « boss » : un sosie d'un compte existant est refusé (comme à l'approbation d'une demande).
    if db().one("SELECT id FROM users WHERE username = ? COLLATE NOCASE", [username]):
        raise ApiError(409, f'Le nom d\'utilisateur "{username}" est déjà pris')
    pw_hash = await run_in_threadpool(hash_password, password)
    cur = db().run("INSERT OR IGNORE INTO users (username, password, role, created_at) VALUES (?, ?, ?, ?)",
                   [username, pw_hash, role, now_iso()])
    if cur.rowcount == 0:
        raise ApiError(409, f'Le nom d\'utilisateur "{username}" est déjà pris')
    audit.ecrire(request, moi, "compte_cree", username, details={"role": role})
    return ok(db().one("SELECT id, username, role, created_at FROM users WHERE username = ?", [username]))


async def set_role(request: Request):
    moi = require_superadmin(request)
    user_id = int_param(request, "id")
    role = (await json_body(request)).get("role")
    if role not in ("superadmin", "admin"):
        raise ApiError(400, "Invalid role")
    with db().transaction():
        target = db().one("SELECT role FROM users WHERE id = ?", [user_id])
        if not target:
            raise ApiError(404, "Not found")
        # Il doit toujours rester un superadmin, sinon plus personne ne gère les comptes.
        if target["role"] == "superadmin" and role != "superadmin" and \
                db().one("SELECT COUNT(*) AS n FROM users WHERE role = 'superadmin'")["n"] <= 1:
            raise ApiError(409, "Impossible de retirer le dernier SuperAdmin")
        db().run("UPDATE users SET role = ? WHERE id = ?", [role, user_id])
    revoke_tokens(user_id)
    apres = db().one("SELECT id, username, role FROM users WHERE id = ?", [user_id])
    audit.ecrire(request, moi, "role_change", apres["username"],
                 details={"avant": target["role"], "apres": role})
    return ok(apres)


async def reset_password(request: Request):
    moi = require_superadmin(request)
    user_id = int_param(request, "id")
    password = (await json_body(request)).get("password")
    if not isinstance(password, str) or not (8 <= len(password) <= 200):
        raise ApiError(400, "Password required (8 to 200 chars)")
    pw_hash = await run_in_threadpool(hash_password, password)
    cur = db().run("UPDATE users SET password = ? WHERE id = ?", [pw_hash, user_id])
    if cur.rowcount == 0:
        raise ApiError(404, "Not found")
    revoke_tokens(user_id)  # les sessions déjà ouvertes sur ce compte tombent
    apres = db().one("SELECT id, username, role FROM users WHERE id = ?", [user_id])
    premier_demarrage.oublier_premier_acces(C.config.data_dir, apres["username"])
    # Le mot de passe lui-même n'entre évidemment pas dans le journal.
    audit.ecrire(request, moi, "mot_de_passe_change", apres["username"])
    return ok(apres)


async def delete_user(request: Request):
    me = require_superadmin(request)
    user_id = int_param(request, "id")
    if me["id"] == user_id:
        raise ApiError(400, "Cannot delete yourself")
    vise = db().one("SELECT username FROM users WHERE id = ?", [user_id])
    db().run("DELETE FROM users WHERE id = ?", [user_id])
    audit.ecrire(request, me, "compte_supprime", (vise or {}).get("username", str(user_id)))
    return ok({"deleted": True})


# ── Cohérence base ↔ fichiers ──────────────────────────────────

def _scan_consistency(inst) -> dict:
    rp = inst.beammp.resources_path
    images_dir = C.config.images_path
    mods = db().all("SELECT * FROM mods WHERE instance_id = ?", [inst.id])
    client = set(list_files(os.path.join(rp, "Client")))
    inactive_mod = set(list_files(os.path.join(rp, "inactive_mod")))
    inactive_map = set(list_files(os.path.join(rp, "inactive_map")))
    images = list_files(images_dir)
    client_dir = os.path.join(rp, "Client")
    # Un lien cassé dans Client/ (zip retiré de la bibliothèque à la main) empêche BeamMP-Server de démarrer.
    try:
        broken = sorted(e.name for e in os.scandir(client_dir) if e.is_symlink() and not os.path.exists(e.path))
    except OSError:
        broken = []

    referenced_files: set[str] = set()
    # Le dossier d'images est partagé par toutes les instances : une image
    # utilisée par une autre instance n'est pas orpheline (la v2 la
    # signalait et son correctif la supprimait).
    referenced_images = {r["image"] for r in db().all("SELECT image FROM mods WHERE image IS NOT NULL")}
    issues: list[dict] = []
    active_maps: list[dict] = []

    for mod in mods:
        referenced_files.add(mod["filename"])
        if mod["is_official"]:
            if mod["type"] == "map" and mod["active"]:
                active_maps.append(mod)
            continue
        in_client = mod["filename"] in client
        # Rangé dans le dossier de l'autre type (carte posée à la main dans inactive_mod/, ou l'inverse) : trouvé
        # quand même, comme le font les déplacements (library.parked_file)
        in_inactive = mod["filename"] in (inactive_map | inactive_mod)
        inactive_name = INACTIVE_DIRS[mod["type"]]
        if library.shared(mod):
            # Rangé = dans la bibliothèque (un zip resté dans inactive_*/ y entre à la correction)
            in_inactive = in_inactive or os.path.isfile(library.lib_file(mod["filename"]))
            if in_client and os.path.islink(os.path.join(client_dir, mod["filename"])):
                in_inactive = False     # le lien de Client/ n'est pas un second exemplaire
            inactive_name = "bibliothèque"
        if mod["type"] == "map" and mod["active"]:
            active_maps.append(mod)

        meta = {"modId": mod["id"], "filename": mod["filename"], "inactiveDirName": inactive_name}
        if mod["active"] and in_inactive and not in_client:
            issues.append({"id": f"wrong_loc_active_{mod['id']}", "type": "wrong_location", "severity": "error",
                           "description": f'"{mod["name"]}" est actif en BDD mais le fichier est dans {inactive_name}/',
                           "fix": "move_to_client", "meta": meta})
        elif not mod["active"] and in_client and not in_inactive:
            issues.append({"id": f"wrong_loc_inactive_{mod['id']}", "type": "wrong_location", "severity": "error",
                           "description": f'"{mod["name"]}" est inactif en BDD mais le fichier est dans Client/',
                           "fix": "move_to_inactive", "meta": meta})
        elif not in_client and not in_inactive:
            issues.append({"id": f"missing_file_{mod['id']}", "type": "missing_file", "severity": "error",
                           "description": f'"{mod["name"]}" ({mod["filename"]}) introuvable ni dans Client/ ni dans {inactive_name}/',
                           "fix": "delete_db_record",
                           "meta": {"modId": mod["id"], "filename": mod["filename"], "type": mod["type"]}})
        if mod["image"] and mod["image"] not in images:
            issues.append({"id": f"missing_image_{mod['id']}", "type": "missing_image", "severity": "warning",
                           "description": f'Image de "{mod["name"]}" référencée en BDD ({mod["image"]}) mais fichier absent',
                           "fix": "clear_image_ref", "meta": {"modId": mod["id"], "image": mod["image"]}})

    if len(active_maps) > 1:
        names = ", ".join(m["name"] for m in active_maps)
        issues.append({"id": "multiple_active_maps", "type": "multiple_active_maps", "severity": "error",
                       "description": f"{len(active_maps)} cartes marquées actives simultanément ({names}) — une seule devrait l'être",
                       "fix": "fix_multiple_active_maps",
                       "meta": {"keepId": active_maps[0]["id"], "ids": ",".join(str(m["id"]) for m in active_maps)}})

    for name in broken:
        issues.append({"id": f"broken_link_{name}", "type": "orphan_file", "severity": "error",
                       "description": f"Lien cassé dans Client/ : {name} (le zip n'existe plus ; BeamMP-Server ne "
                                      "démarre pas tant qu'il reste)",
                       "fix": "delete_orphan_file", "meta": {"filename": name, "location": "client"}})

    for location, label, files in (("client", "Client", client), ("inactive_mod", "inactive_mod", inactive_mod),
                                   ("inactive_map", "inactive_map", inactive_map)):
        for filename in sorted(files):
            # Seuls les zips et paks sont des mods. mods.json (écrit par BeamMP-Server) et beamng_earth.zip.previous
            # (copie de retour arrière de BeamNG.Earth) ne sont pas des orphelins : « Corriger » les aurait supprimés.
            if not filename.lower().endswith((".zip", ".pak")):
                continue
            if filename not in referenced_files:
                issues.append({"id": f"orphan_{'client' if location == 'client' else location}_{filename}",
                               "type": "orphan_file", "severity": "warning",
                               "description": f"Fichier orphelin dans {label}/ : {filename} (non référencé en BDD ; "
                                              "Corriger l'importe, il n'est jamais supprimé)",
                               "fix": "import_orphan_file", "meta": {"filename": filename, "location": location}})
    for img in sorted(images):
        if img not in referenced_images:
            issues.append({"id": f"orphan_image_{img}", "type": "orphan_image", "severity": "warning",
                           "description": f"Image orpheline : {img} (non référencée en BDD)",
                           "fix": "delete_orphan_image", "meta": {"image": img}})

    return {
        "instanceId": inst.id,
        "scannedAt": now_iso(),
        "summary": {"total": len(issues),
                    "errors": sum(1 for i in issues if i["severity"] == "error"),
                    "warnings": sum(1 for i in issues if i["severity"] == "warning")},
        "issues": issues,
    }


async def consistency(request: Request):
    require_auth(request)
    inst = instance_or_404(request.path_params["instanceId"])
    rapport = await run_in_threadpool(_scan_consistency, inst)
    for probleme in rapport["issues"]:
        probleme["description"] = traduire(probleme["description"])
    return ok(rapport)


def _mod_for_fix(inst, meta: dict) -> dict:
    mod_id = meta.get("modId")
    mod = db().one("SELECT * FROM mods WHERE id = ? AND instance_id = ?", [mod_id, inst.id]) \
        if isinstance(mod_id, int) else None
    if not mod:
        raise ApiError(404, "Mod not found")
    return mod


async def consistency_fix(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    body = await json_body(request)
    fix = body.get("fix")
    meta = body.get("meta") if isinstance(body.get("meta"), dict) else {}
    rp = inst.beammp.resources_path
    # `meta` vient du client : les chemins sont toujours recalculés côté
    # serveur depuis l'id du mod, ou réduits à un nom de base vérifié.

    if fix == "move_to_client":
        mod = _mod_for_fix(inst, meta)
        mod = await run_in_threadpool(library.place, inst, mod, True)
        db().run("UPDATE mods SET active = 1 WHERE id = ?", [mod["id"]])
        return ok({"fixed": True, "action": fix, "filename": mod["filename"]})
    if fix == "move_to_inactive":
        mod = _mod_for_fix(inst, meta)
        mod = await run_in_threadpool(library.place, inst, mod, False)
        db().run("UPDATE mods SET active = 0 WHERE id = ?", [mod["id"]])
        return ok({"fixed": True, "action": fix, "filename": mod["filename"]})
    if fix == "delete_db_record":
        mod_id = meta.get("modId")
        db().run("DELETE FROM mods WHERE id = ? AND instance_id = ?", [mod_id, inst.id])
        return ok({"fixed": True, "action": fix, "modId": mod_id})
    if fix == "clear_image_ref":
        mod_id = meta.get("modId")
        db().run("UPDATE mods SET image = NULL WHERE id = ? AND instance_id = ?", [mod_id, inst.id])
        return ok({"fixed": True, "action": fix, "modId": mod_id})
    if fix == "fix_multiple_active_maps":
        keep = meta.get("keepId")
        ids = [int(x) for x in str(meta.get("ids", "")).split(",") if x.strip().isdigit()]
        deactivated = [i for i in ids if i != keep]
        for i in deactivated:
            db().run("UPDATE mods SET active = 0 WHERE id = ? AND instance_id = ?", [i, inst.id])
        return ok({"fixed": True, "action": fix, "deactivated": deactivated})
    if fix == "delete_orphan_file":
        sub = {"client": "Client", "inactive_mod": "inactive_mod", "inactive_map": "inactive_map"}.get(meta.get("location"))
        if not sub:
            raise ApiError(400, f"Unknown location: {meta.get('location')}")
        name = safe_basename(meta.get("filename"))
        if not name:
            raise ApiError(400, "Invalid filename")
        link = os.path.join(rp, sub, name)
        if os.path.islink(link):
            # Un lien vers la bibliothèque (ou cassé) : seul le lien part, jamais le zip qu'il vise
            os.unlink(link)
            return ok({"fixed": True, "action": fix, "filename": name})
        if not resolve_within(os.path.join(rp, sub), name):
            raise ApiError(400, "Invalid path")
        # Un vrai fichier n'est jamais supprimé par la cohérence (mods d'un serveur géré à la main) : on l'importe.
        raise ApiError(409, "Ce fichier n'est pas un lien : il s'importe (import_orphan_file), il ne se supprime pas")
    if fix == "import_orphan_file":
        sub = {"client": "Client", "inactive_mod": "inactive_mod", "inactive_map": "inactive_map"}.get(meta.get("location"))
        if not sub:
            raise ApiError(400, f"Unknown location: {meta.get('location')}")
        name = safe_basename(meta.get("filename"))
        directory = os.path.join(rp, sub)
        if not name or not name.lower().endswith(MOD_EXTENSIONS) or not resolve_within(directory, name) \
                or os.path.islink(os.path.join(directory, name)):
            raise ApiError(400, "Invalid filename")
        if db().one("SELECT id FROM mods WHERE instance_id = ? AND filename = ?", [inst.id, name]):
            return ok({"fixed": True, "action": fix, "filename": name})
        try:
            r = await run_in_threadpool(_import_file, inst, directory, name, meta["location"], sub == "Client")
        except Exception as err:
            raise ApiError(422, f"{name} : archive illisible, laissée en place ({err})")
        return ok({"fixed": True, "action": fix, "filename": name, "name": r["name"], "type": r["type"]})
    if fix == "delete_orphan_image":
        name = safe_basename(meta.get("image"))
        if not name:
            raise ApiError(400, "Invalid filename")
        if db().one("SELECT id FROM mods WHERE image = ?", [name]):
            raise ApiError(409, "Image encore utilisée par un mod")
        path = resolve_within(C.config.images_path, name)
        if not path:
            raise ApiError(400, "Invalid path")
        delete_file(path)
        return ok({"fixed": True, "action": fix, "image": name})
    raise ApiError(400, f"Unknown fix action: {fix}")


# ── Scan & Import ──────────────────────────────────────────────

def _zip_level_id(path: str) -> str | None:
    try:
        with zipfile.ZipFile(path) as zf:
            map_id = level_id([i.filename for i in zf.infolist() if not i.is_dir()])
    except (zipfile.BadZipFile, OSError):
        return None
    return map_id if map_id and valid_map_id(map_id) else None


MOD_EXTENSIONS = (".zip", ".pak")


def _import_file(inst, directory: str, filename: str, key: str, active: bool) -> dict:
    """Crée l'entrée en base d'un zip/pak posé à la main (nom, type, image, métadonnées) et le range."""
    base = os.path.splitext(filename)[0]
    a = analyze_zip(os.path.join(directory, filename), key, C.config.images_path, base, inst.id)
    return _register(inst, filename, a, active)


def _register(inst, filename: str, a: dict, active: bool) -> dict:
    map_id = a["mapId"] if a["mapId"] and valid_map_id(a["mapId"]) else None
    db().run(
        "INSERT OR IGNORE INTO mods (instance_id, name, type, filename, image, active, map_id, metadata, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [inst.id, a["name"], a["type"], filename, a["imageFilename"], int(active), map_id,
         dumps(a["metadata"]), now_iso()])
    row = db().one("SELECT * FROM mods WHERE instance_id = ? AND filename = ?", [inst.id, filename])
    if row:
        library.place(inst, row, active)    # dans la bibliothèque, lié dans Client/ s'il est actif
    return {"filename": filename, "name": a["name"], "type": a["type"], "active": active,
            "hasImage": bool(a["imageFilename"]), "status": "imported"}


def _import_error(err: Exception) -> dict:
    """Ligne d'erreur du rapport : `reason` est traduit par l'interface, `error` garde le texte brut pour le support."""
    reason = "bad_archive" if isinstance(err, (zipfile.BadZipFile, EOFError)) else "unreadable"
    return {"hasImage": False, "status": "error", "reason": reason, "error": str(err)}


def _import_dropped(inst, known: set[str]) -> list[dict]:
    """Vide Resources/import/ (sous-dossiers compris) : chaque zip/pak est analysé, déplacé là où son type le veut et
    enregistré. Véhicules et mods arrivent actifs (ils l'étaient sur l'ancien serveur), les cartes rangées (la carte de
    `Map =` est activée ensuite). Un fichier déjà connu du panel reste dans import/ : rien n'est écrasé ni supprimé."""
    drop = library.ensure_drop_dir(inst)
    rp = inst.beammp.resources_path
    results: list[dict] = []
    for root, dirs, files in os.walk(drop):
        dirs[:] = sorted(d for d in dirs if not os.path.islink(os.path.join(root, d)))
        for f in sorted(files):
            path = os.path.join(root, f)
            shown = os.path.join(library.DROP_DIR, os.path.relpath(path, drop))
            if not f.lower().endswith(MOD_EXTENSIONS) or os.path.islink(path):
                continue
            name = safe_basename(f)
            taken = name in known or any(os.path.lexists(os.path.join(rp, d, name or ""))
                                         for d in ("Client", "inactive_mod", "inactive_map"))
            if not name or taken:
                results.append({"filename": shown, "hasImage": False, "status": "skipped", "reason": "exists"})
                continue
            try:
                a = analyze_zip(path, "inactive_mod", C.config.images_path, os.path.splitext(name)[0], inst.id)
                active = a["type"] != "map"
                dest_dir = os.path.join(rp, "Client" if active else library.INACTIVE_DIRS.get(a["type"], "inactive_mod"))
                os.makedirs(dest_dir, exist_ok=True)
                shutil.move(path, os.path.join(dest_dir, name))
                r = _register(inst, name, a, active)
                known.add(name)
                results.append({**r, "filename": shown})
            except Exception as err:
                results.append({"filename": shown, **_import_error(err)})
    for root, dirs, files in os.walk(drop, topdown=False):      # sous-dossiers vidés : retirés, import/ reste
        if root != drop and not os.listdir(root):
            try:
                os.rmdir(root)
            except OSError:
                pass
    return results


def _align_active_map(inst) -> str | None:
    """Après un import, la carte active est celle de `Map =` (ServerConfig.toml), pas « toutes les cartes de Client/ » :
    un serveur géré à la main y laisse souvent plusieurs cartes. Les autres sont rangées. -> niveau activé ou None."""
    m = re.search(r"^Map\s*=\s*[\"']?/?levels/([^/\"']+)", read_text(inst.beammp.config_path), re.M)
    if not m:
        return None
    row = db().one("SELECT id FROM mods WHERE instance_id = ? AND type = 'map' AND map_id = ? AND is_official = 0",
                   [inst.id, m.group(1)])
    if not row:
        return None
    done, _ = activate_map(inst, m.group(1), row["id"])
    return m.group(1) if done else None


def _scan_import(inst) -> dict:
    rp = inst.beammp.resources_path
    rows = db().all("SELECT id, filename, type, map_id FROM mods WHERE instance_id = ?", [inst.id])
    existing = {r["filename"] for r in rows}
    # Cartes importées par une version précédente sans map_id : un nouvel import le complète.
    missing_map_id = {r["filename"]: r["id"] for r in rows if r["type"] == "map" and not r["map_id"]}
    before = set(existing)
    results: list[dict] = _import_dropped(inst, existing)
    dropped = existing - before                     # déjà comptés : le passage sur Client/ ne les redit pas
    for sub, active, key in (("Client", True, "client"), ("inactive_mod", False, "inactive_mod"),
                             ("inactive_map", False, "inactive_map")):
        directory = os.path.join(rp, sub)
        if not os.path.isdir(directory):
            continue
        for filename in sorted(f for f in os.listdir(directory) if f.lower().endswith(MOD_EXTENSIONS)):
            if filename in missing_map_id:
                map_id = _zip_level_id(os.path.join(directory, filename))
                if map_id:
                    db().run("UPDATE mods SET map_id = ? WHERE id = ? AND instance_id = ?",
                             [map_id, missing_map_id.pop(filename), inst.id])
                    results.append({"filename": filename, "hasImage": False, "status": "updated", "mapId": map_id})
                    continue
            if filename in dropped:
                continue
            if filename in existing:
                results.append({"filename": filename, "hasImage": False, "status": "skipped", "reason": "known"})
                continue
            try:
                results.append(_import_file(inst, directory, filename, key, active))
                existing.add(filename)
            except Exception as err:
                results.append({"filename": filename, **_import_error(err)})
    active_map = _align_active_map(inst) if any(r.get("type") == "map" for r in results) else None
    return {
        "activeMap": active_map,
        "imported": sum(1 for r in results if r["status"] == "imported"),
        "updated": sum(1 for r in results if r["status"] == "updated"),
        "skipped": sum(1 for r in results if r["status"] == "skipped"),
        "errors": sum(1 for r in results if r["status"] == "error"),
        "total": len(results),
        "results": results,
    }


def _plugins(inst) -> list[dict]:
    """Plugins Lua du serveur (Resources/Server/<dossier>/), en lecture seule : un serveur géré à la main y a souvent
    les siens, BeamMP-Server les charge tels quels. Ceux que le panel a rangés (inactive_plugins/) sont listés aussi."""
    rp = inst.beammp.resources_path
    found: list[dict] = []
    for base, active in (("Server", True), ("inactive_plugins", False)):
        root = os.path.join(rp, base)
        try:
            entries = sorted(e for e in os.scandir(root) if e.is_dir(follow_symlinks=False))
        except OSError:
            continue
        for e in entries:
            lua, size = 0, 0
            for dirpath, dirs, files in os.walk(e.path):
                dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(dirpath, d))]
                for f in files:
                    fp = os.path.join(dirpath, f)
                    if os.path.islink(fp):
                        continue
                    lua += f.lower().endswith(".lua")
                    try:
                        size += os.path.getsize(fp)
                    except OSError:
                        pass
            found.append({"name": e.name, "active": active, "luaFiles": lua, "sizeBytes": size,
                          "managedBy": "BeamNG.Earth" if e.name == "BeamNGEarth" else None})
    return found


async def plugins(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    return ok(await run_in_threadpool(_plugins, inst))


async def scan_import(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    return ok(await run_in_threadpool(_scan_import, inst))


def _analyze_existing(inst) -> dict:
    rows = db().all("SELECT id, type, filename, active, is_official FROM mods WHERE instance_id = ? AND metadata IS NULL "
                    "ORDER BY id LIMIT ?", [inst.id, ANALYZE_EXISTING_BATCH + 1])
    remaining = len(rows) > ANALYZE_EXISTING_BATCH
    rows = rows[:ANALYZE_EXISTING_BATCH]
    analyzed = not_found = errors = 0
    for mod in rows:
        path = library.stored_path(inst, mod)
        if not path:
            not_found += 1
            continue
        try:
            metadata = analyze_metadata(path, mod["type"])
        except Exception:
            errors += 1
            continue
        # « other/unknown » plutôt que NULL : sinon le même mod reviendrait à
        # chaque passage alors qu'il n'a légitimement rien à extraire.
        stored = metadata or {"kind": "other", "other": {"subtype": "unknown"}}
        db().run("UPDATE mods SET metadata = ? WHERE id = ?", [dumps(stored), mod["id"]])
        analyzed += 1
    return {"analyzed": analyzed, "notFound": not_found, "errors": errors, "total": len(rows), "remaining": remaining}


async def analyze_existing(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    return ok(await run_in_threadpool(_analyze_existing, inst))


async def install_settings(request: Request):
    """Les réglages du fichier d'installation. Super-admin seulement, secrets masqués."""
    require_superadmin(request)
    return ok({"variables": lister_install()})


async def patch_install_settings(request: Request):
    """Change une des variables que le panneau sait ranger dans sa base.

    Les autres restent en lecture : elles sont lues avant l'ouverture de la base,
    ou au lancement du serveur web. Une valeur vidée fait repasser la variable à
    ce que dit l'environnement, plutôt que de la forcer à vide.
    """
    utilisateur = require_superadmin(request)
    body = await json_body(request)
    cle = require_str(body, "cle", 1, 64)
    reglage = cle_reglage_install(cle)
    if not reglage:
        raise ApiError(400, "Cette variable ne se change pas depuis le panneau")
    brut = body.get("valeur")
    genre = reglages_panneau.CHAMPS[reglage][1]
    if brut is None or brut == "":
        valeur = None
    elif genre == "booleen":
        if brut not in (True, False, "true", "false"):
            raise ApiError(400, "Valeur attendue : true ou false")
        valeur = "true" if brut in (True, "true") else "false"
    else:
        if not isinstance(brut, str) or len(brut) > 500:
            raise ApiError(400, "Valeur attendue : texte de 500 caractères au plus")
        valeur = brut.strip()
    reglages_panneau.ecrire(reglage, valeur)
    reglages_panneau.appliquer()
    # Le journal d'audit nomme la variable, jamais la valeur : certaines sont des adresses internes.
    audit.ecrire(request, utilisateur, "reglage_panneau", cle)
    return ok({"variables": lister_install(),
               "redemarrage": reglage in reglages_panneau.REDEMARRAGE})


async def panel_logs(request: Request):
    """Le journal du panneau lui-même (P5), gardé en mémoire par panellog.

    Super-admin seulement : ces lignes nomment des chemins, des services et des erreurs internes.
    """
    require_superadmin(request)
    raw = request.query_params.get("lines", "500")
    n = int(raw) if raw.isdigit() and int(raw) > 0 else 500
    return ok({"lines": panellog.lines(min(n, panellog.MAX))})


async def player_card(request: Request):
    """Fiche d'un joueur (P6) : ce que le panneau sait de lui, et ce que les admins ont noté.

    Les totaux viennent de `known_players` (déjà tenus à jour), l'historique de `player_sessions`.
    Rien n'est calculé à la volée sur le journal : l'écran doit s'ouvrir vite même sur 88 Go.
    """
    require_auth(request)
    inst = instance_or_404(request.path_params["instanceId"])
    nom = request.path_params["username"]
    joueur = db().one(
        "SELECT * FROM known_players WHERE instance_id = ? AND beammp_username = ?", [inst.id, nom])
    if not joueur:
        raise ApiError(404, "Joueur inconnu de ce serveur")
    sessions = db().all(
        "SELECT joined_at, left_at, seconds FROM player_sessions "
        "WHERE instance_id = ? AND beammp_username = ? ORDER BY joined_at DESC LIMIT 50",
        [inst.id, nom])
    note = db().one(
        "SELECT note, watched, updated_at, updated_by FROM player_notes "
        "WHERE instance_id = ? AND beammp_username = ?", [inst.id, nom])
    return ok({
        "player": joueur,
        "sessions": sessions,
        "online": nom in online_players(inst.id),
        "note": (note or {}).get("note", ""),
        "watched": bool((note or {}).get("watched", 0)),
        "noteUpdatedAt": (note or {}).get("updated_at"),
        "noteUpdatedBy": (note or {}).get("updated_by"),
    })


async def patch_player_card(request: Request):
    """La note et le suivi d'un joueur. Réservé aux admins : c'est un jugement sur quelqu'un.

    Le blocage n'est volontairement pas ici : il ne sera vrai qu'avec le greffon en jeu (lot 5).
    """
    user = require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    nom = request.path_params["username"]
    if not db().one("SELECT 1 AS un FROM known_players WHERE instance_id = ? AND beammp_username = ?",
                    [inst.id, nom]):
        raise ApiError(404, "Joueur inconnu de ce serveur")
    body = await json_body(request)
    note = body.get("note", "")
    if not isinstance(note, str) or len(note) > 2000:
        raise ApiError(400, "Note invalide (2000 caractères au plus)")
    watched = 1 if body.get("watched") else 0
    db().run(
        "INSERT INTO player_notes (instance_id, beammp_username, note, watched, updated_at, updated_by) "
        "VALUES (?, ?, ?, ?, ?, ?) "
        "ON CONFLICT (instance_id, beammp_username) DO UPDATE SET "
        "note = excluded.note, watched = excluded.watched, "
        "updated_at = excluded.updated_at, updated_by = excluded.updated_by",
        [inst.id, nom, note, watched, now_iso(), user["username"]])
    audit.ecrire(request, user, "note_joueur", nom, inst.id, {"suivi": bool(watched)})
    return ok({"note": note, "watched": bool(watched)})


async def audit_log(request: Request):
    """Le journal d'audit (P8), réservé au super-admin : il dit qui a fait quoi, et d'où."""
    require_superadmin(request)
    raw = request.query_params.get("limit", "200")
    limite = int(raw) if raw.isdigit() and int(raw) > 0 else 200
    return ok({"lines": audit.lire(limite,
                                   request.query_params.get("action", ""),
                                   request.query_params.get("user", ""),
                                   request.query_params.get("q", "")),
               "retentionDays": audit.RETENTION_JOURS})


async def audit_export(request: Request):
    """Le même journal en CSV, pour le garder hors du panneau (P8 : export)."""
    require_superadmin(request)
    lignes = audit.lire(5000,
                        request.query_params.get("action", ""),
                        request.query_params.get("user", ""),
                        request.query_params.get("q", ""))
    tampon = io.StringIO()
    plume = csv.writer(tampon, delimiter=";")
    plume.writerow(["quand", "qui", "quoi", "sur", "serveur", "adresse", "details"])
    for l in lignes:
        plume.writerow([l["at"], l["username"], l["action"], l["target"],
                        l["instance_id"], l["ip"], l["details"]])
    return PlainTextResponse(
        tampon.getvalue(), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="journal-audit.csv"'})


# ── Sauvegarde et restauration (P9) ────────────────────────────

async def backups_list(request: Request):
    require_superadmin(request)
    return ok({"items": await run_in_threadpool(backup.lister), "kept": backup.GARDEES})


async def backup_create(request: Request):
    user = require_superadmin(request)
    archive = await run_in_threadpool(backup.creer)
    audit.ecrire(request, user, "sauvegarde_creee", archive["name"])
    return ok(archive, 201)


async def backup_verify(request: Request):
    """Lue pour de vrai : une sauvegarde qu'on n'a jamais ouverte n'est pas une sauvegarde."""
    require_superadmin(request)
    nom = safe_basename(request.path_params["name"])
    if not nom:
        raise ApiError(400, "Nom d'archive invalide")
    bilan = await run_in_threadpool(backup.verifier, nom)
    if "raison" in bilan:
        bilan["raison"] = traduire(bilan["raison"])
    return ok(bilan)


async def backup_restore(request: Request):
    user = require_superadmin(request)
    nom = safe_basename(request.path_params["name"])
    if not nom:
        raise ApiError(400, "Nom d'archive invalide")
    try:
        bilan = await run_in_threadpool(backup.restaurer, nom)
    except ValueError as e:
        # Archive refusée par la vérification : rien n'a été touché.
        raise ApiError(409, f"Archive inutilisable : {e}")
    except OSError as e:
        raise ApiError(500, f"Restauration impossible : {e}")
    audit.ecrire(request, user, "sauvegarde_restauree", nom, details={"filet": bilan["safety"]})
    return ok(bilan)


async def backup_download(request: Request):
    """L'archive elle-même : une sauvegarde qui ne quitte jamais la machine ne protège de rien."""
    require_superadmin(request)
    nom = safe_basename(request.path_params["name"])
    if not nom or not os.path.isfile(backup.chemin(nom)):
        raise ApiError(404, "Archive introuvable")
    return FileResponse(backup.chemin(nom), media_type="application/zip", filename=nom)


routes = [
    Route("/api/admin/panel-logs", panel_logs),
    Route("/api/admin/audit", audit_log),
    Route("/api/admin/backups", backups_list),
    Route("/api/admin/backups", backup_create, methods=["POST"]),
    Route("/api/admin/backups/{name}/verify", backup_verify, methods=["POST"]),
    Route("/api/admin/backups/{name}/restore", backup_restore, methods=["POST"]),
    Route("/api/admin/backups/{name}/download", backup_download),
    Route("/api/admin/audit/export", audit_export),
    Route("/api/admin/install", install_settings),
    Route("/api/admin/install", patch_install_settings, methods=["PATCH"]),
    Route("/api/admin/players", list_players),
    Route("/api/admin/i/{instanceId}/players/{username}", player_card),
    Route("/api/admin/i/{instanceId}/players/{username}", patch_player_card, methods=["PATCH"]),
    Route("/api/admin/users", list_users),
    Route("/api/admin/users", create_user, methods=["POST"]),
    Route("/api/admin/users/{id}/role", set_role, methods=["PATCH"]),
    Route("/api/admin/users/{id}/password", reset_password, methods=["PATCH"]),
    Route("/api/admin/users/{id}", delete_user, methods=["DELETE"]),
    Route("/api/admin/i/{instanceId}/consistency", consistency),
    Route("/api/admin/i/{instanceId}/consistency/fix", consistency_fix, methods=["POST"]),
    Route("/api/admin/i/{instanceId}/scan-import", scan_import, methods=["POST"]),
    Route("/api/admin/i/{instanceId}/plugins", plugins),
    Route("/api/admin/i/{instanceId}/mods/analyze-existing", analyze_existing, methods=["POST"]),
]
