"""Hard guard: the MIDI-B Test set is read only with --final, from a clean checkout of the v0.5.0 tag (addendum 2.8).

Any other tag is refused (founder's decision of 12 Dec 2026). The guard can only bind code that contains it: releases tagged
before this change (v0.4.0 and earlier) carry the earlier guard, which accepted any tag."""

from __future__ import annotations

import subprocess
from pathlib import Path


FINAL_TAG = "v0.5.0"


class TestSetBlocked(RuntimeError):
    __test__ = False  # not a pytest class


def _git(args: list[str], cwd: Path) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True).stdout.strip()


def is_test_path(path: str | Path) -> bool:
    p = str(path).lower().replace("\\", "/")
    return "synthetic-test" in p or "/test/" in p or p.endswith("/test") or "answer-key-test" in p or "midi_b_test" in p


def check_source(path: str | Path, final: bool, repo: Path | None = None) -> None:
    """Raise TestSetBlocked unless `path` is not a Test path, or `final` is set and the checkout is a clean checkout of FINAL_TAG."""
    if not is_test_path(path):
        return
    if not final:
        raise TestSetBlocked(f"the MIDI-B Test set is blocked: it is read only with --final from a clean checkout of {FINAL_TAG}")
    repo = repo or Path.cwd()
    tags = _git(["tag", "--points-at", "HEAD"], repo).split()
    if FINAL_TAG not in tags:
        found = ", ".join(tags) if tags else "no tag"
        raise TestSetBlocked(f"--final needs a checkout of the tag {FINAL_TAG} (HEAD has {found})")
    if _git(["status", "--porcelain"], repo):
        raise TestSetBlocked("--final needs a clean checkout (uncommitted changes found)")
