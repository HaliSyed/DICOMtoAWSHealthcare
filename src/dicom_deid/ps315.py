"""Rules taken from DICOM PS3.15 Table E.1-1 (Attribute Confidentiality Profiles).

The table is data (`ps315_e11.ROWS`, built from the standard's own page). Every attribute in it is treated by the
action its Basic Application Level Confidentiality Profile code gives, at every level of a dataset:

    X          remove
    Z          empty (zero length)
    D          replace with a dummy value of the right VR
    U          a UID: remapped by the UID rule of the pipeline (sequences are searched for UIDs)
    X/Z        empty (Z): the attribute may be Type 2 in an IOD, where it must stay present
    X/D        remove
    X/Z/D      remove
    Z/D        empty
    X/Z/U*     UIDs inside are remapped, as for U

Three options of the standard are used on purpose, and the attributes they cover are not touched here:

* Retain Longitudinal Temporal Information Modified Dates Option: dates and date-times (DA, DT) are shifted by the
  per-patient offset in `dicom_deid`; a time of day (TM) carries no calendar date and is kept.
* Clean Descriptors Option: the three descriptions below are kept with names and dates redacted from the text.
* Retain Patient Characteristics Option: the patient's sex is kept; the utility profile also keeps age, size and weight.

`ps315_check` runs the pipeline on a dataset that carries every row and checks each outcome against its code.
"""

from pydicom.dataset import Dataset
from pydicom.sequence import Sequence
from pydicom.tag import Tag

from . import ps315_e11

CLEANED_DESCRIPTORS = frozenset({(0x0008, 0x1030), (0x0008, 0x103E), (0x0018, 0x1030)})  # study, series, protocol
KEPT_CHARACTERISTICS = frozenset({(0x0010, 0x0040)})  # patient's sex
UTILITY_CHARACTERISTICS = frozenset({(0x0010, 0x1010), (0x0010, 0x1020), (0x0010, 0x1030)})  # age, size, weight
DATE_TIME_VRS = ("DA", "DT", "TM")

ACTION_BY_CODE = {"X": "remove", "Z": "empty", "D": "dummy", "U": "uid", "X/Z": "empty", "X/D": "remove",
                  "X/Z/D": "remove", "Z/D": "empty", "X/Z/U*": "uid"}

# What the output declares in De-identification Method Code Sequence (0012,0064), as PS3.15 E.1.1 requires: the profile and
# every option used. The code values and meanings are those of CID 7050 (De-identification Method) in PS3.16, scheme DCM.
DEIDENTIFICATION_METHOD_CODES = (
    ("113100", "Basic Application Confidentiality Profile"),
    ("113105", "Clean Descriptors Option"),
    ("113107", "Retain Longitudinal Temporal Information Modified Dates Option"),
    ("113108", "Retain Patient Characteristics Option"),
)


def method_code_sequence() -> Sequence:
    """The items of De-identification Method Code Sequence for this pipeline (both profiles use the same options)."""
    items = []
    for value, meaning in DEIDENTIFICATION_METHOD_CODES:
        item = Dataset()
        item.CodeValue = value
        item.CodingSchemeDesignator = "DCM"
        item.CodeMeaning = meaning
        items.append(item)
    return Sequence(items)


DUMMY_TEXT = "ANONYMIZED"
TEXT_VRS = {"AE", "CS", "LO", "LT", "SH", "ST", "UC", "UT"}
NUMBER_STRING_VRS = {"DS": "0", "IS": "0"}
NUMBER_VRS = {"SL", "SS", "SV", "UL", "US", "UV"}
FLOAT_VRS = {"FD", "FL"}


def _build_rules() -> dict[Tag, tuple[str, str]]:
    rules = {}
    for tag, _name, basic, modified, _descriptor, _characteristic, _retired in ps315_e11.ROWS:
        if tag >> 16 in (0x0002, 0x0004):  # file meta information and directory records are not dataset attributes
            continue
        rules[Tag(tag)] = (ACTION_BY_CODE[basic], modified)
    return rules


RULES = _build_rules()


def dummy_value(elem):
    """A non-empty value of the element's VR, or None when no neutral dummy exists (the element is then emptied)."""
    vr = elem.VR
    if vr in TEXT_VRS:
        return DUMMY_TEXT
    if vr in NUMBER_STRING_VRS:
        return NUMBER_STRING_VRS[vr]
    if vr in NUMBER_VRS:
        return 0
    if vr in FLOAT_VRS:
        return 0.0
    if vr == "TM":
        return "000000"
    if vr == "AS":
        return "000D"
    return None


def apply_table(ds: Dataset, actions, keep_characteristics: frozenset = KEPT_CHARACTERISTICS) -> None:
    """Apply Table E.1-1 to `ds` and to every sequence item inside it. `actions` counts what was done."""
    for elem in list(ds):
        tag = elem.tag
        rule = RULES.get(tag)
        pair = (tag.group, tag.element)
        if rule is not None and pair not in CLEANED_DESCRIPTORS and pair not in keep_characteristics:
            action, modified = rule
            if modified == "C" and elem.VR in DATE_TIME_VRS:
                pass  # modified dates option: DA and DT are shifted elsewhere, a time of day is kept
            elif action == "remove":
                del ds[tag]
                actions["table_removed"] += 1
                continue
            elif action == "empty":
                _empty(elem)
                actions["table_emptied"] += 1
            elif action == "dummy":
                dummy = dummy_value(elem)
                if dummy is None:
                    _empty(elem)
                else:
                    elem.value = dummy
                actions["table_replaced"] += 1
        if elem.VR == "SQ":
            for item in elem.value:
                apply_table(item, actions, keep_characteristics)


def _empty(elem) -> None:
    if elem.VR == "SQ":
        elem.value = []
    elif elem.VR in TEXT_VRS | {"PN", "DA", "DT", "TM", "AS", "DS", "IS", "UI", "UR"}:
        elem.value = ""
    else:
        elem.value = None
