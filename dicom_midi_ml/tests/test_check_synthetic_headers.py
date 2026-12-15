"""The header check finds identifying text in public and private elements, inside zips, without printing values."""
import io
import sys
import zipfile
from pathlib import Path

from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import check_synthetic_headers as chk  # noqa: E402


def _dicom(private_text: str, operator: str = "") -> bytes:
    ds = Dataset()
    ds.file_meta = FileMetaDataset()
    ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds.file_meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.4.1.1.1"
    ds.file_meta.MediaStorageSOPInstanceUID = generate_uid()
    ds.SOPInstanceUID = ds.file_meta.MediaStorageSOPInstanceUID
    ds.PatientName = "Made^Up"
    ds.Manufacturer = "ACME"
    if operator:
        ds.OperatorsName = operator
    block = ds.private_block(0x0029, "ACME 1.0", create=True)
    block.add_new(0x10, "LO", private_text)
    buf = io.BytesIO()
    ds.save_as(buf, enforce_file_format=True)
    return buf.getvalue()


def test_finds_email_in_vendor_element_inside_zip(tmp_path):
    with zipfile.ZipFile(tmp_path / "set.zip", "w") as z:
        z.writestr("a.dcm", _dicom("service contact someone@example.com"))
        z.writestr("b.dcm", _dicom("plain vendor note"))
    files, unreadable, creators, private, device, findings, diffs, same = chk.check(tmp_path, [])
    assert files == 2 and unreadable == 0 and private[True] == 2 and creators["ACME 1.0"] == 2
    assert device["Manufacturer"] == 2
    hits = {k: len(v) for (k, o, t, kw), v in findings.items()}
    assert hits == {"email address": 1}


def test_forbidden_string_and_unexpected_person_name(tmp_path):
    (tmp_path / "c.dcm").write_bytes(_dicom("site Somewhere General", operator="Real^Person"))
    findings = chk.check(tmp_path, ["somewhere general"])[5]
    kinds = {k for (k, o, t, kw) in findings}
    assert "forbidden string number 1 of the local list" in kinds
    assert "person name in a field the generator does not fill" in kinds


def test_report_holds_no_values(tmp_path):
    (tmp_path / "d.dcm").write_bytes(_dicom("someone@example.com"))
    rep = tmp_path / "r.md"
    assert chk.main([str(tmp_path), str(rep)]) == 1
    assert "someone@example.com" not in rep.read_text(encoding="utf-8")


def test_comparison_with_the_source_image(tmp_path):
    src_dir = tmp_path / "src"; src_dir.mkdir(); syn = tmp_path / "syn"; syn.mkdir()
    (src_dir / "s.dcm").write_bytes(_dicom("vendor note"))
    import pydicom
    ds = pydicom.dcmread(src_dir / "s.dcm")
    ds.PatientName = "Made^Different"
    ds.private_block(0x0031, "OTHER 1.0", create=True).add_new(0x10, "LO", "not from MIDI-B")
    with zipfile.ZipFile(syn / "set.zip", "w") as z:
        buf = io.BytesIO(); ds.save_as(buf); z.writestr("x/a.dcm", buf.getvalue())
    (tmp_path / "list.csv").write_text("name_given_to_generator,path_in_MIDI-B-Synthetic-Validation\ns.dcm,s.dcm\n", encoding="utf-8")
    (tmp_path / "man.csv").write_text("archive,path_in_archive,source_image\nset.zip,x/a.dcm,s.dcm\n", encoding="utf-8")
    sources = chk.load_sources(tmp_path / "list.csv", src_dir, [tmp_path / "man.csv"])
    out = chk.check(syn, [], sources)
    diffs, same = out[6], out[7]
    changes = {(c, kw) for (c, t, kw) in diffs}
    assert ("changed", "PatientName") in changes and ("added", "private") in changes
    assert same == 0
