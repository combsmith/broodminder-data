"""Guards for the CodeQL extended-suite pilot stub (issue #272).

`.github/workflows/codeql.yml` is a thin caller for the org reusable
`combsmith/.github/.github/workflows/codeql-reusable.yml`. For the pilot it
pins `@codeql/v1-next` (v1.1.0, the narrowed org-pin filter) rather than the
stable-ring `@codeql/v1-stable` (v1.0.0). It goes back to `v1-stable` when the
standard is promoted (combsmith/.github#1690).

These are text-based checks so they run without extra dependencies (CI only
installs requirements.txt, which has no YAML parser).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODEQL_WORKFLOW = ROOT / ".github" / "workflows" / "codeql.yml"
REUSABLE = "combsmith/.github/.github/workflows/codeql-reusable.yml"


def _text() -> str:
    return CODEQL_WORKFLOW.read_text(encoding="utf-8")


def _code_lines() -> list[str]:
    """Non-comment lines, so header prose cannot satisfy structural checks."""
    return [ln for ln in _text().splitlines() if not ln.lstrip().startswith("#")]


def test_codeql_stub_pins_reusable_at_v1_next_channel():
    uses = [ln for ln in _code_lines() if re.match(r"^\s*uses:", ln)]
    assert len(uses) == 1, "codeql.yml must have exactly one `uses:` (the reusable call)"
    m = re.match(r"^\s*uses:\s*(\S+)@(\S+)\s*(#.*)?$", uses[0])
    assert m, f"unparseable uses line: {uses[0]!r}"
    assert m.group(1) == REUSABLE
    assert m.group(2) == "codeql/v1-next", (
        "the #272 pilot must pin codeql/v1-next (v1.1.0); v1-stable lacks the "
        "narrowed org-pin filter"
    )
    assert m.group(3) and "NOSONAR(githubactions:S7637)" in m.group(3), (
        "keep the NOSONAR(githubactions:S7637) first-party channel-ref marker"
    )


def test_codeql_stub_has_standard_triggers():
    code = "\n".join(_code_lines())
    on_block = re.search(r"^on:\s*(?:#.*)?\n((?:[ \t]+.*\n|\n)+)", code + "\n", re.MULTILINE)
    assert on_block, "codeql.yml must declare an `on:` block"
    body = on_block.group(1)
    assert re.search(r"^  push:\n\s+branches:\s*\[main\]", body, re.MULTILINE)
    assert re.search(r"^  pull_request:\s*(?:#.*)?$", body, re.MULTILINE), (
        "pull_request must be declared bare (no inline mapping)"
    )
    # CodeQL feeds a required check: no paths filter may skip any PR, and pull_request
    # must have no sub-properties (types, paths, etc.). Verify by ensuring no indented
    # lines follow pull_request: until the next top-level trigger.
    assert not re.search(r"^  pull_request:(?:\s*#.*)?\n[ \t]{4,}", body, re.MULTILINE), (
        "pull_request must not have sub-properties immediately following (adjacent block-style)"
    )
    assert not re.search(r"^  pull_request:(?:\s*#.*)?\n\s*\n[ \t]{4,}\S", body, re.MULTILINE), (
        "pull_request must not have sub-properties even when separated by a blank line"
    )
    assert not re.search(r"^\s+paths(-ignore)?:", body, re.MULTILINE)
    assert re.search(r"^  merge_group:", body, re.MULTILINE)
    assert re.search(r"^  schedule:\n\s+- cron:", body, re.MULTILINE)


def test_codeql_stub_job_permissions_and_no_input_forward():
    code = "\n".join(_code_lines())
    assert re.search(r"^permissions:\s*\{\s*\}", code, re.MULTILINE)
    for perm in ("actions: read", "contents: read", "security-events: write"):
        assert re.search(rf"^\s+{re.escape(perm)}\s*$", code, re.MULTILINE), perm
    # The reusable declares `workflow_call: {}`; forwarding any input across
    # the channel pin would fail at runtime ("unexpected input").
    assert not re.search(r"^\s+with:", code, re.MULTILINE)


def test_codeql_stub_header_identifies_extended_pilot():
    header = "\n".join(ln for ln in _text().splitlines() if ln.lstrip().startswith("#"))
    assert "pilot" in header.lower()
    assert "security-extended" in header
    assert "#272" in header
    assert "codeql/v1-next" in header
