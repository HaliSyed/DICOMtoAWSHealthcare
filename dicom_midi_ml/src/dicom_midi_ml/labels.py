"""E9 age labels under the three conditions, produced by the pipeline's own functions (addendum 3.2).

For each subject a minimal dataset with birth date and study date is built. The exact age comes from the pipeline's `age_at`, the basic-profile
label from `age_band` (converted to the band midpoint), and the utility-profile label from the pipeline's `_utility_age` (read back as years).
"""

from __future__ import annotations

from datetime import date

from dicom_deid.dicom_deid import _utility_age
from dicom_deid.pseudonym import age_at, age_band
from pydicom.dataset import Dataset


def _dataset(birth: date, study: date) -> Dataset:
    ds = Dataset()
    ds.PatientBirthDate = birth.strftime("%Y%m%d")
    ds.StudyDate = study.strftime("%Y%m%d")
    return ds


def band_midpoint(band: str) -> float:
    """Midpoint of a band such as '30-39' (34.5 would be the strict centre; the protocol uses start + 5, so 35)."""
    if band == "unknown":
        raise ValueError("unknown age band")
    if band == "90+":
        return 90.0
    start = int(band.split("-")[0])
    return float(start + 5)


def utility_years(age_str: str) -> float:
    """Read a DICOM Age String (e.g. '039Y') back as years; months, weeks and days are converted."""
    n, unit = int(age_str[:3]), age_str[3]
    return {"Y": float(n), "M": n / 12.0, "W": n / 52.1775, "D": n / 365.25}[unit]


def labels(birth: date, study: date) -> dict[str, float]:
    exact = age_at(birth, study)
    ds = _dataset(birth, study)
    return {
        "exact": float(exact),
        "basic": band_midpoint(age_band(exact)),
        "utility": utility_years(_utility_age(ds)),
    }
