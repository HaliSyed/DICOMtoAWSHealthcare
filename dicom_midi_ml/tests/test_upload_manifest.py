"""The upload manifest must catch a changed, missing or extra file."""
import hashlib
import importlib.util
import pathlib

SPEC = importlib.util.spec_from_file_location(
    "make_upload_manifest",
    pathlib.Path(__file__).resolve().parents[1] / "tools" / "make_upload_manifest.py",
)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


def make_folder(root: pathlib.Path) -> pathlib.Path:
    series = root / "P1" / "study" / "series"
    series.mkdir(parents=True)
    lines = ["Filename,MD5Hash"]
    for i in range(3):
        data = bytes([i]) * (100 + i)
        (series / f"1-{i}.dcm").write_bytes(data)
        lines.append(f"1-{i}.dcm,{hashlib.md5(data).hexdigest()}")
    (series / "md5hashes.csv").write_text("\n".join(lines) + "\n")
    (series / "LICENSE").write_text("made-up licence text")
    return root


def test_build_and_verify_pass(tmp_path, capsys):
    folder = make_folder(tmp_path / "data")
    manifest = tmp_path / "m.csv"
    total = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
    assert total > 303  # the total counts every file, as the provenance record does
    assert mod.main(["build", str(folder), str(manifest), "--expect-dcm", "3", "--expect-bytes", str(total)]) == 0
    assert mod.main(["verify", str(folder), str(manifest)]) == 0
    out = capsys.readouterr().out
    assert "P1" not in out and "1-0.dcm" not in out  # counts only, no names


def test_build_fails_on_tcia_md5_difference(tmp_path):
    folder = make_folder(tmp_path / "data")
    (folder / "P1" / "study" / "series" / "1-1.dcm").write_bytes(b"changed")
    assert mod.main(["build", str(folder), str(tmp_path / "m.csv")]) == 1


def test_build_fails_on_wrong_totals(tmp_path):
    folder = make_folder(tmp_path / "data")
    assert mod.main(["build", str(folder), str(tmp_path / "m.csv"), "--expect-dcm", "4"]) == 1
    assert mod.main(["build", str(folder), str(tmp_path / "m.csv"), "--expect-bytes", "1"]) == 1


def test_verify_fails_on_changed_missing_or_extra(tmp_path):
    folder = make_folder(tmp_path / "data")
    manifest = tmp_path / "m.csv"
    assert mod.main(["build", str(folder), str(manifest)]) == 0
    series = folder / "P1" / "study" / "series"
    original = (series / "1-0.dcm").read_bytes()
    (series / "1-0.dcm").write_bytes(b"x" * len(original))  # same size, other bytes
    assert mod.main(["verify", str(folder), str(manifest)]) == 1
    (series / "1-0.dcm").write_bytes(original)
    assert mod.main(["verify", str(folder), str(manifest)]) == 0
    (series / "extra.dcm").write_bytes(b"new")
    assert mod.main(["verify", str(folder), str(manifest)]) == 1
    (series / "extra.dcm").unlink()
    (series / "1-2.dcm").unlink()
    assert mod.main(["verify", str(folder), str(manifest)]) == 1
