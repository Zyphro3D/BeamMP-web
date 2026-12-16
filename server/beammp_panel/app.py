"""Application Starlette : middlewares, routes, interface, démarrage."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import re
import secrets
from pathlib import Path

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import (VERSION, appmode, audit, backup, library, logwatch, modstate, panellog, premier_demarrage, reglages_panneau, routes_admin, routes_app, routes_auth, routes_dashboard, routes_discord,
               routes_console, routes_earth, routes_overview, routes_presets, routes_public, routes_servers, supervisor,
               updater)
from . import config as C
from .db import db, init_db, now_iso
from .security import ApiError, hash_password

log = logging.getLogger("beammp_panel")

# Mêmes en-têtes que @fastify/helmet dans la v2. Pas de 'unsafe-inline'
# pour les scripts : le build Vite n'émet qu'un <script src> externe.
CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "connect-src 'self'",
    "font-src 'self'",
    "frame-src 'none'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'self'",
    "script-src-attr 'none'",
])
SECURITY_HEADERS = [
    (b"cross-origin-opener-policy", b"same-origin"),
    (b"cross-origin-resource-policy", b"same-origin"),
    (b"origin-agent-cluster", b"?1"),
    (b"referrer-policy", b"no-referrer"),
    (b"strict-transport-security", b"max-age=15552000; includeSubDomains"),
    (b"x-content-type-options", b"nosniff"),
    (b"x-dns-prefetch-control", b"off"),
    (b"x-download-options", b"noopen"),
    (b"x-frame-options", b"SAMEORIGIN"),
    (b"x-permitted-cross-domain-policies", b"none"),
    (b"x-xss-protection", b"0"),
    (b"x-beammp-panel-version", VERSION.encode()),
]


def csp_header() -> bytes:
    """CSP avec un jeton aléatoire neuf à chaque réponse. Aucun script du panel ne le porte : il sert au script de
    détection des robots que Cloudflare injecte derrière son proxy (il recopie le jeton lu dans l'en-tête), qui était
    bloqué en console. Sans Cloudflare devant, il ne change rien."""
    return CSP.replace("script-src 'self'", f"script-src 'self' 'nonce-{secrets.token_urlsafe(16)}'", 1).encode()


# Durées de cache des fichiers servis : les fichiers du build ont une empreinte dans leur nom (jamais réécrits),
# les aperçus peuvent être remplacés sous le même nom, la page d'entrée doit toujours être relue.
CACHE_IMMUABLE = b"public, max-age=31536000, immutable"
CACHE_IMAGES = b"public, max-age=604800"
CACHE_PAGE = b"no-cache"


def cache_header(path: str, content_type: bytes) -> bytes | None:
    if path.startswith("/api/") or path == "/api":
        return None
    if path.startswith("/assets/") and not content_type.startswith(b"text/html"):   # fichier absent : la page d'entrée revient
        return CACHE_IMMUABLE
    if path.startswith("/images/"):
        return CACHE_IMAGES
    if content_type.startswith(b"text/html"):
        return CACHE_PAGE
    return None


class HeadersMiddleware:
    """Ajoute les en-têtes de sécurité et de cache à chaque réponse (ASGI pur : compatible SSE)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                existing = {k.lower() for k, _ in headers}
                ajout = [h for h in SECURITY_HEADERS if h[0] not in existing]
                if b"content-security-policy" not in existing:
                    ajout.append((b"content-security-policy", csp_header()))
                if b"cache-control" not in existing and message.get("status", 200) == 200:
                    ctype = next((v for k, v in headers if k.lower() == b"content-type"), b"")
                    cache = cache_header(scope.get("path", ""), ctype)
                    if cache:
                        ajout.append((b"cache-control", cache))
                message["headers"] = headers + ajout
            await send(message)

        await self.app(scope, receive, send_with_headers)


# Un seul nom de fichier (ni / ni \, ni nom caché) : les aperçus importés gardent virgules, espaces ou accents
# (« Cote_Est,_USA.webp » en prod, 28/11/2026).
THUMB_NAME = re.compile(r"[^./\\\x00-\x1f][^/\\\x00-\x1f]{0,200}\.(?:webp|png|jpe?g)", re.I)
THUMB_WIDTH = 400


def make_thumb(src: Path, out: Path) -> None:
    """Réduit `src` à THUMB_WIDTH px de large au plus (WebP qualité 78), écriture atomique."""
    from PIL import Image, ImageOps
    with Image.open(src) as img:
        img = ImageOps.exif_transpose(img)
        if img.width > THUMB_WIDTH:
            img = img.resize((THUMB_WIDTH, round(img.height * THUMB_WIDTH / img.width)), Image.Resampling.LANCZOS)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        img.save(tmp, "WEBP", quality=78)
    os.replace(tmp, out)


def default_frontend_dir() -> str:
    candidates = [
        os.environ.get("FRONTEND_DIR", ""),
        str(Path(__file__).resolve().parent / "static"),
        str(Path(__file__).resolve().parents[2] / "frontend" / "dist"),
    ]
    return next((c for c in candidates if c and Path(c, "index.html").is_file()), "")


async def api_error(request: Request, exc: ApiError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


async def http_error(request: Request, exc: HTTPException):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)


async def server_error(request: Request, exc: Exception):
    log.exception("Erreur non gérée sur %s %s", request.method, request.url.path)
    return JSONResponse({"error": "Internal Server Error"}, status_code=500)


# Valeurs d'exemple publiques (.env.example, anciennes docs) : quiconque a lu
# le dépôt pourrait signer des jetons ou se connecter avec.
PLACEHOLDER_MARKS = ("change-me", "changeme", "change_me")
DEFAULT_PASSWORDS = {"changeme123", "changeme", "password", "motdepasse", "admin123"}


def _is_placeholder(value: str) -> bool:
    low = value.lower()
    return any(mark in low for mark in PLACEHOLDER_MARKS)


def check_startup() -> None:
    secret = C.config.jwt_secret
    if not secret:
        # Aucun JWT_SECRET : le panneau fabrique sa clé dans DATA_DIR et la relit
        # aux démarrages suivants. Plus besoin d'un .env écrit à la main.
        C.config.jwt_secret = secret = premier_demarrage.cle_de_session(C.config.data_dir)
    if _is_placeholder(secret):
        # Valeur posée explicitement, mais c'est celle du dépôt : quiconque l'a lue
        # pourrait signer des jetons. On le dit plutôt que de l'ignorer en silence,
        # sinon un .env à moitié rempli passerait pour un .env correct.
        raise SystemExit("[FATAL] JWT_SECRET est la valeur d'exemple de .env.example. Mettez une valeur aléatoire "
                         "forte (openssl rand -hex 32), ou retirez la ligne : le panneau fabrique sa clé tout seul.")
    if len(secret) < 32:
        raise SystemExit("[FATAL] JWT_SECRET trop court — 32 caractères minimum")
    if not C.config.allowed_origin:
        log.info("ALLOWED_ORIGIN non défini — mode même origine.")


def create_initial_superadmin() -> None:
    username = os.environ.get("SUPERADMIN_USERNAME")
    password = os.environ.get("SUPERADMIN_PASSWORD")
    if db().one("SELECT COUNT(*) AS n FROM users")["n"] > 0:
        return
    if not username or not password:
        if appmode.enabled():
            # Appli Windows : l'assistant de premier lancement demande lui-même le
            # compte et le mot de passe. En fabriquer un ici le court-circuiterait.
            return
        # Base vide et aucun compte annoncé dans l'environnement : plutôt qu'un
        # panneau sans personne pour s'y connecter, on fabrique le compte et on
        # écrit son mot de passe dans un fichier de DATA_DIR, lisible par le seul
        # propriétaire. Il disparaît dès que le mot de passe est changé.
        if username or password:
            log.warning("SUPERADMIN_USERNAME et SUPERADMIN_PASSWORD vont par paire — compte fabriqué par le panneau")
        username = username or premier_demarrage.COMPTE_PAR_DEFAUT
        password = premier_demarrage.mot_de_passe_jetable()
        db().run("INSERT INTO users (username, password, role, created_at) VALUES (?, ?, 'superadmin', ?)",
                 [username, hash_password(password), now_iso()])
        chemin = premier_demarrage.noter_premier_acces(C.config.data_dir, username, password, local_url())
        log.warning("Premier démarrage : compte « %s » créé. Mot de passe dans %s", username, chemin)
        return
    if len(password) < 8:
        log.warning("SUPERADMIN_PASSWORD trop court (8 caractères minimum) — ignoré")
        return
    if password.lower() in DEFAULT_PASSWORDS or _is_placeholder(password):
        log.warning("SUPERADMIN_PASSWORD est une valeur d'exemple connue — compte non créé, choisissez un vrai mot de passe")
        return
    db().run("INSERT INTO users (username, password, role, created_at) VALUES (?, ?, 'superadmin', ?)",
             [username, hash_password(password), now_iso()])
    log.info('SuperAdmin "%s" créé', username)


def local_url() -> str:
    host = C.config.host if C.config.host not in ("0.0.0.0", "::") else "127.0.0.1"
    return f"http://{host}:{C.config.port}/"


def _open_browser() -> None:
    import webbrowser
    target = local_url() + ("setup" if appmode.enabled() and not appmode.configured() else "")
    webbrowser.open(target)


def create_app(*, start_watchers: bool = True, frontend_dir: str | None = None) -> Starlette:
    # Le journal du panneau est gardé en mémoire pour l'écran « Journaux » (P5).
    panellog.install()
    frontend = frontend_dir if frontend_dir is not None else default_frontend_dir()
    images = C.config.images_path
    Path(images).mkdir(parents=True, exist_ok=True)

    async def thumb(request: Request):
        """Aperçu réduit à 400 px de large pour les grilles (cartes de mods, catalogue) : les anciens aperçus font jusqu'à
        640 px et 70 Ko pour une vignette de 112 px de haut. Fabriqué une fois, gardé dans images/.thumbs, refait si
        l'original change. Un nom hors du dossier ou illisible renvoie 404."""
        name = request.path_params["name"]
        if not THUMB_NAME.fullmatch(name):
            return JSONResponse({"error": "Not found"}, status_code=404)
        src = Path(images, name)
        if not src.is_file():
            return JSONResponse({"error": "Not found"}, status_code=404)
        out = Path(images, ".thumbs", Path(name).stem + ".webp")
        try:
            if not out.is_file() or out.stat().st_mtime < src.stat().st_mtime:
                await asyncio.to_thread(make_thumb, src, out)
        except Exception:      # image illisible : l'original reste servi tel quel
            log.warning("Miniature impossible pour %s", name)
            return FileResponse(src)
        return FileResponse(out, media_type="image/webp")

    async def spa(request: Request):
        path = request.path_params.get("path", "")
        if path.startswith("api/") or path == "api":
            return JSONResponse({"error": "Not found"}, status_code=404)
        if not frontend:
            return Response("Interface non construite (frontend/dist absent).", status_code=503)
        root = Path(frontend).resolve()
        target = (root / path).resolve()
        if path and target.is_file() and str(target).startswith(str(root) + os.sep):
            return FileResponse(target)
        return FileResponse(root / "index.html")

    routes = [
        *routes_public.routes,
        *routes_overview.routes,
        *routes_app.routes,
        *routes_auth.routes,
        *routes_dashboard.routes,
        *routes_admin.routes,
        *routes_presets.routes,
        *routes_discord.routes,
        *routes_console.routes,
        *routes_earth.routes,
        *routes_servers.routes,
        Route("/images/thumb/{name}", thumb),
        Mount("/images", app=StaticFiles(directory=images, check_dir=False), name="images"),
        Route("/{path:path}", spa),
    ]

    middleware = [Middleware(HeadersMiddleware)]
    if C.config.allowed_origin:
        middleware.append(Middleware(CORSMiddleware, allow_origins=[C.config.allowed_origin],
                                     allow_credentials=True, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                                     allow_headers=["Content-Type", "Authorization"]))

    watchers: dict[str, asyncio.Task] = {}   # suivi du journal, un par serveur

    def watch(inst) -> None:
        if start_watchers and inst.id not in watchers:
            watchers[inst.id] = logwatch.start_watcher(inst)

    async def unwatch(instance_id: str) -> None:
        task = watchers.pop(instance_id, None)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    routes_servers.watch_instance = watch
    routes_servers.unwatch_instance = unwatch

    async def start_runtime() -> None:
        if start_watchers:
            for inst in C.config.instances:
                watch(inst)
            # Appli Windows : le panel lance et surveille BeamMP-Server lui-même.
            await supervisor.start_all(C.config.instances)

    async def stop_runtime() -> None:
        for iid in list(watchers):
            await unwatch(iid)
        await supervisor.stop_all()

    async def reload_runtime() -> None:
        # Après l'assistant de premier lancement : nouveaux chemins BeamMP.
        await stop_runtime()
        appmode.apply_to_environ()
        C.set_config(C.load_config())
        reglages_panneau.appliquer()
        # Rétention du journal d'audit (P8) : les lignes trop vieilles partent au démarrage.
        # Un panneau qui tourne des mois ne doit pas garder un journal sans fin.
        try:
            partis = await asyncio.to_thread(audit.purge)
            if partis:
                log.info("Journal d'audit : %s lignes de plus de %s jours retirées", partis, audit.RETENTION_JOURS)
        except Exception:      # un ménage raté ne doit pas empêcher le panel de démarrer
            log.exception("Journal d'audit : ménage impossible")
        # Une archive par jour (P9), tenue par le panneau lui-même : rien à installer à côté.
        if start_watchers:
            app.state.backup_task = asyncio.get_running_loop().create_task(backup.boucle_quotidienne())
        await start_runtime()

    routes_app.reload_runtime = reload_runtime

    @contextlib.asynccontextmanager
    async def lifespan(app):
        init_db(C.config.db_path)
        # Réglages rangés en base : ils recouvrent ce que load_config() a lu dans
        # l'environnement, la base n'étant pas ouverte à ce moment-là.
        reglages_panneau.appliquer()
        create_initial_superadmin()
        try:
            await asyncio.to_thread(modstate.repair_map_ids, C.config.instances)
            for inst in C.config.instances:
                await asyncio.to_thread(modstate.ensure_earth_map, inst)
                await asyncio.to_thread(library.ensure_drop_dir, inst)    # Resources/import/ : mods d'un ancien serveur
        except Exception:      # une réparation ratée ne doit jamais empêcher le panel de démarrer
            log.exception("Réparation des identifiants de carte impossible")
        # Zips encore rangés serveur par serveur : dans la bibliothèque commune, liés là où ils sont actifs. En tâche de
        # fond : entre deux montages, chaque zip est copié (des Go de cartes), le panel répond pendant ce temps.
        migration = asyncio.get_running_loop().create_task(asyncio.to_thread(library.migrate, C.config.instances))
        migration.add_done_callback(lambda task: task.cancelled() or not task.exception() or log.error(
            "Rangement dans la bibliothèque de mods impossible", exc_info=task.exception()))
        app.state.library_migration = migration
        # Rétention du journal d'audit (P8) : les lignes trop vieilles partent au démarrage.
        # Un panneau qui tourne des mois ne doit pas garder un journal sans fin.
        try:
            partis = await asyncio.to_thread(audit.purge)
            if partis:
                log.info("Journal d'audit : %s lignes de plus de %s jours retirées", partis, audit.RETENTION_JOURS)
        except Exception:      # un ménage raté ne doit pas empêcher le panel de démarrer
            log.exception("Journal d'audit : ménage impossible")
        # Une archive par jour (P9), tenue par le panneau lui-même : rien à installer à côté.
        if start_watchers:
            app.state.backup_task = asyncio.get_running_loop().create_task(backup.boucle_quotidienne())
        await start_runtime()
        if appmode.layout():
            updater.mark_healthy_later()
        if start_watchers and updater.enabled():
            asyncio.get_running_loop().create_task(updater.check())
        if os.environ.get("BEAMMP_PANEL_OPEN") == "1":
            asyncio.get_running_loop().call_later(1.0, _open_browser)
        log.info("BeamMP Panel %s — instances : %s — base : %s", VERSION,
                 ", ".join(i.id for i in C.config.instances), C.config.db_path)
        try:
            yield
        finally:
            await stop_runtime()

    return Starlette(routes=routes, middleware=middleware, lifespan=lifespan,
                     exception_handlers={ApiError: api_error, HTTPException: http_error, Exception: server_error})
