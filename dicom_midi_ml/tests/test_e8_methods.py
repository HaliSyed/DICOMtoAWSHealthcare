from dicom_midi_ml import e8_methods as m


def test_method6_adds_detector_in_blind_modalities_only():
    d = m.decide(False, "DX", ["PORTABLE"], ["12345678"])
    assert d[6] and not d[1] and d[2] and not d[3]
    d = m.decide(False, "US", ["PORTABLE"], [])
    assert not d[6] and d[2]
    assert m.decide(True, "US", [], [])[6]


def test_method3_uses_date_conversion():
    assert m.decide(False, "CR", ["DOB:", "07.01.1972"], ["19720701"])[3]


def test_wilson_bounds():
    lo, hi = m.wilson(0, 100)
    assert lo == 0.0 and 0.03 < hi < 0.05
    assert m.wilson(5, 0)[0] != m.wilson(5, 0)[0]  # nan


def test_summarise_primary_comparison():
    rows = [{"leaking": True, "patient": f"p{i}", "decisions": {1: i < 2, 6: i < 30, 2: True, 3: False, 4: None, 5: None}} for i in range(35)]
    rows += [{"leaking": False, "patient": f"p{i % 100}", "decisions": {1: False, 6: i < 13, 2: True, 3: False, 4: None, 5: None}} for i in range(1000)]
    s = m.summarise(rows)
    assert s["primary"]["diff_points"] > 70 and s["primary"]["meets_X"]
    assert s["primary"]["clean_share_method6"] == 0.013 and s["primary"]["meets_C"] and s["primary"]["method6_better"]
    assert s["methods"][4]["leaking_held_back"][1] == 0


def test_rows_without_a_patient_key_are_refused():
    import pytest
    with pytest.raises(ValueError, match="patient"):
        m.summarise([{"leaking": True, "decisions": {k: True for k in range(1, 7)}}])


def test_intervals_resample_patients_not_files():
    """40 leaking files: caught by method 6 in 20 of them. If the 40 files are 40 patients the interval is narrower than if they
    are 4 patients with 10 files each that are all caught or all missed."""
    def rows(patient_of):
        return [{"leaking": True, "patient": patient_of(i), "decisions": {1: False, 2: True, 3: False, 4: None, 5: None, 6: i < 20}} for i in range(40)]
    one_each = m.summarise(rows(lambda i: f"p{i}"))["primary"]
    clustered = m.summarise(rows(lambda i: f"p{i // 10}"))["primary"]
    assert one_each["diff_points"] == clustered["diff_points"] == 50.0
    width = lambda p: p["ci95"][1] - p["ci95"][0]
    assert width(clustered) > 1.5 * width(one_each)
    s = m.summarise(rows(lambda i: f"p{i // 10}"))
    assert s["intervals"]["patients"] == 4 and s["intervals"]["patients_with_leaking_files"] == 4 and s["intervals"]["resamples"] == 2000


def test_exact_interval():
    lo, hi = m.exact_interval(0, 27)
    assert lo == 0.0 and abs(hi - 0.1277) < 0.0005      # 1 - 0.025 ** (1 / 27)
    lo, hi = m.exact_interval(27, 27)
    assert hi == 1.0 and abs(lo - 0.8723) < 0.0005
    lo, hi = m.exact_interval(5, 10)
    assert abs(lo - 0.1871) < 0.0005 and abs(hi - 0.8129) < 0.0005
