"""Langue des messages du serveur : catalogue complet, réponses en anglais, notifications Discord."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

import beammp_panel
from beammp_panel import discord
from beammp_panel.install_vars import lister
from beammp_panel.langue import DISCORD, MESSAGES, en_anglais

from .conftest import login
from .test_discord import inst, run, sent  # noqa: F401  (fixture)

SOURCES = Path(beammp_panel.__file__).parent
# Outils en ligne de commande et catalogue lui-même : rien n'y passe par l'interface.
HORS_INTERFACE = {"langue.py", "importer.py", "__main__.py", "db.py", "analyzer.py"}
FRANCAIS = re.compile(r"[àâçéèêëîïôùûœ«»]|\b(le|la|les|un|une|des|du|ne|pas|est|dans|pour|avec|sans|aucune?|"
                      r"joueurs?|serveur|fichier|inconnue?|impossible|introuvable|invalides?|attendue?|refusée?)\b", re.I)


def gabarits(noeud: ast.AST) -> list[str]:
    if isinstance(noeud, ast.Constant) and isinstance(noeud.value, str):
        return [noeud.value]
    if isinstance(noeud, ast.JoinedStr):
        return ["".join(str(v.value) if isinstance(v, ast.Constant) else "{}" for v in noeud.values)]
    if isinstance(noeud, ast.IfExp):
        return gabarits(noeud.body) + gabarits(noeud.orelse)
    if isinstance(noeud, ast.BoolOp):
        return [g for v in noeud.values for g in gabarits(v)]
    return []


def messages_du_code() -> dict[str, str]:
    trouves: dict[str, str] = {}
    for fichier in SOURCES.glob("*.py"):
        if fichier.name in HORS_INTERFACE:
            continue
        for n in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
            textes: list[str] = []
            if isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call):
                if getattr(n.exc.func, "id", "") == "SystemExit":
                    continue
                textes = [g for a in n.exc.args for g in gabarits(a)]
            elif isinstance(n, ast.Return) and isinstance(n.value, ast.Tuple):
                textes = [g for a in n.value.elts for g in gabarits(a)]
            elif isinstance(n, ast.Dict):
                textes = [g for k, v in zip(n.keys, n.values)
                          if isinstance(k, ast.Constant) and k.value in ("error", "raison", "reason", "refusal")
                          for g in gabarits(v)]
                cles = {k.value for k in n.keys if isinstance(k, ast.Constant)}
                if {"severity", "description"} <= cles:
                    textes += [g for k, v in zip(n.keys, n.values) if k.value == "description" for g in gabarits(v)]
            trouves |= {t: f"{fichier.name}:{n.lineno}" for t in textes if FRANCAIS.search(t)}
    return trouves


def test_tout_message_du_code_a_sa_traduction():
    messages = messages_du_code()
    assert len(messages) > 100, "le balayage ne trouve plus les messages"
    manquants = {ou: t for t, ou in messages.items() if en_anglais(t.replace("{}", "7")) == t.replace("{}", "7")}
    assert not manquants


@pytest.mark.parametrize("catalogue", [MESSAGES, DISCORD])
def test_variables_et_langue_des_traductions(catalogue):
    for fr, en in catalogue.items():
        assert re.findall(r"\{\w*\}", fr) == re.findall(r"\{\w*\}", en), fr
        assert not re.search(r"[àâçéèêëîôùûœ«»]", en), en


def test_libelles_installation_traduits(client):
    for v in lister():
        assert en_anglais(v["aide"]) != v["aide"], v["aide"]


def test_erreur_dans_la_langue_demandee(client):
    corps = {"username": "boss", "password": "faux-mot-de-passe"}
    dire = lambda langue: client.post("/api/auth/login", json=corps,  # noqa: E731
                                      headers={"Accept-Language": langue} if langue else {}).json()["error"]
    fr = dire("")
    assert FRANCAIS.search(fr) and dire("fr") == fr
    assert dire("en") == dire("de") == MESSAGES[fr]


def test_installation_en_anglais_par_l_api(client):
    login(client)
    lire = lambda langue: client.get("/api/admin/install", headers={"Accept-Language": langue}).text  # noqa: E731
    assert "Port the panel listens on" in lire("en") and "Port d'écoute du panneau" in lire("fr")


def test_discord_francais_par_defaut_puis_anglais(client, sent):  # noqa: F811
    login(client)
    url = f"/api/i/{inst().id}/discord"
    avant = client.get(url).json()
    assert avant["lang"] == "fr" and avant["defaults"]["player_join"]["texts"]["en"].endswith("joined the server")
    r = client.put(url, json={"webhooks": avant["webhooks"], "templates": avant["templates"], "lang": "en"})
    assert r.status_code == 200 and r.json()["lang"] == "en"
    refus = client.put(url, json={"webhooks": avant["webhooks"], "templates": avant["templates"], "lang": "xx"})
    assert refus.status_code == 400
    # Un ancien onglet qui n'envoie pas la langue ne l'efface pas.
    assert client.put(url, json={"webhooks": avant["webhooks"], "templates": avant["templates"]}).json()["lang"] == "en"

    i = inst()
    for rang in ("🥚 première connexion !", "7e connexion", "🥉 Niveau Bronze 12/50", "🥇 Niveau Or avec 120/500 connexions"):
        run(discord.notify_player_join(i, "Kiwi", rang, 4))
    run(discord.notify_player_leave(i, "Kiwi", 30, 0))
    run(discord.notify_restart(i, "boss"))
    run(discord.notify_update(i, None, "3.9.0"))
    run(discord.notify_crash_loop(i, 3, 10, 139))
    run(discord.notify_mod_upload(i, "Drift", "vehicle", 5_000_000, True))
    run(discord.notify_map_change(i, {"name": "Black Hills"}, "Utah"))
    run(discord.notify_preset(i, "Course", "Utah", 2, True))
    for rang in (1, 3):
        plantage = discord.CrashNotice(i)
        run(plantage.crashed(139))
        run(plantage.recovered(plantage.at + 12, rang, 10))
    assert len(sent) == 15
    for envoi in sent:
        texte = f"{envoi['embed'].get('title', '')}\n{envoi['embed'].get('description', '')}"
        assert not FRANCAIS.search(texte), texte
    assert sent[0]["embed"]["description"] == "🟢 **Kiwi** joined the server\n-# 🥚 first connection! · 4 players online"
