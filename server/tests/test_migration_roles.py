"""Retrait du rôle moderator (3.6) sur une base créée avant, avec ses données.

Le schéma n'est appliqué qu'à la création des tables : une base existante garde l'ancienne
contrainte CHECK. Ce test part donc d'une vraie base de l'ancienne forme.
"""

from __future__ import annotations

import sqlite3

from beammp_panel.db import Database

ANCIEN = """
CREATE TABLE users (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  username    TEXT UNIQUE NOT NULL,
  password    TEXT NOT NULL,
  role        TEXT NOT NULL DEFAULT 'moderator'
              CHECK (role IN ('superadmin', 'admin', 'moderator')),
  created_at  TEXT NOT NULL,
  token_version INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE account_requests (
  id               INTEGER PRIMARY KEY AUTOINCREMENT,
  beammp_username  TEXT NOT NULL,
  requested_at     TEXT NOT NULL,
  status           TEXT NOT NULL,
  reviewed_by      INTEGER REFERENCES users(id) ON DELETE SET NULL,
  reviewed_at      TEXT
);
INSERT INTO users (id, username, password, role, created_at, token_version)
  VALUES (1, 'boss', 'h1', 'superadmin', 'x', 3),
         (2, 'chef', 'h2', 'admin', 'x', 0),
         (7, 'modo', 'h3', 'moderator', 'x', 1);
INSERT INTO account_requests (id, beammp_username, requested_at, status, reviewed_by)
  VALUES (1, 'Pilote', 'x', 'approved', 7);
"""


def _ouvrir(chemin):
    brut = sqlite3.connect(chemin)
    brut.executescript(ANCIEN)
    brut.commit()
    brut.close()
    base = Database(chemin)
    base.migrate()
    return base


def test_moderator_devient_admin_sans_rien_perdre(tmp_path, caplog):
    base = _ouvrir(tmp_path / "panel.db")
    roles = {r["username"]: r["role"] for r in base.all("SELECT username, role FROM users")}
    assert roles == {"boss": "superadmin", "chef": "admin", "modo": "admin"}
    # Les identifiants, les versions de jeton et les liens doivent survivre à la reconstruction.
    modo = base.one("SELECT * FROM users WHERE username = 'modo'")
    assert modo["id"] == 7 and modo["password"] == "h3" and modo["token_version"] == 1
    assert base.one("SELECT token_version FROM users WHERE username = 'boss'")["token_version"] == 3
    assert base.one("SELECT reviewed_by FROM account_requests WHERE id = 1")["reviewed_by"] == 7
    assert base.all("PRAGMA foreign_key_check") == []
    # Le gain de droits ne se fait pas en silence.
    assert any("modo" in m for m in caplog.messages), caplog.messages
    base.close()


def test_le_role_moderator_est_desormais_refuse(tmp_path):
    base = _ouvrir(tmp_path / "panel.db")
    try:
        base.run("INSERT INTO users (username, password, role, created_at) VALUES ('x', 'h', 'moderator', 'x')")
        raise AssertionError("la contrainte aurait dû refuser le rôle moderator")
    except sqlite3.IntegrityError:
        pass
    # Le défaut n'est plus moderator non plus.
    base.run("INSERT INTO users (username, password, created_at) VALUES ('y', 'h', 'x')")
    assert base.one("SELECT role FROM users WHERE username = 'y'")["role"] == "admin"
    base.close()


def test_migration_rejouee_ne_change_rien(tmp_path):
    chemin = tmp_path / "panel.db"
    base = _ouvrir(chemin)
    avant = base.all("SELECT id, username, role, token_version FROM users ORDER BY id")
    base.migrate()
    base.migrate()
    assert base.all("SELECT id, username, role, token_version FROM users ORDER BY id") == avant
    base.close()
