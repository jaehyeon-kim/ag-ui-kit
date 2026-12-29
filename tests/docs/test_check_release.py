"""`publish.yml` stops before the build when the tag, the version or the Changelog is wrong."""

import json
import re
import shutil
import subprocess
import sys

import pytest
import yaml
from docs_helpers import REPO, load

check_release = load("check_release", REPO / "scripts" / "check_release.py")
WORKFLOWS = REPO / ".github" / "workflows"


@pytest.fixture
def repository(tmp_path):
    """A copy of the files that the check reads, with the version 1.2.3."""
    for name in check_release.MANIFESTS:
        (tmp_path / name).parent.mkdir(parents=True)
        (tmp_path / name).write_text(json.dumps({"version": "1.2.3"}))
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.2.3"\n')
    (tmp_path / "docs" / "about").mkdir(parents=True)
    changelog = "# Changelog\n\n## Version 1.2.3\n\nNew.\n\n## Version 1.2.2\n\nOld.\n"
    (tmp_path / "docs" / "about" / "changelog.md").write_text(changelog)
    return tmp_path


def test_a_release_that_belongs_together(repository):
    """The tag, the version, the manifests and the Changelog agree."""
    assert check_release.mistakes("v1.2.3", repository) == []


@pytest.mark.parametrize("tag", ["v1.2.2", "1.2.3", "v1.2.3rc1", "v1.2.30"])
def test_a_wrong_tag(tag, repository):
    """Only `v` and the exact version pass."""
    (mistake,) = check_release.mistakes(tag, repository)
    assert mistake.startswith(f"the tag is {tag}, and pyproject.toml has")


def test_a_version_without_its_changelog_and_plugin(repository):
    """A raised version alone names each file that was left behind."""
    (repository / "pyproject.toml").write_text('[project]\nversion = "1.3.0"\n')
    found = check_release.mistakes("v1.3.0", repository)
    assert [line.split(" ")[0] for line in found[:3]] == list(check_release.MANIFESTS)
    assert "No '## Version 1.3.0' section" in found[3]


def test_an_empty_section(repository):
    """A heading alone is no description of a release."""
    path = repository / "docs" / "about" / "changelog.md"
    path.write_text("# Changelog\n\n## Version 1.2.3\n\n## Version 1.2.2\n\nOld.\n")
    (mistake,) = check_release.mistakes("v1.2.3", repository)
    assert mistake == "the section 1.2.3 of the Changelog is empty"


def test_the_command_exits_with_1_for_a_mistake():
    """The step of the workflow fails by the exit code."""
    command = [sys.executable, "scripts/check_release.py", "v0.0.0"]
    done = subprocess.run(
        command, check=False, cwd=REPO, capture_output=True, text=True
    )
    assert done.returncode == 1
    assert done.stderr.startswith("the tag is v0.0.0")


def test_each_workflow_runs_its_checks_before_it_goes_on():
    """A pull request runs all of them, main a part, and a release only its own."""
    jobs = {
        path.stem: yaml.safe_load(path.read_text())["jobs"]
        for path in WORKFLOWS.glob("*.yml")
    }
    called = "./.github/workflows/checks.yml"
    assert jobs["pull-request"]["checks"]["uses"] == called
    assert jobs["pull-request"]["checks-passed"]["needs"] == "checks"
    assert set(jobs["pipeline"]) == {"unit-tests", "docs-build", "docs"}
    assert set(jobs["pipeline"]["docs"]["needs"]) == {"unit-tests", "docs-build"}
    assert set(jobs["publish"]) == {"release", "package", "pypi-publish"}
    assert jobs["publish"]["package"]["needs"] == "release"
    assert jobs["publish"]["pypi-publish"]["needs"] == "package"


def test_main_runs_the_commands_of_the_pull_request():
    """The two copies of a check may differ only in the version of Python."""

    def command(workflow, job):
        steps = yaml.safe_load((WORKFLOWS / workflow).read_text())["jobs"][job]["steps"]
        return steps[-1]["run"].replace("--python ${{ matrix.python }} ", "")

    for job in ("unit-tests", "docs-build"):
        assert command("pipeline.yml", job) == command("checks.yml", job)


def test_the_scripts_of_the_workflows_exist():
    """A step that names a moved script fails only on GitHub otherwise."""
    for path in WORKFLOWS.glob("*.yml"):
        for name in re.findall(r"scripts/[\w/.]+\.(?:py|sh)", path.read_text()):
            assert (REPO / name).is_file(), f"{path.name}: {name}"
    assert shutil.which("bash")
