import numpy as np
import pydicom
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid

from dicom_midi_ml import synthetic


def _source(path, seed=0):
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.4.1.1.2"
    meta.MediaStorageSOPInstanceUID = generate_uid()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds = FileDataset(str(path), {}, file_meta=meta, preamble=b"\0" * 128)
    ds.SOPClassUID, ds.SOPInstanceUID, ds.Modality = meta.MediaStorageSOPClassUID, meta.MediaStorageSOPInstanceUID, "CT"
    ds.PatientName, ds.PatientID, ds.PatientBirthDate, ds.AccessionNumber = "ORIGINAL^NAME", "X1", "19700101", "A1"
    arr = (np.random.default_rng(seed).normal(500, 50, (160, 160))).astype(np.int16)
    ds.Rows, ds.Columns, ds.SamplesPerPixel = 160, 160, 1
    ds.PhotometricInterpretation, ds.BitsAllocated, ds.BitsStored, ds.HighBit, ds.PixelRepresentation = "MONOCHROME2", 16, 16, 15, 1
    ds.PixelData = arr.tobytes()
    ds.save_as(path)
    return arr


def test_three_groups_with_known_answers(tmp_path):
    srcs = []
    for i in range(2):
        p = tmp_path / f"s{i}.dcm"
        _source(p, i)
        srcs.append(p)
    rows = synthetic.generate(srcs, tmp_path / "out", per_group=4, seed=1)
    assert [r.group for r in rows].count("leaking") == 4
    assert len(rows) == 12
    for r in rows:
        ds = pydicom.dcmread(tmp_path / "out" / r.file)
        base = pydicom.dcmread(srcs[0]).pixel_array
        if r.group == "leaking":
            assert str(ds.PatientName) != "ORIGINAL^NAME"  # fake identifiers are in the header too
            assert r.text and r.kind in {"name", "patient_id", "birth_date", "accession"}
        if r.group == "clean":
            assert r.text == "" and str(ds.PatientName) == "ORIGINAL^NAME"


def test_drawing_changes_pixels_and_clean_does_not(tmp_path):
    p = tmp_path / "s.dcm"
    base = _source(p)
    rows = synthetic.generate([p], tmp_path / "out", per_group=3, seed=2)
    for r in rows:
        arr = pydicom.dcmread(tmp_path / "out" / r.file).pixel_array
        changed = not np.array_equal(arr, base)
        assert changed == (r.group != "clean")


def test_same_seed_gives_identical_files(tmp_path):
    p = tmp_path / "s.dcm"
    _source(p)
    a = synthetic.generate([p], tmp_path / "a", per_group=3, seed=5)
    b = synthetic.generate([p], tmp_path / "b", per_group=3, seed=5)
    assert [r.output_sha256 for r in a] == [r.output_sha256 for r in b]
