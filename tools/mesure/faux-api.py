"""Sert le `dist/` du panneau avec une fausse API (données fictives) pour mesurer la mise en page.
Aucune donnée réelle : charte §8. Rien ne touche la prod."""
import time
import json, sys, random
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial

random.seed(7)
NOMS = ["Zyphro Balade", "Serveur d'essai", "Circuit du soir"]
JOUEURS = [f"Pilote{n:02d}" for n in range(1, 15)]

def mod(i, type_, active=True, officiel=False):
    """Un mod fictif. `active` et `officiel` varient exprès : sans cela, les variantes
    « inactif », « officiel » et « à activer » des cartes ne sont jamais rendues, et les
    filtres Tous/Actifs/Inactifs ne sont pas éprouvés (leçon du lot 4)."""
    return {"id": i, "name": f"{'Carte' if type_=='map' else 'Véhicule' if type_=='vehicle' else 'Mod'} fictif {i}",
            "type": type_, "active": active, "image": f"essai{i}.jpg", "description": "Description d'essai, texte court.",
            "map_id": f"/levels/essai{i}/info.json" if type_ == "map" else None,
            "is_official": officiel,
            "size": 1024 * 1024 * (i % 40 + 3), "filename": f"essai{i}.zip"}

# Cartes : une active, une inactive (bouton « Activer »), une officielle (pas de suppression).
MODS = ([mod(1, "map"), mod(22, "map", active=False), mod(23, "map", active=False, officiel=True)]
        + [mod(i, "vehicle", active=i % 3 != 0) for i in range(2, 14)]
        + [mod(i, "mod", active=i % 4 != 0) for i in range(14, 22)])
CATALOGUE = [{"name": f"paquet-essai-{i}.zip", "type": "map" if i % 3 == 0 else "mod",
              "active": i % 4 == 0, "size": 1024 * 1024 * (i * 7 % 90 + 5), "image": f"essai{i}.jpg"} for i in range(1, 25)]

def statut(nom):
    return {"online": True, "serverName": nom, "playerCount": 9, "maxPlayers": 14,
            "players": JOUEURS[:9], "map": "/levels/essai1/info.json", "mapName": "Carte fictive 1",
            "uptimeMs": 5_400_000, "version": "3.9.4", "location": "FR"}

