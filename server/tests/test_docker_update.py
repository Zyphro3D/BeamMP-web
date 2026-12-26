"""Mise à jour depuis le panel en Docker (install.sh) : demande déposée pour l'hôte, avancement."""

from __future__ import annotations

import asyncio
import base64
import json
import re
import subprocess
import time
from pathlib import Path

import pytest

from beammp_panel import VERSION, updater

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def host_dir(tmp_path, monkeypatch):
    d = tmp_path / "update"
    d.mkdir()
    (d / "agent.json").write_text('{"agent": "systemd"}')
    monkeypatch.setattr(updater, "UPDATE_DIR", d)
    monkeypatch.setattr(updater, "PUBLIC_KEY_B64", "cle-de-test")
    yield d
    updater.STATE.update(phase="idle", manifest=None, error="")


def _available(version="9.9.9", docker=True):
    m = {"app": "beammp-panel", "version": version, "channel": "stable"}
    if docker:
        m["docker"] = {"name": f"beammp-panel-docker-{version}.zip", "size": 1, "sha256": "0" * 64}
    updater.STATE.update(phase="available", version=version, manifest=m)


def test_docker_mode_needs_the_host_agent(host_dir):
    assert updater.docker_mode() and updater.enabled()
    (host_dir / "agent.json").unlink()
    assert not updater.docker_mode() and not updater.enabled()


def test_install_only_drops_a_request(admin, host_dir):
    _available()
    r = admin.post("/api/panel/update/install")
    assert r.status_code == 200, r.text
    assert r.json()["restarting"] and r.json()["docker"]
    assert json.loads((host_dir / "request.json").read_text())["version"] == "9.9.9"
    state = admin.get("/api/panel/update").json()
    assert state["pending"] and state["enabled"]


def test_release_without_docker_package_is_refused(admin, host_dir):
    _available(docker=False)
    assert admin.post("/api/panel/update/install").status_code == 400
    assert not (host_dir / "request.json").exists()


def test_host_status_is_read_and_stale_status_ignored(host_dir):
    status = {"phase": "rolled_back", "message": "le panel ne répond pas", "version": "9.9.9",
              "updated_at": int(time.time()), "extra": "ignoré"}
    (host_dir / "status.json").write_text(json.dumps(status))
    st = updater.public_state()
    assert st["docker"] and st["host"]["phase"] == "rolled_back" and "extra" not in st["host"]
    (host_dir / "status.json").write_text(json.dumps(status | {"updated_at": 1}))
    assert updater.public_state()["host"] == {}
    (host_dir / "status.json").write_text("[1, 2]")
    assert updater.public_state()["host"] == {}


def test_periodic_check_finds_new_versions_and_keeps_a_known_one(host_dir, monkeypatch):
    """Un panel resté allumé voit la version sortie après son démarrage, et une coupure réseau ne l'efface pas."""
    results = iter(["current", "available", "error", "downloading"])
    seen = []

    async def fake_check():
        updater.STATE.update(phase=next(results))

    async def fake_sleep(_seconds):
        seen.append(updater.STATE["phase"])
        if len(seen) == 5:
            raise asyncio.CancelledError
    monkeypatch.setattr(updater, "check", fake_check)
    monkeypatch.setattr(updater.asyncio, "sleep", fake_sleep)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(updater.check_periodically())
    # 5e tour : installation en cours, aucune vérification (results serait épuisé).
    assert seen == ["current", "available", "available", "downloading", "downloading"]


def test_admin_cannot_request_update(client, host_dir):
    from beammp_panel.db import db
    from beammp_panel.security import hash_password
    from .conftest import login
    db().run("INSERT INTO users (username, password, role, created_at) VALUES ('modo', ?, 'admin', 'x')",
             [hash_password("motdepasse-modo")])
    login(client, "modo", "motdepasse-modo")
    _available()
    assert client.post("/api/panel/update/install").status_code == 403
    assert not (host_dir / "request.json").exists()


# ── install.sh ────────────────────────────────────────────────

def test_install_sh_embeds_the_release_public_key():
    text = (ROOT / "install.sh").read_text()
    pem = re.search(r"-----BEGIN PUBLIC KEY-----\n(\S+)\n-----END PUBLIC KEY-----", text).group(1)
    der = base64.b64decode(pem)
    raw = (ROOT / "build" / "update_public.b64").read_text().strip()
    assert der == bytes.fromhex("302a300506032b6570032100") + base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))


def test_install_sh_syntax():
    subprocess.run(["bash", "-n", str(ROOT / "install.sh")], check=True)


def test_install_sh_refuses_older_version_from_panel():
    """La garde anti-retour arrière d'install.sh, extraite et exécutée seule."""
    text = (ROOT / "install.sh").read_text()
    fn = re.search(r"^version_lt\(\) \{\n.*?^\}\n", text, re.M | re.S).group(0)
    def lt(a, b):
        return subprocess.run(["bash", "-c", fn + f'version_lt "{a}" "{b}"']).returncode == 0
    assert lt("3.2.1", "3.3.0") and lt("3.3.0-beta.1", "3.3.0") and lt(VERSION, "99.0.0")
    assert not lt("3.3.0", "3.2.1") and not lt("3.3.0", "3.3.0")
    # même ordre que updater.parse
    assert lt("3.3.0-beta.9", "3.3.0-beta.10") and lt("3.3.0-beta.1", "3.3.0-beta.2")
    assert not lt("3.3.0-beta.2", "3.3.0-beta.1")


