"""Écran « Journaux » (P5) : téléchargement du journal de jeu, journal du panneau en mémoire."""

from __future__ import annotations

import logging

from beammp_panel import panellog


def test_telechargement_reserve_aux_admins(client):
    assert client.get("/api/i/default/logs/download").status_code == 401


def test_telechargement_sert_le_fichier_entier(admin, env):
    (env / "logs" / "Server.log").write_text("ligne 1\nligne 2\nligne 3\n")
    r = admin.get("/api/i/default/logs/download")
    assert r.status_code == 200, r.text
    assert r.text == "ligne 1\nligne 2\nligne 3\n"
    # Pièce jointe nommée par l'identifiant du serveur : rien du chemin du disque ne sort.
    disposition = r.headers["content-disposition"]
    assert "attachment" in disposition and "default-Server.log" in disposition
    assert str(env) not in disposition


def test_telechargement_d_un_serveur_inconnu(admin):
    assert admin.get("/api/i/inexistant/logs/download").status_code == 404


def test_journal_du_panneau_est_reserve_au_super_admin(admin, client):
    # `admin` est le super-admin de l'essai : lui a le droit.
    assert admin.get("/api/admin/panel-logs").status_code == 200
    assert client.post("/api/auth/logout").status_code in (200, 204)
    assert client.get("/api/admin/panel-logs").status_code == 401


def test_journal_du_panneau_garde_les_derniers_messages(admin):
    logging.getLogger("beammp_panel.essai").warning("message d'essai %s", 42)
    lignes = admin.get("/api/admin/panel-logs").json()["lines"]
    dernier = lignes[-1]
    assert dernier["message"] == "message d'essai 42"
    assert dernier["level"] == "WARNING"
    assert dernier["logger"] == "beammp_panel.essai"
    assert dernier["time"]


def test_le_journal_du_panneau_ne_grandit_pas_sans_fin():
    panellog.install()  # idempotent : le greffon est posé par create_app, pas par ce test
    panellog.reset()
    for n in range(panellog.MAX + 50):
        logging.getLogger("beammp_panel.essai").warning("ligne %s", n)
    gardees = panellog.lines(panellog.MAX)
    assert len(gardees) == panellog.MAX
    assert gardees[-1]["message"].endswith(str(panellog.MAX + 49))


def test_les_requetes_sortantes_ne_sont_pas_journalisees(admin):
    """httpx au niveau INFO écrit l'adresse entière de chaque requête, donc le webhook Discord (29/12/2026)."""
    assert not logging.getLogger("httpx").isEnabledFor(logging.INFO)
