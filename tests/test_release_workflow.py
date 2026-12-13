"""Verify release workflow ordering, guards, artifact retention, and check-release logic."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
RELEASE_WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"
CI_WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"


def _load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _needs_list(job: dict[str, Any]) -> list[str]:
    needs = job.get("needs", [])
    return [needs] if isinstance(needs, str) else list(needs)


def _parse_github_output(path: Path) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        parsed[key] = value
    return parsed


def test_release_workflow_ordering_and_guards() -> None:
    workflow = _load_yaml(RELEASE_WORKFLOW)
    jobs = workflow["jobs"]

    # 1. check-release detects new stable versions read-only and enforces ci.yml path.
    check_release = jobs["check-release"]
    assert check_release["permissions"] == {"contents": "read"}
    check_if = check_release["if"]
    for required in (
        "github.event_name == 'workflow_run'",
        "github.repository == 'getmeridian/meridian'",
        "github.event.workflow_run.conclusion == 'success'",
        "github.event.workflow_run.event == 'push'",
        "github.event.workflow_run.path == '.github/workflows/ci.yml'",
        "github.event.workflow_run.head_repository.full_name == github.repository",
        "github.event.workflow_run.head_branch == 'main'",
    ):
        assert required in check_if
    assert set(check_release["outputs"]) == {"should_release", "version", "tag", "type"}

    # 2. prerelease still handles beta tag pushes and exports version for wait_for_pypi.
    prerelease = jobs["prerelease"]
    assert "github.event_name == 'push'" in prerelease["if"]
    assert "github.repository == 'getmeridian/meridian'" in prerelease["if"]
    assert {"released", "version"} <= set(prerelease["outputs"])

    # 3. publish-pypi runs BEFORE stable GitHub Release and Pages flip, and waits for PyPI.
    publish = jobs["publish-pypi"]
    assert _needs_list(publish) == ["check-release", "prerelease"]
    assert publish["environment"] == "pypi"
    publish_if = publish["if"]
    assert "always()" in publish_if
    assert "needs.check-release.outputs.should_release == 'true'" in publish_if
    assert "needs.prerelease.outputs.released == 'true'" in publish_if

    steps = publish["steps"]
    pypi_idx = next(
        i for i, step in enumerate(steps) if str(step.get("uses", "")).startswith("pypa/gh-action-pypi-publish@")
    )
    wait_idx = next(i for i, step in enumerate(steps) if "scripts/wait_for_pypi.py" in str(step.get("run", "")))
    assert wait_idx > pypi_idx
    wait_step = steps[wait_idx]
    assert "${{" not in wait_step["run"]
    assert "VERSION" in wait_step.get("env", {})

    # 4. Stable git tag + GitHub Release run only after PyPI succeeds.
    # always() + !cancelled() are required because publish-pypi depends on prerelease
    # (skipped on workflow_run), and GitHub Actions skips jobs with a skipped transitive
    # ancestor unless always() is present.
    release = jobs["release"]
    assert _needs_list(release) == ["check-release", "publish-pypi"]
    assert release["permissions"] == {"contents": "write"}
    release_if = release["if"]
    for required in (
        "always()",
        "!cancelled()",
        "needs.check-release.result == 'success'",
        "needs.check-release.outputs.should_release == 'true'",
        "needs.publish-pypi.result == 'success'",
    ):
        assert required in release_if

    # 5. deploy-pages ships immediately for non-release main pushes, but waits for PyPI on releases.
    deploy = jobs["deploy-pages"]
    assert _needs_list(deploy) == ["check-release", "publish-pypi"]
    deploy_if = deploy["if"]
    for required in (
        "always()",
        "github.event_name == 'workflow_run'",
        "github.repository == 'getmeridian/meridian'",
        "github.event.workflow_run.path == '.github/workflows/ci.yml'",
        "needs.check-release.result == 'success'",
        "needs.check-release.outputs.should_release != 'true'",
        "needs.publish-pypi.result == 'success'",
    ):
        assert required in deploy_if


def test_ci_pages_artifact_retention_survives_delayed_pypi_approval() -> None:
    ci = _load_yaml(CI_WORKFLOW)
    steps = ci["jobs"]["website"]["steps"]
    upload = next(step for step in steps if str(step.get("uses", "")).startswith("actions/upload-pages-artifact@"))
    assert upload["with"]["name"] == "pages-site-${{ github.run_attempt }}"
    assert upload["with"]["retention-days"] >= 7
    assert upload["with"]["retention-days"] == 14


@pytest.mark.parametrize(
    ("existing_tags", "version", "expected_release", "expected_type"),
    [
        (["v3.17.3"], "4.0.0b24", "false", ""),
        (["v3.17.3", "v4.0.0"], "4.0.0", "false", ""),
        (["v3.17.3", "v4.0.0b24"], "4.0.0", "true", "major"),
        (["v4.0.0", "v4.1.0rc1"], "4.1.0", "true", "minor"),
        (["v4.0.0"], "4.0.1", "true", "patch"),
        ([], "4.0.0", "true", "major"),
    ],
    ids=["beta", "existing-tag", "new-major-ignores-beta-tags", "new-minor", "new-patch", "initial-release"],
)
def test_check_release_step_in_temp_git_repo(
    tmp_path: Path,
    existing_tags: list[str],
    version: str,
    expected_release: str,
    expected_type: str,
) -> None:
    workflow = _load_yaml(RELEASE_WORKFLOW)
    steps = workflow["jobs"]["check-release"]["steps"]
    script = next(step["run"] for step in steps if step.get("id") == "check")

    def git(*args: str) -> None:
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=CI",
                "-c",
                "user.email=ci@example.invalid",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            cwd=tmp_path,
            check=True,
            capture_output=True,
            text=True,
        )

    git("init", "-q", "-b", "main")
    (tmp_path / "VERSION").write_text("0.0.0\n", encoding="utf-8")
    git("add", "VERSION")
    git("commit", "-qm", "initial")

    for tag in existing_tags:
        (tmp_path / "VERSION").write_text(f"{tag.removeprefix('v')}\n", encoding="utf-8")
        git("add", "VERSION")
        git("commit", "--allow-empty", "-qm", f"release {tag}")
        git("tag", tag)

    (tmp_path / "VERSION").write_text(f"{version}\n", encoding="utf-8")
    git("add", "VERSION")
    git("commit", "--allow-empty", "-qm", f"bump to {version}")

    output_file = tmp_path / "github_output"
    env = {**os.environ, "GITHUB_OUTPUT": str(output_file)}
    subprocess.run(["bash", "-eu", "-o", "pipefail", "-c", script], cwd=tmp_path, env=env, check=True)

    outputs = _parse_github_output(output_file)
    assert outputs == {
        "version": version,
        "tag": f"v{version}",
        "should_release": expected_release,
        "type": expected_type,
    }