def _sh_function(name: str) -> str:
    text = (ROOT / "install.sh").read_text()
    return re.search(rf"^{name}\(\) \{{[^\n]*\n.*?^\}}\n", text, re.M | re.S).group(0)


def _strict_bash(script: str, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run(["bash", "-c", "set -euo pipefail\n" + script], input=stdin,
                          capture_output=True, text=True)


def test_install_sh_reads_prerelease_request():
    """Demande du panel : une préversion (3.3.0-beta.2) est lue entière, le reste est ignoré."""
    fn = _sh_function("requested_version")
    def read(req):
        res = _strict_bash(fn + "requested_version", req)
        assert res.returncode == 0, res.stderr
        return res.stdout.strip()
    assert read('{"version": "3.3.0-beta.2", "requested_at": 1}') == "3.3.0-beta.2"
    assert read('{"version":"3.4.0"}') == "3.4.0"
    assert read('{"version": "3.4.0; rm -rf /"}') == ""
    assert read("") == ""


def test_install_sh_first_install_has_no_version(tmp_path):
    """Première installation : pas de code en place, et le script ne doit pas s'arrêter là
    (sed échoue sur le fichier absent ; avec set -e -o pipefail le script sortait sans message)."""
    fn = _sh_function("installed_version")
    res = _strict_bash(f'DIR="{tmp_path}"\n' + fn + 'v="$(installed_version)"\necho "ok:$v"')
    assert res.returncode == 0 and res.stdout.strip() == "ok:", res.stderr


def test_install_sh_keeps_its_version_variable():
    """/etc/os-release définit VERSION : le lire dans le script même remplaçait la version du panel
    (le panel était attendu en « 13 (trixie) » et l'installation échouait)."""
    text = (ROOT / "install.sh").read_text()
    assert not re.search(r"^\s*(\.|source)\s+/etc/os-release", text, re.M)


def test_install_sh_rollback_leaves_data_folders_out():
    """La sauvegarde du retour arrière ne prend que le code : un dossier de données monté par
    docker-compose.yml (mods de servers/, bibliotheque/…) y serait compressé à chaque mise à jour
    (des Go, une heure en 3.5.1) puis réécrit par-dessus les mods ajoutés entre-temps."""
    text = (ROOT / "install.sh").read_text()
    tar = re.search(r'tar -C "\$DIR" (.*?)-czf "\$DIR/\.rollback/code\.tgz"', text, re.S).group(1)
    excluded = set(re.findall(r"--exclude=\./([\w.-]+)", tar))
    mounted = set(re.findall(r"^\s+- \./([\w.-]+):", (ROOT / "docker-compose.yml").read_text(), re.M))
    assert mounted and mounted <= excluded, mounted - excluded


def test_install_sh_downloads_have_a_time_limit():
    """Un curl sans délai maximal laisse la mise à jour sur « Téléchargement » jusqu'à TimeoutStartSec."""
    text = (ROOT / "install.sh").read_text()
    calls = [l for l in text.splitlines() if re.search(r"\bcurl -fsSL\b", l)
             and not l.lstrip().startswith("#") and "get.docker.com" not in l]
    assert calls and all("--max-time" in l for l in calls), calls


def test_install_sh_keeps_acl_of_existing_shared_dirs():
    """« install -d » sur un dossier existant refait un chmod 755 : le masque ACL retombe à r-x et l'admin
    perd les droits d'écriture qu'il avait donnés sur servers/ et bibliotheque/ (vu en prod le 01/12/2026)."""
    text = (ROOT / "install.sh").read_text()
    calls = [l for l in text.splitlines() if re.search(r"\binstall -d\b", l) and not l.lstrip().startswith("#")]
    assert calls and all(re.search(r'\[ -d "[^"]+" \] \|\| install -d', l) for l in calls), calls


def test_install_sh_unzips_with_fresh_dates():
    """Les fichiers copiés doivent être datés de maintenant : BuildKit ne renvoie au build que les
    fichiers dont la taille ou la date change (VERSION de même longueur sinon resté l'ancien)."""
    text = (ROOT / "install.sh").read_text()
    assert re.search(r'^unzip -q -DD "\$TMP/panel\.zip"', text, re.M)


def test_install_sh_reads_owner_before_copying():
    """« cp -a src/. DIR/ » donne au dossier le propriétaire du dossier temporaire (root) : relu
    après la copie, le propriétaire d'une installation faite avec git était perdu."""
    text = (ROOT / "install.sh").read_text()
    copy = text.index('cp -a "$TMP/src/." "$DIR/"')
    assert text.index('owner="$(stat -c %u:%g "$DIR")"') < copy
    assert text.index('mode="$(stat -c %a "$DIR")"') < copy
    assert text.index('chmod "$mode" "$DIR"') > copy


# ── conteneur « jeu » (plusieurs serveurs) ────────────────────

def test_install_sh_env_set_replaces_or_appends(tmp_path):
    (tmp_path / ".env").write_text("A=1\nB=ancien\n")
    script = f'DIR="{tmp_path}"\n' + _sh_function("env_get") + _sh_function("env_set") + (
        'env_set B nouveau\nenv_set C "x=y"\necho "$(env_get B)|$(env_get C)|$(env_get ABSENT)"')
    res = _strict_bash(script)
    assert res.returncode == 0, res.stderr
    assert res.stdout.strip() == "nouveau|x=y|"
    assert (tmp_path / ".env").read_text() == "A=1\nB=nouveau\nC=x=y\n"


def _migratable(tmp_path, *, exec_start: str, uid: str = "1000", cfg: str | None = None, lang: str = "fr"):
    wd = tmp_path / "srv"
    wd.mkdir(exist_ok=True)
    (wd / "ServerConfig.toml").write_text("[General]\n")
    (tmp_path / ".env").write_text(f"BEAMMP_CONFIG_PATH={cfg or wd / 'ServerConfig.toml'}\n")
    fake = f'''
systemctl() {{
  case "$3" in
    LoadState) echo loaded ;; WorkingDirectory) echo "{wd}" ;; User) echo beammp ;;
    ExecStart) echo "{{ path={exec_start.split()[0]} ; argv[]={exec_start} ; ignore_errors=no ; start_time=[n/a] }}" ;;
  esac
}}
id() {{ echo {uid}; }}
'''
    # t : même règle que dans install.sh (français si LANGUE=fr, anglais sinon)
    langue = f'LANGUE={lang}\n' + 't() { if [ "$LANGUE" = fr ]; then printf "%s" "$1"; else printf "%s" "$2"; fi; }\n'
    script = f'DIR="{tmp_path}"\n' + langue + fake + _sh_function("env_get") + _sh_function("migratable") + (
        'if out="$(migratable beammp.service)"; then echo "OUI:$out"; else echo "NON:$out"; fi')
    res = _strict_bash(script)
    assert res.returncode == 0, res.stderr
    return res.stdout.strip(), wd


def test_install_sh_migrates_only_a_plain_server_unit(tmp_path):
    """Migration vers le conteneur « jeu » : seulement un service simple, sous l'uid 1000, lu par le panel."""
    wd = tmp_path / "srv"
    out, _ = _migratable(tmp_path, exec_start=f"{wd}/BeamMP-Server")
    assert out == f"OUI:{wd}"
    out, _ = _migratable(tmp_path, exec_start=f"{wd}/BeamMP-Server --config autre.toml")
    assert out.startswith("NON:") and "sans option" in out
    out, _ = _migratable(tmp_path, exec_start="/ailleurs/BeamMP-Server")
    assert out.startswith("NON:")
    out, _ = _migratable(tmp_path, exec_start=f"{wd}/BeamMP-Server", uid="0")
    assert out.startswith("NON:") and "uid 1000" in out
    out, _ = _migratable(tmp_path, exec_start=f"{wd}/BeamMP-Server", cfg="/autre/ServerConfig.toml")
    assert out.startswith("NON:") and "le panel lit" in out
    # les raisons existent aussi en anglais
    out, _ = _migratable(tmp_path, exec_start=f"{wd}/BeamMP-Server", uid="0", lang="en")
    assert out.startswith("NON:") and "not as uid 1000" in out


def test_compose_jeu_service_is_unprivileged():
    """Le conteneur « jeu » : sans privilège, uid 1000, sans docker.sock, activé par profil seulement."""
    text = (ROOT / "docker-compose.yml").read_text()
    block = re.search(r"^  jeu:\n(.*?)(?=^  \S|\Z)", text, re.M | re.S).group(1)
    for needed in ('profiles: ["jeu"]', 'user: "1000:1000"', "cap_drop: [ALL]",
                   "no-new-privileges:true", "network_mode: host", "beammp_panel.runner"):
        assert needed in block, needed
    code = re.sub(r"(?m)#.*$", "", text)
    assert "docker.sock" not in code and "env_file" not in block and "privileged" not in block


def test_compose_understood_by_podman():
    """Mesuré sous Podman 5.4 : « entrypoint: [] » ignoré, liste CMD redécoupée à chaque espace."""
    text = (ROOT / "docker-compose.yml").read_text()
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    assert "entrypoint: []" not in code
    assert '["CMD",' not in code
    assert code.count("restart: ${CONTAINER_RESTART:-unless-stopped}") == 2


def test_install_sh_uses_only_the_chosen_engine():
    """Aucun appel à docker écrit en dur hors de son installation et du choix du moteur."""
    text = (ROOT / "install.sh").read_text()
    assert "$(docker network" not in text
    assert "pkg_install podman-compose" not in text
