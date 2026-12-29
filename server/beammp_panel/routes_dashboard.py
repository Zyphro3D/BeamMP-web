"""Routes du tableau de bord : mods, images, cartes, config, journaux, serveur."""

from __future__ import annotations

import os
import re
import shutil
import sqlite3
from pathlib import Path

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route

from . import config as C
from . import audit
from . import library
from . import servers
from .activity import log_activity
from .agent import CHANNELS, can_restart, check_for_update, restart_via_agent, set_channel, update_via_agent
from .analyzer import analyze_upload, analyze_zip, to_webp
from .db import db, dumps, now_iso
from .discord import notify_map_change, notify_mod_upload, notify_restart, notify_update
from .files import delete_file, ensure_dir, read_text, safe_basename, tail_lines, write_text
from .logwatch import active_alerts
from .modstate import (ALLOWED_CONFIG_KEYS, CONFIG_KEY_TOML_TYPE, READONLY_CONFIG_KEYS, SECRET_CONFIG_KEYS, activate_map, format_toml_value, is_earth_map, level_of, map_config_value, map_levels, valid_map_id, read_config_entries,
                       set_mod_active, set_toml_key)
from .security import ApiError, limiter, require_admin, require_auth
from .status import invalidate_cache
from .web import instance_or_404, int_param, json_body, ok

MAX_UPLOAD_BYTES = 500 * 1024 * 1024
MAX_IMAGE_BYTES = 20 * 1024 * 1024
ZIP_MAGIC = b"PK\x03\x04"


async def _single_file(request: Request, max_bytes: int) -> tuple[UploadFile, dict[str, str]]:
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > max_bytes + 1024 * 1024:
        raise ApiError(413, f"Fichier trop gros (maximum {max_bytes // (1024 * 1024)} Mo)")
    try:
        # python-multipart écrit les fichiers sur disque au-delà de 1 Mo :
        # un zip de 400 Mo ne passe plus par la RAM comme dans la v2.
        form = await request.form(max_files=1, max_fields=20)
    except Exception:
        raise ApiError(400, "Formulaire multipart invalide")
    upload = next((v for v in form.values() if isinstance(v, UploadFile)), None)
    if upload is None:
        raise ApiError(400, "No file")
    # Content-Length absent (envoi « chunked ») : seule la taille réellement reçue fait foi.
    if upload.size is not None and upload.size > max_bytes:
        await upload.close()
        raise ApiError(413, f"Fichier trop gros (maximum {max_bytes // (1024 * 1024)} Mo)")
    fields = {k: v for k, v in form.items() if isinstance(v, str)}
    return upload, fields


# ── Mods ───────────────────────────────────────────────────────

async def list_mods(request: Request):
    require_auth(request)
    return ok(db().all("SELECT * FROM mods WHERE instance_id = ? ORDER BY type, name",
                       [request.path_params["instanceId"]]))


