from dicom_midi_ml import matching


def test_surname_matches_as_substring():
    assert matching.matches(["SANCHEZ", "TIMOTHY"], ["SANCHEZ^TIMOTHY", "SANCHEZ"])


def test_dotted_dates_match_header_yyyymmdd_in_both_orders():
    assert matching.matches(["DOB:", "07.01.1972"], ["19720701"])  # dd.mm.yyyy
    assert matching.matches(["DOB:", "01.30.1968"], ["19680130"])  # mm.dd.yyyy
    assert matching.matches(["2018-08-05"], ["20180805"])


def test_unrelated_text_does_not_match():
    assert not matching.matches(["PORTABLE", "SEMI-ERECT", "TJN"], ["19530624", "NATHANIEL", "SIMPSON"])


def test_short_identifier_needs_whole_token():
    assert matching.matches(["ID", "AB12", "x"], ["AB12"])
    assert not matching.matches(["XAB12Y"], ["AB12"])


def test_invalid_dates_are_ignored():
    assert matching.dates_in("99.99.2020") == set()


def test_revision1_names_and_punctuation():
    from dicom_midi_ml.matching import matches
    assert matches(["Smith", "John"], ["SMITH^JOHN"])          # split at ^, case ignored
    assert matches(["SMITH-JOHN"], ["SMITH^JOHN"])             # punctuation ignored
    assert matches(["MRN 123-4567"], ["MRN1234567"])           # spaces and hyphens ignored for long ids
    assert not matches(["SMITHS"], ["JOHN"])                    # short ids still need a whole token
    assert not matches(["HELLO"], ["SMITH^JOHN"])
