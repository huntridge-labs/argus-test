"""Use the newest Argus release the way a new user would.

Each test runs the real `argus` command in a small made-up project.
See README.md in this folder for how to run them and how to add one.
"""

import json
import re
import shutil
import subprocess

import pytest

# A full path, because docker_closed changes PATH.
ARGUS = shutil.which("argus") or "argus"

BUG = "import subprocess, sys\n\nsubprocess.call(sys.argv[1], shell=True)\n"
CLEAN = 'print("hello")\n'

docker = pytest.mark.docker


def known_bug(issue):
    """The release has this public bug. Delete the mark once the test turns red."""
    url = f"https://github.com/huntridge-labs/argus/issues/{issue}"
    return pytest.mark.xfail(
        raises=AssertionError,
        strict=True,
        reason=f"known: {url}. If this passed, a release fixed it: delete its known_bug mark.",
    )


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A tiny app with one planted bug in src/app.py."""
    tmp_path.chmod(0o755)  # Scanner containers run as another user and must read this.
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text(BUG)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("ARGUS_NO_UPDATE_CHECK", "1")
    return tmp_path


@pytest.fixture
def docker_closed(tmp_path_factory, monkeypatch):
    """Docker is installed but not running, and no scanner is installed."""
    docker_command = shutil.which("docker")
    if not docker_command:
        pytest.fail("this test needs the docker command, but not a running Docker")
    only_docker = tmp_path_factory.mktemp("bin")
    (only_docker / "docker").symlink_to(docker_command)
    monkeypatch.setenv("PATH", str(only_docker))
    monkeypatch.setenv("DOCKER_HOST", "unix:///docker-is-closed.sock")


def argus(*args):
    done = subprocess.run([ARGUS, *args], capture_output=True, text=True, timeout=600)
    done.text = done.stdout + done.stderr
    print(f"$ argus {' '.join(args)}\n{done.text}\nexit code {done.returncode}")
    return done


def results(project):
    """The scanners in argus-results.json, by name. Fails if one did not run."""
    data = json.loads((project / "argus-results/latest/argus-results.json").read_text())
    scanners = {r["scanner"]: r for r in data["results"]}
    broken = {
        name: r["metadata"]["execution_failure_reason"]
        for name, r in scanners.items()
        if r["metadata"].get("execution_failed")
    }
    assert not broken, f"scanners that did not run: {broken}"
    return scanners


# --- The README steps -------------------------------------------------------


@docker
def test_first_scan_finds_the_bug(project):
    assert argus("init").returncode == 0
    argus("scan")

    places = [f["location"] or "" for f in results(project)["bandit"]["findings"]]
    assert any("src/app.py" in place for place in places), places


@known_bug(713)
def test_readme_command_with_several_scanners_is_accepted(project):
    done = argus("scan", "bandit", "gitleaks", "osv", "--severity-threshold", "high", "--dry-run")

    assert done.returncode == 0, done.stderr


@docker
def test_container_scan_finds_old_packages(project):
    argus("scan", "container", "--image", "alpine:3.10", "--scanners", "trivy")

    assert any(r["findings"] for r in results(project).values())


# --- Exit codes: what a CI job sees -----------------------------------------


@docker
def test_serious_finding_fails_the_job(project):
    done = argus("scan", "bandit", "--severity-threshold", "high")

    assert results(project)["bandit"]["findings"]
    assert done.returncode == 1


@docker
def test_clean_code_passes(project):
    (project / "src" / "app.py").write_text(CLEAN)

    done = argus("scan", "bandit", "--severity-threshold", "high")

    assert results(project)["bandit"]["findings"] == []
    assert done.returncode == 0


# --- Never say "pass" when nothing was checked ------------------------------


@pytest.mark.parametrize(
    "flag",
    [
        pytest.param("--path", marks=known_bug(719)),
        pytest.param("--config", marks=known_bug(719)),
    ],
)
def test_a_typo_stops_the_scan(project, flag):
    # lint-yaml runs without Docker, so only the typo can fail this scan.
    done = argus("scan", "lint-yaml", flag, "no-such-place.yml")

    assert done.returncode != 0


@known_bug(721)
def test_a_scan_that_never_ran_is_not_a_pass(project, docker_closed):
    done = argus("scan", "bandit", "--format", "terminal", "--format", "markdown")

    report = (project / "argus-results/latest/argus-summary.md").read_text()
    assert not re.search(r"Status\W+PASS", done.text + report)


@known_bug(715)
def test_init_notices_docker_is_closed(project, docker_closed):
    done = argus("init")

    assert re.search(r"docker[^\n]*(not running|isn't running|start)|start[^\n]*docker", done.text, re.I)
