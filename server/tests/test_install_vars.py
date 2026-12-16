"""Les réglages d'installation s'affichent, mais aucun secret n'en sort."""

import os

from beammp_panel import install_vars


def test_un_secret_ne_sort_jamais_en_clair(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "vraiment-secret")
    monkeypatch.setenv("BEAMMP_AGENT_TOKEN", "jeton-de-lagent")
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/123/abc")
    lignes = {l["cle"]: l for l in install_vars.lister()}

    for cle in ("JWT_SECRET", "BEAMMP_AGENT_TOKEN", "DISCORD_WEBHOOK_URL"):
        assert lignes[cle]["secret"] is True
        assert lignes[cle]["defini"] is True
        assert lignes[cle]["valeur"] == ""          # ni la valeur, ni un extrait

    rendu = str(lignes)
    for valeur in ("vraiment-secret", "jeton-de-lagent", "abc"):
        assert valeur not in rendu


def test_une_valeur_ordinaire_est_montree(monkeypatch):
    monkeypatch.setenv("BEAMMP_SERVER_PORT", "30814")
    lignes = {l["cle"]: l for l in install_vars.lister()}
    assert lignes["BEAMMP_SERVER_PORT"]["valeur"] == "30814"
    assert lignes["BEAMMP_SERVER_PORT"]["secret"] is False


def test_une_variable_absente_est_dite_non_definie(monkeypatch):
    monkeypatch.delenv("KOFI_URL", raising=False)
    lignes = {l["cle"]: l for l in install_vars.lister()}
    assert lignes["KOFI_URL"]["defini"] is False
    assert lignes["KOFI_URL"]["valeur"] == ""


def test_toutes_les_cles_secretes_sont_reperees():
    # Un nom qui ressemble à un secret doit être attrapé par la règle, pas par une liste à la main.
    for cle in ("JWT_SECRET", "BEAMMP_AGENT_TOKEN", "BEAMMP_RUNNER_TOKEN",
                "DISCORD_WEBHOOK_MODS", "AUTHKEY", "API_KEY", "DB_PASSWORD"):
        assert install_vars.est_secret(cle), cle
    for cle in ("PORT", "HOST", "DATA_DIR", "INSTANCE_NAME", "DISCORD_NOTIFY_JOIN"):
        assert not install_vars.est_secret(cle), cle
