"""Guards for the automated backup script and its monitoring extensions.

The first tests only read the script's text. The last ones run it for real, with a
stub `docker` on PATH: a call to a function defined further down passes every text
check and still stops the script halfway.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKUP_SCRIPT = REPO_ROOT / "scripts" / "backup.sh"
ENV_EXAMPLE = REPO_ROOT / ".env.example"
DEPLOYMENT_DOC = REPO_ROOT / "docs" / "deployment.md"


def _script_text() -> str:
    return BACKUP_SCRIPT.read_text(encoding="utf-8")


def _env_example_vars() -> set[str]:
    text = ENV_EXAMPLE.read_text(encoding="utf-8")
    return {match.group(1) for match in re.finditer(r"^([A-Z_][A-Z0-9_]*)=", text, re.MULTILINE)}


def test_the_script_exists_and_is_executable():
    assert BACKUP_SCRIPT.exists()
    assert BACKUP_SCRIPT.stat().st_mode & 0o111, "backup.sh must be executable (chmod +x)"


def test_the_script_uses_strict_mode():
    content = _script_text()
    assert content.startswith("#!/usr/bin/env bash\n")
    assert "set -euo pipefail" in content


def test_every_backup_var_the_script_reads_is_declared_in_env_example():
    content = _script_text()
    referenced = {match.group(1) for match in re.finditer(r"\$\{?(BACKUP_[A-Z0-9_]*)(?::-[^}]*)?\}?", content)}
    declared = _env_example_vars()
    missing = referenced - declared
    assert not missing, f"scripts/backup.sh reads {missing} but .env.example never declares them"


def test_every_backup_var_in_env_example_is_referenced_by_the_script():
    content = _script_text()
    declared = {var for var in _env_example_vars() if var.startswith("BACKUP_")}
    referenced = {match.group(1) for match in re.finditer(r"\$\{?(BACKUP_[A-Z0-9_]*)(?::-[^}]*)?\}?", content)}
    unused = declared - referenced
    assert not unused, f".env.example declares {unused} but scripts/backup.sh never reads them"


def test_data_dir_falls_through_data_root_before_compose_dir():
    # 16.6: docker-compose.prod.yml's bind mounts key off DATA_ROOT. If this script's
    # DATA_DIR ignored it, a deployment that relocates its data root via DATA_ROOT
    # alone would have backups silently keep archiving the old/wrong directory.
    content = _script_text()
    assert 'DATA_DIR="${DATA_DIR:-${DATA_ROOT:-$COMPOSE_DIR/data}}"' in content


def test_tar_failure_handling_treats_exit_1_as_a_warning_not_fatal():
    # "file changed as we read it" (tar exit 1) is near-certain on a live media/
    # tree and must not abort the whole backup -- only exit codes >= 2 are fatal.
    content = _script_text()
    assert '"$tar_exit" -ge 2' in content
    assert '"$tar_exit" -eq 1' in content


def test_preflight_checks_free_space_before_writing_anything():
    content = _script_text()
    dry_run_index = content.index("DRY_RUN")
    preflight_index = content.index("AVAILABLE_KB")
    dump_index = content.index("pg_dump")
    assert preflight_index < dump_index, "the free-space check must run before the database dump"
    assert dry_run_index < preflight_index


def test_off_site_sync_never_deletes_the_remote_copy():
    # A plain `rclone sync` mirrors the local tree onto the remote -- a local bug
    # or an aggressive local prune would then delete the off-site copy too. Only
    # `rclone copy`/`rclone purge` (an explicit, separately-gated prune step) are
    # allowed here.
    content = _script_text()
    assert "rclone sync" not in content
    assert "rclone copy" in content


def test_manifest_has_a_version_field_for_future_schema_changes():
    content = _script_text()
    assert '"manifest_version": 1' in content


def test_the_documented_cron_entry_points_at_the_shipped_script_path():
    content = DEPLOYMENT_DOC.read_text(encoding="utf-8")
    assert "bash scripts/backup.sh" in content


def test_the_deploy_workflow_ships_the_scripts_directory():
    workflow = (REPO_ROOT / ".github" / "workflows" / "build-and-deploy.yml").read_text(encoding="utf-8")
    assert "scripts" in workflow


def test_relative_size_checks_run_for_every_artifact_with_a_floor():
    content = _script_text()
    assert 'check_relative_size db.dump "$DB_SIZE" "$BACKUP_MIN_DB_RATIO"' in content
    assert 'check_relative_size media.tar.gz "$MEDIA_SIZE" "$BACKUP_MIN_MEDIA_RATIO"' in content
    assert 'check_relative_size documents.tar.gz "$DOCUMENTS_SIZE" "$BACKUP_MIN_DOCUMENTS_RATIO"' in content


def test_relative_size_check_fails_open_with_no_prior_history():
    # A fresh VPS's very first backup has nothing to compare against -- the check
    # must skip, never fail, when there's no previous run or no previous manifest.
    content = _script_text()
    assert 'if [ -z "$manifest" ]; then' in content
    assert 'if [ -z "$previous_size" ]; then' in content


def test_a_ratio_of_zero_disables_the_check():
    content = _script_text()
    assert '[ "$ratio" = "0" ] && return 0' in content


def test_documents_gets_an_absolute_size_floor_like_db_and_media():
    content = _script_text()
    assert "BACKUP_MIN_DOCUMENTS_BYTES" in content
    assert '"$DOCUMENTS_SIZE" -lt "$BACKUP_MIN_DOCUMENTS_BYTES"' in content


@pytest.fixture
def run_backup(tmp_path):
    """Run backup.sh against throwaway directories; `dump_bytes` sizes the fake db.dump."""
    for name in ("media", "documents"):
        (tmp_path / "data" / name).mkdir(parents=True)
        (tmp_path / "data" / name / "file.txt").write_text(name)
    (tmp_path / "backups").mkdir()
    (tmp_path / "bin").mkdir()
    docker = tmp_path / "bin" / "docker"
    # manage.py commands really run, so their exact output reaches manifest.json.
    docker.write_text(
        "#!/usr/bin/env bash\n"
        'case "$*" in\n'
        '  *pg_dump*) head -c "$DUMP_BYTES" /dev/zero ;;\n'
        '  *psql*) echo "PostgreSQL 16" ;;\n'
        f'  *manage.py*) while [ "$1" != manage.py ]; do shift; done; cd "{REPO_ROOT}" && "{sys.executable}" "$@" ;;\n'
        "esac\n"
    )
    docker.chmod(0o755)

    def run(dump_bytes: int = 5000) -> subprocess.CompletedProcess:
        env = {
            "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(tmp_path),
            "ENV_FILE": str(tmp_path / "absent.env"),
            "COMPOSE_DIR": str(tmp_path),
            "DATA_DIR": str(tmp_path / "data"),
            "BACKUP_DIR": str(tmp_path / "backups"),
            "DUMP_BYTES": str(dump_bytes),
        }
        # Folders are named to the second: age the previous one so two quick runs never share a name.
        for previous in (tmp_path / "backups").iterdir():
            previous.rename(previous.with_name("20260101T000000Z"))
        return subprocess.run(["bash", str(BACKUP_SCRIPT)], env=env, capture_output=True, text=True, timeout=60)

    run.backups = tmp_path / "backups"
    return run


@pytest.mark.skipif(os.name == "nt", reason="needs bash")
def test_two_runs_in_a_row_write_complete_backups(run_backup):
    for _ in range(2):
        result = run_backup()
        assert result.returncode == 0, result.stdout + result.stderr

    runs = sorted(run_backup.backups.iterdir())
    assert len(runs) == 2
    for run_dir in runs:
        manifest = json.loads((run_dir / "manifest.json").read_text())
        assert manifest["app_version"] == settings.APP_VERSION
        assert set(manifest["artifacts"]) == {"db.dump", "media.tar.gz", "documents.tar.gz"}
        for name, artifact in manifest["artifacts"].items():
            assert hashlib.sha256((run_dir / name).read_bytes()).hexdigest() == artifact["sha256"]


@pytest.mark.skipif(os.name == "nt", reason="needs bash")
def test_a_dump_much_smaller_than_the_previous_one_fails(run_backup):
    assert run_backup(dump_bytes=50_000).returncode == 0
    result = run_backup(dump_bytes=5000)
    assert result.returncode == 1
    assert "less than 0.5x the previous run's" in result.stdout