async def upload_mod(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    upload, fields = await _single_file(request, MAX_UPLOAD_BYTES)
    try:
        name = (fields.get("name") or "").strip()
        type_ = fields.get("type") or ""
        desc = fields.get("description") or ""
        map_id = fields.get("map_id") or None
        if not name or type_ not in ("mod", "vehicle", "map"):
            raise ApiError(400, "name and type are required")
        if map_id is not None and not valid_map_id(map_id):
            raise ApiError(400, "map_id invalide (lettres, chiffres, . _ - seulement)")

        filename = os.path.basename(upload.filename or "")
        if os.path.splitext(filename)[1].lower() not in (".zip", ".pak"):
            raise ApiError(400, "Seuls les fichiers .zip et .pak sont autorisés")
        await upload.seek(0)
        if await upload.read(4) != ZIP_MAGIC:
            raise ApiError(400, "Fichier invalide : le contenu ne correspond pas à une archive ZIP/PAK valide")

        safe_filename = re.sub(r"[^a-zA-Z0-9._-]", "_", filename)
        if not safe_filename or safe_filename.startswith("."):
            raise ApiError(400, "Nom de fichier invalide")
        # Vérifier la base AVANT d'écrire : écrire d'abord écraserait le
        # fichier d'un mod existant en cas de collision de nom.
        if db().one("SELECT id FROM mods WHERE instance_id = ? AND filename = ?", [inst.id, safe_filename]):
            raise ApiError(409, f'Un mod avec le fichier "{safe_filename}" existe déjà')
        # Bibliothèque commune : un zip déjà utilisé par un autre serveur ne s'écrase pas, il s'ajoute depuis la
        # bibliothèque. Un zip qui n'y sert plus à personne peut être remplacé.
        in_library = library.shared({"filename": safe_filename})
        if in_library and library.users(safe_filename):
            raise ApiError(409, f'"{safe_filename}" est déjà dans la bibliothèque : ajoute-le depuis la bibliothèque')

        # Une seule carte active : une nouvelle carte arrive inactive s'il y
        # en a déjà une — et son zip va alors dans inactive_map/, pas dans
        # Client/ (la v2 l'y mettait quand même : les joueurs la téléchargeaient).
        start_active = True
        if type_ == "map" and db().one(
                "SELECT id FROM mods WHERE instance_id = ? AND type = 'map' AND active = 1 LIMIT 1", [inst.id]):
            start_active = False
        if in_library:
            dest = library.lib_file(safe_filename)      # puis lié dans Client/ s'il est actif
        else:
            sub = "Client" if start_active or type_ != "map" else "inactive_map"
            dest = os.path.join(inst.beammp.resources_path, sub, safe_filename)
        ensure_dir(os.path.dirname(dest))
        tmp = dest + ".part"
        await upload.seek(0)

        def _copy() -> None:
            with open(tmp, "wb") as out:
                shutil.copyfileobj(upload.file, out, 1024 * 1024)
            os.replace(tmp, dest)
        try:
            await run_in_threadpool(_copy)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
    finally:
        await upload.close()

    image, metadata = await run_in_threadpool(
        analyze_upload, dest, type_, C.config.images_path, Path(safe_filename).stem, inst.id)
    if type_ == "map" and map_id is None:
        # Champ laissé vide : le niveau est lu dans le zip (levels/<nom>/). Un pack à plusieurs niveaux reste sans :
        # le choix est demandé à l'activation.
        levels = await run_in_threadpool(map_levels, inst, {"filename": safe_filename, "type": "map"})
        map_id = levels[0] if len(levels) == 1 else None
    desc_json = dumps({"fr": desc}) if desc else None
    try:
        cur = db().run(
            "INSERT INTO mods (instance_id, name, type, filename, description, active, map_id, image, metadata, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [inst.id, name, type_, safe_filename, desc_json, int(start_active), map_id, image, dumps(metadata), now_iso()])
    except sqlite3.IntegrityError:
        raise ApiError(409, f'Un mod avec le fichier "{safe_filename}" existe déjà')
    if in_library:
        await run_in_threadpool(library.place, inst, db().one("SELECT * FROM mods WHERE id = ?", [cur.lastrowid]),
                                start_active)
    log_activity(inst.id, "mod_upload", f"Mod uploadé · {name}", params={"name": name})
    await notify_mod_upload(inst, name, type_, os.path.getsize(dest) if os.path.exists(dest) else 0, bool(start_active))
    return ok(db().one("SELECT * FROM mods WHERE id = ?", [cur.lastrowid]))


async def toggle_mod(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    mod_id = int_param(request, "id")
    row = db().one("SELECT type, active FROM mods WHERE id = ? AND instance_id = ?", [mod_id, inst.id])
    if not row:
        raise ApiError(404, "Not found")
    # Les cartes ont un seul emplacement « actif », géré par /maps/activate.
    if row["type"] == "map":
        raise ApiError(400, "Use /maps/activate to change the active map instead of toggling it")
    mod = await run_in_threadpool(set_mod_active, inst, mod_id, not row["active"])
    if not mod:
        raise ApiError(404, "Not found")
    return ok({**mod, "needsRestart": True})


async def delete_mod(request: Request):
    utilisateur = require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    mod_id = int_param(request, "id")
    mod = db().one("SELECT * FROM mods WHERE id = ? AND instance_id = ?", [mod_id, inst.id])
    if not mod:
        raise ApiError(404, "Not found")
    if mod["is_official"] and not library.is_game_map(mod):
        raise ApiError(403, "Cannot delete an official mod/map")
    if is_earth_map(mod):
        raise ApiError(403, "BeamNG.Earth ne se supprime pas d'ici : active une autre carte pour le ranger")
    db().run("DELETE FROM mods WHERE id = ? AND instance_id = ?", [mod_id, inst.id])
    # Le zip reste dans la bibliothèque tant qu'un autre serveur l'utilise ; seul le lien de ce serveur part.
    await run_in_threadpool(library.forget, inst, mod)
    _drop_image_if_unused(mod["image"])
    audit.ecrire(request, utilisateur, "mod_supprime", mod["name"], inst.id,
                 {"fichier": mod["filename"], "type": mod["type"]})
    return ok({"deleted": True})


def _drop_image_if_unused(image: str | None) -> None:
    """Une image peut servir à plusieurs serveurs (mod ajouté depuis la bibliothèque) : supprimée au dernier."""
    if image and not db().one("SELECT id FROM mods WHERE image = ? LIMIT 1", [image]):
        delete_file(os.path.join(C.config.images_path, image))


async def toggle_official(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    mod_id = int_param(request, "id")
    row = db().one("SELECT filename FROM mods WHERE id = ? AND instance_id = ?", [mod_id, inst.id])
    if row and library.is_game_map(row):
        raise ApiError(400, "Une carte livrée avec le jeu reste officielle : supprime-la de la liste si elle ne sert plus")
    cur = db().run("UPDATE mods SET is_official = NOT is_official WHERE id = ? AND instance_id = ?", [mod_id, inst.id])
    if cur.rowcount == 0:
        raise ApiError(404, "Not found")
    return ok(db().one("SELECT * FROM mods WHERE id = ?", [mod_id]))


async def patch_description(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    mod_id = int_param(request, "id")
    body = await json_body(request)
    lang = body.get("lang")
    text = body.get("text") or ""
    if not isinstance(lang, str) or not re.fullmatch(r"[a-z]{2,5}", lang):
        raise ApiError(400, "lang must be a 2-5 char code (fr, en, de…)")
    if not isinstance(text, str):
        raise ApiError(400, "text must be a string")
    mod = db().one("SELECT description FROM mods WHERE id = ? AND instance_id = ?", [mod_id, inst.id])
    if not mod:
        raise ApiError(404, "Not found")
    desc = mod["description"] if isinstance(mod["description"], dict) else {}
    if text == "":
        desc.pop(lang, None)
    else:
        desc[lang] = text
    db().run("UPDATE mods SET description = ? WHERE id = ?", [dumps(desc), mod_id])
    return ok(db().one("SELECT * FROM mods WHERE id = ?", [mod_id]))


async def upload_image(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    mod_id = int_param(request, "id")  # sert à construire un chemin : forcé numérique
    upload, _ = await _single_file(request, MAX_IMAGE_BYTES)
    try:
        data = await upload.read(MAX_IMAGE_BYTES + 1)
    finally:
        await upload.close()
    if len(data) > MAX_IMAGE_BYTES:
        raise ApiError(413, "Image trop grosse")
    try:
        webp = await run_in_threadpool(to_webp, data, (400, 400), 80)
    except Exception:
        raise ApiError(400, "Fichier image invalide")
    mod = db().one("SELECT image FROM mods WHERE id = ? AND instance_id = ?", [mod_id, inst.id])
    if not mod:
        raise ApiError(404, "Not found")
    img_name = f"{mod_id}.webp"
    ensure_dir(C.config.images_path)
    Path(C.config.images_path, img_name).write_bytes(webp)
    # L'ancienne image extraite du zip devenait orpheline dans la v2.
    old = mod["image"]
    db().run("UPDATE mods SET image = ? WHERE id = ?", [img_name, mod_id])
    if old and old != img_name:
        _drop_image_if_unused(old)
    return ok({"image": img_name})


# ── Bibliothèque commune ───────────────────────────────────────

def _library_or_400() -> None:
    if not library.enabled():
        raise ApiError(400, "Bibliothèque de mods indisponible : les serveurs ne tournent pas dans le conteneur « jeu »")


async def library_list(request: Request):
    require_admin(request)
    if not library.enabled():
        return ok({"enabled": False, "items": []})
    return ok({"enabled": True, "items": await run_in_threadpool(library.listing)})


def _add_from_library(inst, filename: str) -> dict:
    path = library.lib_file(filename)
    if not library.shared({"filename": filename}) or not os.path.isfile(path):
        raise ApiError(404, "Absent de la bibliothèque")
    if db().one("SELECT id FROM mods WHERE instance_id = ? AND filename = ?", [inst.id, filename]):
        raise ApiError(409, f'"{filename}" est déjà sur ce serveur')
    known = {i.id for i in C.config.instances}
    source = next((r for r in db().all("SELECT * FROM mods WHERE filename = ? ORDER BY id", [filename])
                   if r["instance_id"] in known), None)
    if source:
        name, type_, map_id, metadata = source["name"], source["type"], source["map_id"], source["metadata"]
        desc = source["description"]
        image = None
        if source["image"] and os.path.isfile(os.path.join(C.config.images_path, source["image"])):
            # Une image à soi : changer celle d'un serveur ne change pas celle des autres
            image = f"{re.sub(r'[^A-Za-z0-9_-]', '_', inst.id)}_lib_{Path(filename).stem}.webp"
            shutil.copyfile(os.path.join(C.config.images_path, source["image"]),
                            os.path.join(C.config.images_path, image))
    else:   # zip que plus aucun serveur n'utilise : relu comme à l'import
        a = analyze_zip(path, "client", C.config.images_path, Path(filename).stem, inst.id)
        name, type_, image, metadata, desc = a["name"], a["type"], a["imageFilename"], a["metadata"], None
        map_id = a["mapId"] if a["mapId"] and valid_map_id(a["mapId"]) else None
    # Comme à l'envoi : une carte arrive rangée si ce serveur en a déjà une active
    start_active = not (type_ == "map" and db().one(
        "SELECT id FROM mods WHERE instance_id = ? AND type = 'map' AND active = 1 LIMIT 1", [inst.id]))
    try:
        cur = db().run(
            "INSERT INTO mods (instance_id, name, type, filename, description, active, map_id, image, metadata, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [inst.id, name, type_, filename, dumps(desc) if desc else None, int(start_active), map_id, image,
             dumps(metadata), now_iso()])
    except sqlite3.IntegrityError:
        raise ApiError(409, f'"{filename}" est déjà sur ce serveur')
    mod = library.place(inst, db().one("SELECT * FROM mods WHERE id = ?", [cur.lastrowid]), start_active)
    return db().one("SELECT * FROM mods WHERE id = ?", [mod["id"]])


async def mods_from_library(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    _library_or_400()
    body = await json_body(request)
    filename = safe_basename(body.get("filename"))
    if not filename:
        raise ApiError(400, "filename requis")
    mod = await run_in_threadpool(_add_from_library, inst, filename)
    log_activity(inst.id, "mod_upload", f"Mod ajouté depuis la bibliothèque · {mod['name']}", params={"name": mod["name"]})
    return ok({**mod, "needsRestart": True})


async def library_delete(request: Request):
    utilisateur = require_admin(request)
    _library_or_400()
    filename = safe_basename(request.path_params["filename"])
    if not filename or not library.shared({"filename": filename}):
        raise ApiError(400, "Nom de fichier invalide")
    if library.users(filename, archived=False):
        raise ApiError(409, "Encore utilisé par un serveur : retire-le d'abord de chaque serveur")
    if not os.path.isfile(library.lib_file(filename)):
        raise ApiError(404, "Absent de la bibliothèque")
    # Seuls des serveurs archivés l'avaient encore : leurs lignes partent avec lui (leur archive garde un lien mort,
    # sans effet : un serveur archivé ne tourne plus)
    db().run("DELETE FROM mods WHERE filename = ?", [filename])
    await run_in_threadpool(library.unlink_everywhere, filename)
    delete_file(library.lib_file(filename))
    audit.ecrire(request, utilisateur, "bibliotheque_zip_supprime", filename)
    return ok({"deleted": True})


async def library_archive(request: Request):
    """Range un zip inutilisé au lieu de l'effacer (P7) : il quitte la bibliothèque, pas le disque."""
    utilisateur = require_admin(request)
    _library_or_400()
    filename = safe_basename(request.path_params["filename"])
    if not filename or not library.shared({"filename": filename}):
        raise ApiError(400, "Nom de fichier invalide")
    if library.users(filename, archived=False):
        raise ApiError(409, "Encore utilisé par un serveur : retire-le d'abord de chaque serveur")
    if not os.path.isfile(library.lib_file(filename)):
        raise ApiError(404, "Absent de la bibliothèque")
    await run_in_threadpool(library.archive, filename)
    audit.ecrire(request, utilisateur, "bibliotheque_zip_range", filename)
    return ok({"archived": True})


async def library_archived(request: Request):
    require_admin(request)
    _library_or_400()
    return ok({"items": await run_in_threadpool(library.archived_listing)})


async def library_restore(request: Request):
    """Remet un zip archivé dans la bibliothèque."""
    utilisateur = require_admin(request)
    _library_or_400()
    filename = safe_basename(request.path_params["filename"])
    if not filename or not os.path.isfile(library.archive_file(filename)):
        raise ApiError(404, "Absent de l'archive")
    try:
        await run_in_threadpool(library.restore, filename)
    except FileExistsError:
        raise ApiError(409, "Un zip du même nom est déjà dans la bibliothèque")
    audit.ecrire(request, utilisateur, "bibliotheque_zip_remis", filename)
    return ok({"restored": True})


# ── Cartes ─────────────────────────────────────────────────────

async def add_game_map(request: Request):
    """Ajoute à la liste une carte livrée avec le jeu (aucun zip). Le nom de niveau est libre : la liste dépend de la
    version de BeamNG, que le serveur ne connaît pas. L'interface en suggère, elle n'en impose pas."""
    utilisateur = require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    level = (await json_body(request)).get("level")
    if not isinstance(level, str) or not valid_map_id(level):
        raise ApiError(400, "Niveau invalide")
    level = map_config_value(level).split("/")[2]
    if db().one("SELECT id FROM mods WHERE instance_id = ? AND type = 'map' AND lower(map_id) IN (?, ?)",
                [inst.id, level.lower(), map_config_value(level).lower()]):
        raise ApiError(409, f"La carte « {level} » est déjà dans la liste")
    name = level.replace("_", " ").title().replace("Usa", "USA")
    try:
        cur = db().run("INSERT INTO mods (instance_id, name, type, filename, active, map_id, is_official, created_at) "
                       "VALUES (?, ?, 'map', ?, 0, ?, 1, ?)",
                       [inst.id, name, library.GAME_MAP_PREFIX + level, level, now_iso()])
    except sqlite3.IntegrityError:
        raise ApiError(409, f"La carte « {level} » est déjà dans la liste")
    audit.ecrire(request, utilisateur, "carte_jeu_ajoutee", name, inst.id, {"niveau": level})
    return ok(db().one("SELECT * FROM mods WHERE id = ?", [cur.lastrowid]))


async def maps_activate(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    body = await json_body(request)
    mod_id, level = body.get("mod_id"), body.get("level")
    if mod_id is None:
        # Ancienne forme {map_id} : la carte est cherchée par son niveau.
        map_id = body.get("map_id")
        if not isinstance(map_id, str) or not map_id:
            raise ApiError(400, "map_id is required")
    else:
        if not isinstance(mod_id, int) or isinstance(mod_id, bool):
            raise ApiError(400, "mod_id invalide")
        if level is not None and (not isinstance(level, str) or not valid_map_id(level)):
            raise ApiError(400, "Niveau invalide")
        mod = db().one("SELECT * FROM mods WHERE id = ? AND instance_id = ? AND type = 'map'", [mod_id, inst.id])
        if not mod:
            raise ApiError(404, "Map not found")
        levels = await run_in_threadpool(map_levels, inst, mod)
        saved = level_of(mod.get("map_id"))
        if level is not None:
            if levels and level not in levels:
                raise ApiError(400, f"Le niveau « {level} » n'est pas dans le zip de cette carte")
            map_id = level
        elif saved and (not levels or saved in levels):
            map_id = saved                     # identifiant connu et toujours présent dans le zip
        elif len(levels) == 1:
            map_id = levels[0]                 # absent ou faux en base : repris du zip
        elif len(levels) > 1:
            return ok({"error": "Cette carte contient plusieurs niveaux : choisis celui à charger.",
                       "levels": levels}, 409)
        else:
            raise ApiError(400, "Aucun niveau (dossier levels/) trouvé dans le zip de cette carte")
    previous = db().one("SELECT name FROM mods WHERE instance_id = ? AND type = 'map' AND active = 1 LIMIT 1", [inst.id])
    good, result = await run_in_threadpool(activate_map, inst, map_id, mod_id)
    if not good:
        # 404 pour une carte inconnue (comme avant) ; 409 quand la carte existe mais ne peut pas être activée.
        raise ApiError(404 if result in ("Map not found", "Identifiant de carte invalide") else 409, result)
    invalidate_cache(inst.id)
    log_activity(inst.id, "map_change", f"Carte changée → {result['name']}", params={"map": result["name"]})
    await notify_map_change(inst, result, previous["name"] if previous else None)
    return ok({"activated": map_id, "needsRestart": True})


# ── Configuration ──────────────────────────────────────────────

async def get_config(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    content = read_text(inst.beammp.config_path)
    if not content:
        raise ApiError(404, "ServerConfig.toml not found or empty")
    return ok(read_config_entries(content))


async def patch_config(request: Request):
    utilisateur = require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    body = await json_body(request)
    for key in body:
        if key in READONLY_CONFIG_KEYS:
            # Le port vient du panneau, la carte de l'écran Cartes : on refuse plutôt que de
            # laisser croire que c'est écrit ici (refonte 12/2026).
            raise ApiError(400, f"Réglage décidé ailleurs dans le panneau : {key}")
        if key not in ALLOWED_CONFIG_KEYS:
            raise ApiError(400, f"Clé de configuration non autorisée : {key}")
    # Une valeur absente (null) ne touche pas au réglage : elle s'écrivait « None » dans le fichier,
    # AuthKey comprise (29/12/2026).
    body = {k: v for k, v in body.items() if v is not None}
    for key in (k for k in body if CONFIG_KEY_TOML_TYPE.get(k) == "number"):
        # format_toml_value écrivait 0 pour une valeur illisible : un serveur à zéro place, sans un mot.
        try:
            n = float(body[key])
        except (TypeError, ValueError):
            n = -1
        if isinstance(body[key], bool) or n < 0 or not n.is_integer():
            raise ApiError(400, f"{key} attend un nombre entier positif")
    # L'AuthKey est l'identité du serveur auprès de BeamMP : seul le super-admin y touche,
    # et un champ laissé vide garde celle qui est en place (on ne l'efface pas par mégarde).
    if "AuthKey" in body:
        if utilisateur.get("role") != "superadmin":
            raise ApiError(403, "AuthKey : super-admin seulement")
        if not str(body["AuthKey"]).strip():
            del body["AuthKey"]
        elif not servers.AUTH_KEY_RE.match(str(body["AuthKey"]).strip()):
            # Même contrôle qu'à l'ajout d'un serveur : une clé mal collée coupait le serveur de la liste.
            raise ApiError(400, servers.KEY_INVALID)
        elif servers.key_in_use(str(body["AuthKey"]).strip(), C.config.instances, inst.id):
            raise ApiError(400, servers.KEY_IN_USE)
    content = read_text(inst.beammp.config_path)
    if not content:
        raise ApiError(404, "ServerConfig.toml not found")
    for key, raw in body.items():
        value = raw if isinstance(raw, str) else ("true" if raw is True else "false" if raw is False else str(raw))
        # Retirer les fins de ligne : sinon une valeur pourrait injecter une
        # ligne TOML entière (une fausse AuthKey) malgré la liste blanche.
        value = re.sub(r"[\r\n  ]", "", value)
        content = set_toml_key(content, key, format_toml_value(key, value))
    write_text(inst.beammp.config_path, content)
    invalidate_cache(inst.id)
    # Le journal garde les clés changées ; l'AuthKey y entre comme « défini », jamais sa valeur.
    audit.ecrire(request, utilisateur, "reglages_serveur", inst.name, inst.id,
                 {"cles": ", ".join(sorted(body)), **{k: v for k, v in body.items() if k == "AuthKey"}})
    return ok({"updated": True})


# ── Journaux et alertes ────────────────────────────────────────

async def get_logs(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    raw = request.query_params.get("lines", "100")
    n = int(raw) if raw.isdigit() and int(raw) > 0 else 100
    n = min(n, 5000)
    lines = await run_in_threadpool(tail_lines, inst.beammp.log_path, n)
    return ok({"lines": lines})


async def download_logs(request: Request):
    """Le journal complet du serveur de jeu, en pièce jointe.

    L'écran n'en montre que les dernières lignes ; pour chercher une panne ancienne il faut le
    fichier entier. Il est servi tel quel, sans être chargé en mémoire par le panneau."""
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    chemin = Path(inst.beammp.log_path)
    if not chemin.is_file():
        raise ApiError(404, "Aucun journal pour ce serveur")
    # Nom de fichier sans rien du chemin du disque : seul l'identifiant du serveur en sort.
    nom = f"{safe_basename(inst.id) or 'serveur'}-Server.log"
    return FileResponse(chemin, media_type="text/plain; charset=utf-8", filename=nom)


async def get_alerts(request: Request):
    require_auth(request)
    inst = instance_or_404(request.path_params["instanceId"])
    return ok(active_alerts(inst.id))


# ── Serveur ────────────────────────────────────────────────────

async def server_restart(request: Request):
    user = require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    # Une session admin volée ne doit pas pouvoir faire tourner le serveur en boucle.
    limiter.check(request, f"restart:{inst.id}", 3, 60)
    if not can_restart(inst):
        raise ApiError(501, "beammp-agent non configuré pour cette instance — voir BEAMMP_AGENT_URL/TOKEN/SERVICE dans .env")
    good, err = await restart_via_agent(inst)
    if not good:
        raise ApiError(502, err or "Redémarrage impossible")
    log_activity(inst.id, "server_restart", "Serveur redémarré")
    audit.ecrire(request, user, "serveur_redemarre", inst.name, inst.id)
    await notify_restart(inst, user["username"])
    return ok({"restarted": True})


async def server_update_check(request: Request):
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    return ok(await check_for_update(inst))


async def server_update_channel(request: Request):
    """Canal de mise à jour du serveur : stable, préversion, ou une version précise de la liste (retour arrière compris)."""
    require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    body = await json_body(request)
    channel, version = body.get("channel"), body.get("version")
    if channel not in CHANNELS:
        raise ApiError(400, "Canal inconnu (stable, prerelease ou pinned)")
    if channel == "pinned":
        info = await check_for_update(inst)
        if not info["enabled"]:
            raise ApiError(501, "Mise à jour non configurée pour cette instance")
        if not isinstance(version, str) or version not in {v["version"] for v in info.get("versions", [])}:
            raise ApiError(400, "Version introuvable parmi les releases installables")
    else:
        version = None
    set_channel(inst, channel, version)
    log_activity(inst.id, "server_update_channel",
                 f"Canal de mise à jour du serveur : {channel}{' ' + version if version else ''}",
                 params={"channel": channel, "version": version or ""})
    return ok(await check_for_update(inst))


async def server_update(request: Request):
    utilisateur = require_admin(request)
    inst = instance_or_404(request.path_params["instanceId"])
    limiter.check(request, f"update:{inst.id}", 2, 300)
    before = await check_for_update(inst)
    if not before["enabled"]:
        raise ApiError(501, "Mise à jour non configurée pour cette instance — voir BEAMMP_AGENT_ASSET dans .env")
    good, result = await update_via_agent(inst)
    if not good:
        raise ApiError(502, result)
    log_activity(inst.id, "server_update", f"Serveur mis à jour vers {result}", params={"version": result})
    audit.ecrire(request, utilisateur, "serveur_mis_a_jour", inst.name, inst.id,
                 {"avant": before.get("currentVersion"), "apres": str(result)})
    await notify_update(inst, before.get("currentVersion"), str(result))
    return ok({"updated": True, "version": result})


routes = [
    Route("/api/i/{instanceId}/mods", list_mods),
    Route("/api/i/{instanceId}/mods/upload", upload_mod, methods=["POST"]),
    Route("/api/i/{instanceId}/mods/from-library", mods_from_library, methods=["POST"]),
    Route("/api/library", library_list),
    Route("/api/library/archived", library_archived),
    Route("/api/library/{filename}", library_delete, methods=["DELETE"]),
    Route("/api/library/{filename}/archive", library_archive, methods=["POST"]),
    Route("/api/library/{filename}/restore", library_restore, methods=["POST"]),
    Route("/api/i/{instanceId}/mods/{id}/toggle", toggle_mod, methods=["POST"]),
    Route("/api/i/{instanceId}/mods/{id}", delete_mod, methods=["DELETE"]),
    Route("/api/i/{instanceId}/mods/{id}/official", toggle_official, methods=["PATCH"]),
    Route("/api/i/{instanceId}/mods/{id}/description", patch_description, methods=["PATCH"]),
    Route("/api/i/{instanceId}/mods/{id}/image", upload_image, methods=["POST"]),
    Route("/api/i/{instanceId}/maps/game", add_game_map, methods=["POST"]),
    Route("/api/i/{instanceId}/maps/activate", maps_activate, methods=["POST"]),
    Route("/api/i/{instanceId}/config", get_config, methods=["GET"]),
    Route("/api/i/{instanceId}/config", patch_config, methods=["PATCH"]),
    Route("/api/i/{instanceId}/logs", get_logs),
    Route("/api/i/{instanceId}/logs/download", download_logs),
    Route("/api/i/{instanceId}/alerts", get_alerts),
    Route("/api/i/{instanceId}/server/restart", server_restart, methods=["POST"]),
    Route("/api/i/{instanceId}/server/update-check", server_update_check),
    Route("/api/i/{instanceId}/server/update", server_update, methods=["POST"]),
    Route("/api/i/{instanceId}/server/update-channel", server_update_channel, methods=["PUT"]),
]
