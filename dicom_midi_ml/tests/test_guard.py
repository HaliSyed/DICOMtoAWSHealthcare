import subprocess

import pytest

from dicom_midi_ml import guard


def _repo(tmp_path):
    for c in (["init", "-q"], ["config", "user.email", "t@example.com"], ["config", "user.name", "t"], ["commit", "-q", "--allow-empty", "-m", "x"]):
        subprocess.run(["git", *c], cwd=tmp_path, check=True)
    return tmp_path


def test_validation_paths_are_allowed():
    guard.check_source("data/midi/MIDI-B-Synthetic-Validation", final=False)


def test_test_paths_need_final():
    with pytest.raises(guard.TestSetBlocked):
        guard.check_source("data/midi/MIDI-B-Synthetic-Test", final=False)


def test_final_needs_a_tag(tmp_path):
    repo = _repo(tmp_path)
    with pytest.raises(guard.TestSetBlocked, match="tag"):
        guard.check_source("MIDI-B-Synthetic-Test", final=True, repo=repo)


def test_final_needs_a_clean_checkout(tmp_path):
    repo = _repo(tmp_path)
    subprocess.run(["git", "tag", "v0.5.0"], cwd=repo, check=True)
    (repo / "dirty.txt").write_text("x")
    with pytest.raises(guard.TestSetBlocked, match="clean"):
        guard.check_source("MIDI-B-Synthetic-Test", final=True, repo=repo)


def test_final_on_clean_tag_passes(tmp_path):
    repo = _repo(tmp_path)
    subprocess.run(["git", "tag", "v0.5.0"], cwd=repo, check=True)
    guard.check_source("MIDI-B-Synthetic-Test", final=True, repo=repo)


def test_any_other_tag_is_refused(tmp_path):
    repo = _repo(tmp_path)
    subprocess.run(["git", "tag", "v0.4.0"], cwd=repo, check=True)
    with pytest.raises(guard.TestSetBlocked, match="v0.5.0"):
        guard.check_source("MIDI-B-Synthetic-Test", final=True, repo=repo)
    with pytest.raises(guard.TestSetBlocked, match="v0.5.0"):
        guard.check_source("answer_keys/test/MIDI-B-Answer-Key-Test.db", final=True, repo=repo)


def test_answer_key_paths_are_test_paths():
    assert guard.is_test_path("data/midi/answer_keys/test/MIDI-B-Answer-Key-Test.db")
    assert not guard.is_test_path("data/midi/answer_keys/validation/MIDI-B-Answer-Key-Validation.db")
