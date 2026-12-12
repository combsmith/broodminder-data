"""Inline SonarCloud suppression markers follow the org policy (issue #265).

Policy: standards/ci-standards.md#sonarcloud-suppression-policy in
combsmith/.github. In Python, a suppression marker must open the comment,
name a bare rule ID in parentheses, and give a reason after it. sonar-python
ignores the keyword anywhere else and ignores non-alphanumeric rule keys such
as ``python:S2083``, so a malformed marker silently suppresses nothing.
"""

import io
import os
import re
import subprocess
import tokenize
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
KEYWORD = "NO" + "SONAR"
VALID_MARKER = re.compile(r"^#\s*" + KEYWORD + r"\((?P<keys>[^)]*)\)(?P<reason>.*)$")
RULE_ID = re.compile(r"^[A-Za-z0-9]+$")


def _clean_git_env() -> dict[str, str]:
    """Environment without inherited Git repository-location overrides."""
    return {
        k: v
        for k, v in os.environ.items()
        if k not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_NAMESPACE"}
    }


_SKIP_DIRS = {".venv", "venv", ".tox", "build", "node_modules", "site-packages", ".git"}


def _tracked_python_files() -> list[Path]:
    try:
        out = subprocess.run(  # NOSONAR(S4721) git command is literal, not user-supplied
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=REPO_ROOT,
            env=_clean_git_env(),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        return sorted(
            REPO_ROOT / line
            for line in out.split('\0')
            if line and (line.endswith(".py") or line.endswith(".pyi"))
        )
    except (OSError, subprocess.CalledProcessError):
        return sorted(
            p
            for p in REPO_ROOT.rglob("*")
            if p.suffix in (".py", ".pyi") and not _SKIP_DIRS.intersection(p.relative_to(REPO_ROOT).parts[:-1])
        )


def _marker_problem(comment: str) -> str | None:
    """Return why ``comment`` is an invalid marker, or None if it is valid."""
    if comment.count(KEYWORD) != 1:
        return "exactly one marker per comment, opening it"
    match = VALID_MARKER.match(comment)
    if not match:
        return f"{KEYWORD} must open the comment as {KEYWORD}(S1234) <reason>"
    keys = match.group("keys").split(",")
    if not keys or any(not RULE_ID.match(k) for k in keys):
        return f"rule keys must be bare IDs, e.g. {KEYWORD}(S1234)"
    reason = match.group("reason")
    if not reason[:1].isspace() or not re.search(r"[A-Za-z0-9]", reason):
        return "a reason must follow the marker"
    return None


def _offenders(path: Path) -> list[str]:
    if not path.is_file():
        return []
    try:
        with tokenize.open(path) as fh:  # honors PEP 263 encoding declarations
            source = fh.read()
    except (UnicodeDecodeError, SyntaxError) as exc:
        return [f"{path.relative_to(REPO_ROOT)}: cannot decode source: {exc}"]
    if KEYWORD not in source:
        return []
    found = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type == tokenize.COMMENT and KEYWORD in tok.string:
                problem = _marker_problem(tok.string)
                if problem:
                    rel = path.relative_to(REPO_ROOT)
                    found.append(f"{rel}:{tok.start[0]}: {problem}: {tok.string}")
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return found
    return found


@pytest.mark.parametrize(
    ("comment", "valid"),
    [
        (f"# {KEYWORD}(S2083) operator-supplied local path", True),
        (f"# {KEYWORD}(S2083,S4721) two rules, one reason", True),
        (f"# {KEYWORD}(S2083, S4721) space after comma", False),
        (f"# {KEYWORD}", False),
        (f"# {KEYWORD}: prose explanation", False),
        (f"# {KEYWORD}(S2083)", False),
        (f"# {KEYWORD}(python:S2083) prefixed key", False),
        (f"# type: ignore[arg-type]  # {KEYWORD}(S2083) reason", False),
    ],
)
def test_marker_rule(comment, valid):
    assert (_marker_problem(comment) is None) is valid


def test_python_markers_follow_suppression_policy():
    offenders = [o for path in _tracked_python_files() for o in _offenders(path)]
    assert not offenders, "Invalid inline suppression markers:\n" + "\n".join(offenders)


def test_safe_io_open_marker_names_path_injection_rule():
    source = (REPO_ROOT / "bm" / "safe_io.py").read_text(encoding="utf-8")
    assert re.search(r'return open\(path, "rb"\)[ \t]*# ' + KEYWORD + r'\(S2083,S8707\) \S[^\n]*', source)


def test_no_deprecated_issue_ignore_keys():
    props = REPO_ROOT / "sonar-project.properties"
    lines = props.read_text(encoding="utf-8").splitlines() if props.exists() else []
    keys = [
        line
        for line in lines
        if re.match(r"^\s*sonar\.issue\.ignore\.", line)
    ]
    assert not keys, "sonar.issue.ignore.* is deprecated; use inline markers:\n" + "\n".join(keys)
