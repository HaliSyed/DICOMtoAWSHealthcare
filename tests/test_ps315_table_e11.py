"""The pipeline against every row of DICOM PS3.15 Table E.1-1 (src/dicom_deid/ps315.py, ps315_check.py).

Fixture only: datasets built in memory from the table itself. The tests need the pipeline code of this checkout; run
them with PYTHONPATH=src when the package is installed from another folder.
"""
import importlib.util
from collections import Counter
from pathlib import Path

import pytest
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.sequence import Sequence

from dicom_deid import ps315, ps315_check, ps315_e11
from dicom_deid.dicom_deid import deidentify

SECRET = b"table-e11-tests"
REPO_ROOT = Path(__file__).resolve().parents[1]
ROWS_IN_THE_STANDARD = 656
CODE_COUNTS = {"X": 416, "D": 93, "U": 55, "Z": 42, "X/D": 23, "X/Z": 11, "X/Z/D": 8, "Z/D": 6, "X/Z/U*": 2}


def _builder():
    spec = importlib.util.spec_from_file_location("build_ps315_table", REPO_ROOT / "tools" / "build_ps315_table.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- the table as data -------------------------------------------------------------------------

def test_the_module_holds_every_row_of_table_e11():
    assert len(ps315_e11.ROWS) + len(ps315_e11.PATTERN_ROWS) == ROWS_IN_THE_STANDARD
    assert len(ps315_e11.PATTERN_ROWS) == 3                       # curve data and the two overlay attributes
    assert len({r[0] for r in ps315_e11.ROWS}) == len(ps315_e11.ROWS)   # no tag twice
    assert ps315_e11.EDITION == "2026e"


def test_the_action_codes_are_those_of_the_standard_and_each_has_an_action():
    codes = Counter(r[2] for r in ps315_e11.ROWS) + Counter(r[3] for r in ps315_e11.PATTERN_ROWS)
    assert dict(codes) == CODE_COUNTS
    assert set(codes) <= set(ps315.ACTION_BY_CODE)


def test_the_builder_reads_the_layout_of_the_standards_table():
    header = "".join(f"<th>{h}</th>" for h in ["Attribute Name", "Tag", "Retd.", "IOD", "Basic Prof."] + ["o"] * 10)
    row = lambda name, tag, basic, mod="", desc="", chars="": (   # noqa: E731
        "<tr>" + "".join(f"<td><p>{c}</p></td>" for c in [name, tag, "N", "Y", basic, "", "", "", "", chars, "", mod, desc, "", ""]) + "</tr>")
    page = ("<html><body><table><tr><td>not the table</td></tr></table><table><tr>" + header + "</tr>"
            + row("Accession Number", "(0008,0050)", "Z") + row("Series Date", "(0008,0021)", "X/D", mod="C")
            + row("Overlay Data", "(60xx,3000)", "X") + "</table></body></html>")
    builder = _builder()
    rows = builder.read_rows(page)
    assert [r[0] for r in rows] == ["Accession Number", "Series Date", "Overlay Data"]
    namespace: dict = {}
    exec(builder.build(rows, "test", "2026-01-01"), namespace)
    assert namespace["ROWS"] == ((0x00080021, "Series Date", "X/D", "C", "", "", "N"),
                                 (0x00080050, "Accession Number", "Z", "", "", "", "N"))
    assert namespace["PATTERN_ROWS"] == (("60xx", "3000", "Overlay Data", "X", "", "", "", "N"),)


# --- the pipeline against every row --------------------------------------------------------------

@pytest.mark.parametrize("profile", ["basic", "utility"])
@pytest.mark.parametrize("nested", [False, True], ids=["top level", "inside a sequence"])
def test_no_row_of_table_e11_is_a_gap(profile, nested):
    results = ps315_check.run_check(deidentify, profile=profile, nested=nested)
    gaps = [(r["tag"], r["name"], r["code"], r["outcome"]) for r in results if not r["ok"]]
    assert gaps == []
    _, not_built = ps315_check.testable_rows()
    assert len(results) == ROWS_IN_THE_STANDARD - len(not_built)  # every row but the two the check cannot build


def test_the_rows_the_check_cannot_build_are_only_file_meta_and_directory_entries():
    _, not_built = ps315_check.testable_rows()
    assert sorted(hex(r[0]) for r in not_built) == ["0x20003", "0x41511"]   # (0002,0003) and (0004,1511)


def test_the_check_can_fail():
    """A pipeline that does nothing must be reported as having gaps, or the check proves nothing."""
    results = ps315_check.run_check(lambda ds, secret=None, profile="basic": None)
    summary = ps315_check.summarise(results)
    assert summary["gaps"] > 300
    assert any(r["name"] == "Clinical Trial Time Point ID" and not r["ok"] for r in results)


def test_each_outcome_is_judged_by_its_code():
    assert ps315_check.allowed_outcomes("X") == {"removed"}
    assert ps315_check.allowed_outcomes("Z") == {"removed", "emptied", "replaced"}
    assert ps315_check.allowed_outcomes("X/Z") == {"removed", "emptied", "replaced"}
    assert "kept" not in ps315_check.allowed_outcomes("X/Z/D") | ps315_check.allowed_outcomes("U")


def test_only_the_three_options_the_pipeline_uses_allow_a_value_to_stay():
    results = ps315_check.run_check(deidentify, profile="basic") + ps315_check.run_check(deidentify, profile="utility")
    reasons = {r["option"].split(":")[0] for r in results if r["option"]}
    assert reasons == {"modified dates option", "clean descriptors option", "retain patient characteristics option"}
    descriptors = {r["tag"] for r in results if r["option"] and r["option"].startswith("clean descriptors")}
    assert descriptors == {"(0008,1030)", "(0008,103E)", "(0018,1030)"}            # study, series, protocol
    basic_kept = {r["tag"] for r in ps315_check.run_check(deidentify, "basic") if r["option"] and "characteristics" in r["option"]}
    utility_kept = {r["tag"] for r in ps315_check.run_check(deidentify, "utility") if r["option"] and "characteristics" in r["option"]}
    assert basic_kept == set()                       # the option is not used: Patient's Sex (0010,0040) is emptied (Z)
    rows, _ = ps315_check.testable_rows()
    every_k_row = {f"({r[0] >> 16:04X},{r[0] & 0xFFFF:04X})" for r in rows if r[5] == "K"}
    assert utility_kept == every_k_row               # all of them, not a subset: PS3.15 E.3.7 says "shall be retained"
    assert {"(0010,0040)", "(0010,1010)", "(0010,1020)", "(0010,1030)"} <= utility_kept   # sex, age, size, weight


# --- the attributes that prompted the check ---------------------------------------------------------

def _dataset(**values) -> Dataset:
    ds = Dataset()
    ds.file_meta = FileMetaDataset()
    ds.SOPInstanceUID = "1.2.3.4.5.9"
    ds.PatientName = "Secret^Name"
    ds.PatientID = "MRN123"
    for key, value in values.items():
        setattr(ds, key, value)
    return ds


def test_clinical_trial_time_point_id_is_emptied_and_its_description_removed():
    ds = _dataset(ClinicalTrialTimePointID="TP-SECRET", ClinicalTrialTimePointDescription="visit for Secret",
                  ClinicalTrialSiteName="Hospital X", ClinicalTrialSubjectID="SUBJ-9", ClinicalTrialSponsorName="Sponsor")
    out = deidentify(ds, SECRET).dataset
    assert out.ClinicalTrialTimePointID == ""                       # (0012,0050) is Z
    assert "ClinicalTrialTimePointDescription" not in out           # (0012,0051) is X
    assert out.ClinicalTrialSiteName == "" and "TP-SECRET" not in str(out) and "SUBJ-9" not in str(out)


def test_an_attribute_the_table_removes_is_removed_inside_nested_sequences():
    inner = Dataset()
    inner.NetworkID = "hospital-net"                                # (0008,1000) X
    middle = Dataset()
    middle.ViewCodeSequence = Sequence([inner])
    ds = _dataset()
    ds.ViewCodeSequence = Sequence([middle])
    out = deidentify(ds, SECRET).dataset
    assert "NetworkID" not in out.ViewCodeSequence[0].ViewCodeSequence[0]


def test_dates_are_shifted_and_a_time_of_day_is_kept():
    ds = _dataset(SeriesDate="20200101", SeriesTime="101010", AcquisitionDateTime="20200101101010")
    out = deidentify(ds, SECRET).dataset
    assert out.SeriesDate != "20200101" and out.SeriesTime == "101010"
    assert out.AcquisitionDateTime.startswith("2") and out.AcquisitionDateTime != "20200101101010"
    assert out.AcquisitionDateTime[8:] == "101010"                  # the time part of a date-time is kept


def test_sop_class_uids_stay_and_other_class_uids_are_remapped():
    item = Dataset()
    item.ReferencedSOPClassUID = "1.2.840.10008.5.1.4.1.1.2"
    ds = _dataset(SOPClassUID="1.2.840.10008.5.1.4.1.1.2", ManufacturerDeviceClassUID="1.2.3.99.1")
    ds.ReferencedImageSequence = Sequence([item])
    out = deidentify(ds, SECRET).dataset
    assert out.SOPClassUID == "1.2.840.10008.5.1.4.1.1.2"
    assert out.ManufacturerDeviceClassUID != "1.2.3.99.1"            # (0018,100B) is U
    assert out.ReferencedImageSequence[0].ReferencedSOPClassUID == "1.2.840.10008.5.1.4.1.1.2"


def test_the_media_storage_uid_in_the_file_meta_follows_the_remapped_sop_instance_uid():
    ds = _dataset()
    out = deidentify(ds, SECRET).dataset
    assert out.SOPInstanceUID != "1.2.3.4.5.9"
    assert out.file_meta.MediaStorageSOPInstanceUID == out.SOPInstanceUID    # (0002,0003) is U


def test_a_dummy_value_has_the_vr_of_the_attribute():
    ds = _dataset(ClinicalTrialSponsorName="Sponsor", ClinicalTrialProtocolID="P-1")         # both D
    out = deidentify(ds, SECRET).dataset
    assert out.ClinicalTrialSponsorName == ps315.DUMMY_TEXT and out.ClinicalTrialProtocolID == ps315.DUMMY_TEXT


def test_the_basic_profile_empties_sex_and_drops_the_characteristics_the_utility_profile_keeps_all_of_them():
    ds = _dataset(PatientSex="F", PatientSize="1.7", PatientWeight="70", PatientBirthDate="19900101", StudyDate="20200101",
                  EthnicGroup="Sentinel", SmokingStatus="NO", PregnancyStatus=4, PatientSexNeutered="ALTERED")
    ds.PatientAge = "030Y"
    basic = deidentify(_copy(ds), SECRET, profile="basic").dataset
    utility = deidentify(_copy(ds), SECRET, profile="utility").dataset
    assert basic.PatientSex == ""                                    # (0010,0040) is Z; only the option allows keeping it
    for keyword in ("PatientSize", "PatientWeight", "PatientAge", "EthnicGroup", "SmokingStatus", "PregnancyStatus",
                    "PatientSexNeutered"):
        assert keyword not in basic or basic[keyword].value in ("", None), keyword
    assert utility.PatientSex == "F" and utility.PatientSize == "1.7" and utility.PatientWeight == "70"
    assert utility.PatientAge == "030Y"                              # rewritten from the dates
    assert utility.EthnicGroup == "Sentinel" and utility.SmokingStatus == "NO" and utility.PregnancyStatus == 4
    assert utility.PatientSexNeutered == "ALTERED"                   # all K rows, not a subset


# --- the declaration of what was done (PS3.15 E.1.1) ---------------------------------------------------

EXPECTED_DECLARATION = [("113100", "DCM", "Basic Application Confidentiality Profile"),
                        ("113105", "DCM", "Clean Descriptors Option"),
                        ("113107", "DCM", "Retain Longitudinal Temporal Information Modified Dates Option"),
                        ("113108", "DCM", "Retain Patient Characteristics Option")]   # CID 7050 in PS3.16


@pytest.mark.parametrize("profile", ["basic", "utility"])
def test_the_output_declares_the_profile_and_every_option_used(profile):
    out = deidentify(_dataset(), SECRET, profile=profile).dataset
    assert out.PatientIdentityRemoved == "YES"
    declared = [(i.CodeValue, i.CodingSchemeDesignator, i.CodeMeaning) for i in out.DeidentificationMethodCodeSequence]
    # 113108 only where the characteristics are kept: the utility profile
    assert declared == (EXPECTED_DECLARATION if profile == "utility" else EXPECTED_DECLARATION[:3])


def test_an_earlier_declaration_in_the_input_is_replaced_not_added_to():
    old = Dataset()
    old.CodeValue, old.CodingSchemeDesignator, old.CodeMeaning = "113101", "DCM", "Clean Pixel Data Option"
    ds = _dataset()
    ds.DeidentificationMethodCodeSequence = Sequence([old])
    out = deidentify(ds, SECRET).dataset
    assert [i.CodeValue for i in out.DeidentificationMethodCodeSequence] == ["113100", "113105", "113107"]


def test_the_declared_options_are_exactly_the_options_the_table_check_allows():
    results = ps315_check.run_check(deidentify, "basic") + ps315_check.run_check(deidentify, "utility")
    used = {r["option"].split(":")[0] for r in results if r["option"]}
    declared = {meaning for _value, meaning in ps315.DEIDENTIFICATION_METHOD_CODES[1:]}
    assert used == {"modified dates option", "clean descriptors option", "retain patient characteristics option"}
    assert declared == {"Retain Longitudinal Temporal Information Modified Dates Option", "Clean Descriptors Option",
                        "Retain Patient Characteristics Option"}
    assert ps315.DEIDENTIFICATION_METHOD_CODES[0] == ("113100", "Basic Application Confidentiality Profile")
    # each profile declares an option exactly when the check shows it using that option
    for profile, options in (("basic", {"modified dates option", "clean descriptors option"}),
                             ("utility", {"modified dates option", "clean descriptors option", "retain patient characteristics option"})):
        used_here = {r["option"].split(":")[0] for r in ps315_check.run_check(deidentify, profile) if r["option"]}
        assert used_here == options


def _copy(ds):
    import copy
    return copy.deepcopy(ds)