class H(SimpleHTTPRequestHandler):
    def _json(self, obj):
        corps = json.dumps(obj).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corps))); self.end_headers(); self.wfile.write(corps)

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/api/instances":
            return self._json([{"id": "default", "name": NOMS[0]}, {"id": "essai", "name": NOMS[1]}])
        if p == "/api/overview":
            # Deux serveurs dont un en peine : l'écran doit se mesurer avec un bandeau d'alerte,
            # c'est le cas qui met la mise en page à l'épreuve.
            srv = [
                {"id": "essai", "name": NOMS[1], "canRestart": True, "online": False,
                 "playerCount": 0, "maxPlayers": 14, "players": [], "mapName": "Carte fictive 2",
                 "uptimeMs": 0, "activeMods": 3,
                 "alerts": [{"type": "boucle", "message": "3 redémarrages en 10 minutes",
                             "hint": "Le serveur redémarre en boucle : ouvrir le journal",
                             "firstSeen": 0, "lastSeen": 0}]},
                {"id": "default", "name": NOMS[0], "canRestart": True, "online": True,
                 "playerCount": 9, "maxPlayers": 14, "players": JOUEURS, "mapName": "Carte fictive 1",
                 "uptimeMs": 7_200_000, "activeMods": 8, "alerts": []},
            ]
            return self._json({"servers": srv,
                               "totals": {"servers": 2, "online": 1, "players": 9, "alerts": 1}})
        if p == "/api/info":
            return self._json({"serverDescription": "Serveur d'essai du panneau, données fictives pour la mesure.",
                               "discordUrl": "https://example.invalid/discord", "kofiUrl": "https://example.invalid/kofi"})
        if p.startswith("/api/i/") and p.endswith("/status"):
            return self._json(statut(NOMS[0] if "/default/" in p else NOMS[1]))
        if p.endswith("/mods/active"):
            return self._json(MODS)
        if p.endswith("/catalog"):
            return self._json(CATALOGUE)
        if p.endswith("/stream"):
            self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
            try: self.wfile.write(b"data: " + json.dumps(statut(NOMS[0])).encode() + b"\n\n"); self.wfile.flush()
            except Exception: pass
            return
        if p.startswith("/images/"):
            # vignette fictive : un SVG gris uni, juste pour que la mise en page soit mesurée pleine
            n = abs(hash(p)) % 40 + 20
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360">'
                   f'<rect width="640" height="360" fill="rgb({n},{n},{n+6})"/>'
                   f'<text x="320" y="190" fill="rgb({n+60},{n+60},{n+66})" font-size="28" '
                   f'text-anchor="middle" font-family="sans-serif">image d\'essai</text></svg>').encode()
            self.send_response(200); self.send_header("Content-Type", "image/svg+xml")
            self.send_header("Content-Length", str(len(svg))); self.end_headers(); self.wfile.write(svg); return
        if p.endswith("/config"):
            return self._json({"Name": "Zyphro Balade ^4France^7", "Description": "Balade libre, données fictives.",
                               "MaxPlayers": "14", "MaxCars": "2", "Private": "false",
                               "Tags": "freeroam,france,balade", "LogChat": "true", "Debug": "false",
                               "AuthKeySet": "true", "Port": "30814", "Map": "/levels/france/info.json"})
        if p == "/api/admin/backups":
            return self._json({"kept": 14, "items": [
                {"name": f"panel-2026121{n}-030000-000.zip", "size": 40_000_000 + n * 1_500_000,
                 "at": f"2026-12-1{n}T03:00:00+00:00"} for n in range(9, 1, -1)]})
        if p == "/api/admin/audit":
            actions = ["compte_cree", "role_change", "serveur_redemarre", "reglages_serveur",
                       "mod_supprime", "bibliotheque_zip_range", "note_joueur"]
            return self._json({"retentionDays": 180, "lines": [
                {"id": n, "at": f"2026-12-1{n % 10}T0{n % 9}:12:00.000Z", "username": ["essai", "copilote"][n % 2],
                 "action": actions[n % len(actions)], "target": f"cible-{n}", "instance_id": "default",
                 "ip": "198.51.100." + str(n % 250),
                 "details": '{"AuthKey": "défini", "cles": "Name, MaxPlayers"}' if n % 3 == 0 else "{}"}
                for n in range(1, 31)]})
        if p == "/api/admin/panel-logs":
            return self._json({"lines": [
                {"time": f"2026-12-16T05:0{n}:00+00:00", "level": lv, "logger": "beammp_panel.essai",
                 "message": f"Message d'essai du panneau {n}"}
                for n, lv in enumerate(["INFO", "WARNING", "ERROR", "INFO", "INFO"], 1)]})
        if p.endswith("/logs"):
            modeles = ["[INFO] Ligne de journal d'essai {n}",
                       "[ERROR] Erreur d'essai {n}",
                       "[INFO] Player Pilote0{n} Connected",
                       "[INFO] Player Pilote0{n} Disconnected",
                       "[INFO] Loaded resource paquet-essai-{n}.zip"]
            return self._json({"lines": [f"[{(n % 23):02d}:12:0{n % 10}] " + modeles[n % 5].format(n=n)
                                         for n in range(1, 61)]})
        if p.endswith("/update/check") or p.endswith("/server/update"):
            return self._json({"enabled": True, "currentVersion": "3.9.4", "latestVersion": "3.9.4",
                               "updateAvailable": False, "releaseUrl": None, "channel": "stable",
                               "pinnedVersion": None, "versions": [{"version": "3.9.4", "prerelease": False}]})
        if p.endswith("/discord"):
            return self._json({"webhooks": {"url": "", "players": "", "mods": "", "restart": ""},
                               "envFallback": {"url": False, "players": False, "mods": False, "restart": False},
                               "templates": {}, "defaults": {}})
        if p.endswith("/plugins"):
            return self._json([])
        if p == "/api/auth/me":
            return self._json({"id": 1, "username": "essai", "role": "superadmin"})
        if p.endswith("/mods"):
            return self._json(MODS)
        if p.endswith("/alerts"):
            return self._json([])
        if p.endswith("/activity"):
            return self._json([{"id": n, "type": t, "timestamp": "2026-12-16T05:00:00Z", "params": {},
                                "message": f"Évènement d'essai {n}"}
                               for n, t in enumerate(["player_join", "mod_upload", "server_restart",
                                                      "player_leave", "server_update"], 1)])
        if p.endswith("/earth"):
            return self._json({"installed": False, "active": False})
        if p.endswith("/console/chat"):
            # Des messages de longueurs très différentes, dont un très long : c'est ce qui
            # fait déborder une console, pas trois mots.
            textes = ["salut", "quelqu'un pour une balade ?", "je suis au péage",
                      "attention au camion dans le virage, il est à l'arrêt depuis cinq minutes "
                      "et on ne le voit qu'au dernier moment en arrivant de la nationale",
                      "ok j'arrive", "bien joué !"]
            return self._json({"dernier": len(textes), "messages": [
                {"n": n, "id": 1 + n % 3, "nom": f"Pilote{1 + n % 3:02d}", "texte": t,
                 "horodatage": 1_797_000_000 + n * 40}
                for n, t in enumerate(textes, 1)]})
        if p.endswith("/console"):
            joueurs = [{"id": n, "nom": f"Pilote{n:02d}",
                        "identifiants": {"beammp": f"99{n:02d}"},
                        "invite": n % 4 == 0, "vehicules": n % 3}
                       for n in range(1, 8)]
            return self._json({
                "installe": True, "version_installee": "1.0.0", "version_livree": "1.0.0",
                "etat": {"horodatage": int(time.time()), "frais": True, "version": "1.0.0",
                         "version_serveur": "3.9.4", "marche_depuis_s": 4210, "dernier_seq": 12,
                         "nombre": len(joueurs), "blocages_charges": 2, "blocages_erreur": None},
                "joueurs": joueurs,
                "cles_identifiants": ["beammp", "discord", "nom"],
                "blocages": [
                    {"id": 1, "cle": "beammp", "valeur": "9981", "nom": "Gêneur",
                     "raison": "insultes répétées dans le chat du serveur", "jusqu_a": None,
                     "cree_le": "2026-12-10T21:14:00Z", "cree_par": "boss"},
                    {"id": 2, "cle": "nom", "valeur": "Casseur", "nom": "", "raison": "",
                     "jusqu_a": "2027-01-01T00:00:00Z", "cree_le": "2026-12-14T18:02:00Z",
                     "cree_par": "boss"},
                ],
            })
        if p == "/api/library":
            # 24 zips de poids très différents, dont des inutilisés : de quoi mesurer tri,
            # ménage en lot et totaux.
            noms = [f"paquet-essai-{n}.zip" for n in range(1, 25)]
            return self._json({"enabled": True, "items": [
                {"filename": fn, "size": (n * 37 % 23 + 1) * 90_000_000,
                 "name": f"Contenu fictif {n}", "type": ["map", "mod", "vehicle"][n % 3],
                 "image": None, "metadata": None,
                 "servers": ([] if n % 3 == 0 else
                             [{"id": "default", "name": NOMS[0], "active": n % 2 == 0}]),
                 "archived": ["ancien-serveur"] if n % 7 == 0 else []}
                for n, fn in enumerate(noms, 1)]})
        if p == "/api/library/archived":
            return self._json({"items": [{"filename": f"range-{n}.zip", "size": n * 120_000_000}
                                         for n in range(1, 4)]})
        if p.endswith("/presets"):
            return self._json([])
        if p == "/api/admin/players":
            # Mêmes champs que la vraie route (lignes de known_players) : avec l'ancienne forme,
            # l'écran Joueurs tombait sur un nom absent.
            return self._json([{"id": i + 1, "instance_id": "default", "beammp_username": n,
                                "connection_count": 40 - i * 3, "first_seen": "2026-05-02T18:30:00",
                                "last_seen": "2026-12-16T04:00:00", "total_seconds": 54_000 - i * 1200}
                               for i, n in enumerate(JOUEURS)])
        if "/players/" in p:
            nom = p.rsplit("/", 1)[-1]
            return self._json({
                "player": {"id": 1, "instance_id": "default", "beammp_username": nom,
                           "connection_count": 42, "first_seen": "2026-05-02T18:30:00",
                           "last_seen": "2026-12-16T04:10:00", "total_seconds": 54_000},
                "sessions": [{"joined_at": f"2026-12-1{n % 10}T20:0{n % 6}:00",
                              "left_at": f"2026-12-1{n % 10}T21:0{n % 6}:00", "seconds": 3600 - n * 37}
                             for n in range(1, 13)],
                "online": True, "note": "Note d'essai sur ce joueur.", "watched": True,
                "noteUpdatedAt": "2026-12-15T10:00:00", "noteUpdatedBy": "essai"})
        if p == "/api/servers":
            return self._json({"servers": [
                {"id": "default", "name": "Serveur principal", "port": 30814, "running": True, "players": 7},
                {"id": "soiree-drift", "name": "Soirée drift", "port": 30815, "running": False, "players": 0}],
                "nextPort": 30816, "canAdd": True, "mode": "runner"})
        if p == "/api/admin/install":
            return self._json(self._install())
        if p == "/api/admin/users":
            return self._json([{"id": 1, "username": "essai", "role": "superadmin"},
                               {"id": 2, "username": "second", "role": "admin"}])
        if p == "/api/library":
            return self._json({"enabled": True, "items": []})
        if p == "/api/panel/update":
            return self._json({"enabled": True, "phase": "current", "current": "3.5.2",
                               "version": None, "notes": {}})
        if p.startswith("/api/"):
            return self._json({})
        if p != "/" and "." not in p.rsplit("/", 1)[-1]:
            self.path = "/index.html"          # SPA
        return super().do_GET()

    # Le bouchon accepte les écritures sans rien écrire : il répond ce que l'appelant attend,
    # pour qu'on puisse voir le chemin « enregistré » (notification) comme le chemin d'erreur.
    def do_POST(self): self._ecriture()
    def do_PUT(self): self._ecriture()
    def do_PATCH(self): self._ecriture()
    def do_DELETE(self): self._ecriture()

    # Les cinq réglages modifiables depuis l'écran (reglages_panneau.py) ont leurs champs ;
    # les autres restent en lecture, comme dans le vrai panneau.
    MODIFIABLES = {"SERVER_DESCRIPTION": ("panneau", "Phrase de la page publique", "Serveur entre amis", "texte", "base", False),
                   "KOFI_URL": ("panneau", "Lien Ko-fi", "", "texte", "environnement", False),
                   "ALLOWED_ORIGIN": ("panneau", "Origine autorisée", "https://panel.exemple.fr", "texte", "base", True),
                   "TRUST_PROXY": ("panneau", "Proxy de confiance", "127.0.0.1", "texte", "environnement", True),
                   "COOKIE_SECURE": ("panneau", "Cookie réservé au HTTPS", "true", "booleen", "base", False)}

    def _install(self):
        groupes = {"PORT": ("panneau", "Port d'écoute du panneau", "3000"),
                   "HOST": ("panneau", "Adresse d'écoute", "0.0.0.0"),
                   "JWT_SECRET": ("panneau", "Secret qui signe les sessions", None),
                   "DATA_DIR": ("fichiers", "Dossier des données", "/opt/panel/data"),
                   "BEAMMP_LIBRARY_PATH": ("fichiers", "Bibliothèque commune", "/opt/panel/library"),
                   "BEAMMP_SERVER_PORT": ("serveur", "Port du serveur de jeu", "30814"),
                   "BEAMMP_LOG_PATH": ("serveur", "Journal du serveur", "/opt/serveur/Server.log"),
                   "BEAMMP_AGENT_TOKEN": ("agent", "Jeton de l'agent", None),
                   "BEAMMP_AGENT_URL": ("agent", "Adresse de l'agent", "http://127.0.0.1:8101"),
                   "DISCORD_WEBHOOK_URL": ("discord", "Webhook général", None),
                   "DISCORD_NOTIFY_JOIN": ("discord", "Annoncer les arrivées", "true")}
        lignes = [{"cle": c, "groupe": g, "aide": a, "secret": v is None, "defini": True, "valeur": v or ""}
                  for c, (g, a, v) in groupes.items()]
        lignes += [{"cle": c, "groupe": g, "aide": a, "secret": False, "defini": bool(v), "valeur": v,
                    "modifiable": True, "genre": genre, "source": source, "redemarrage": redemarrage}
                   for c, (g, a, v, genre, source, redemarrage) in self.MODIFIABLES.items()]
        return {"variables": lignes}

    def _ecriture(self):
        longueur = int(self.headers.get("Content-Length") or 0)
        if longueur:
            self.rfile.read(longueur)
        chemin = self.path.split("?", 1)[0]
        if chemin == "/api/admin/install":
            # Le vrai panneau renvoie la liste à jour et dit s'il faut redémarrer.
            return self._json({**self._install(), "redemarrage": False})
        self._json({"ok": True})

    def log_message(self, *a): pass

if __name__ == "__main__":
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8099
    ThreadingHTTPServer(("127.0.0.1", port), partial(H, directory=sys.argv[1])).serve_forever()
