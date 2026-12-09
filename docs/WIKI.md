# Project wiki

A one-stop guide to DICOMtoAWSHealthcare: what it does, how the code is laid out, how the study is run and how to work
in the repository. The README is the front door; this page connects the pieces. Everything here is also written down in
more detail in [README.md](../README.md), [docs/protocol.md](protocol.md), [docs/results_schema.md](results_schema.md),
[docs/midi_b.md](midi_b.md) and [TESTING.md](../TESTING.md). Every test and experiment is listed on one page in
[docs/tests_overview.md](tests_overview.md).

## 1. What this project is

A Python pipeline that reads DICOM files, removes patient identifiers, checks its own output with a separate verifier, and
holds back any file it cannot clear. Around it sits a pre-registered evaluation of how well that works, called E1 to E7.

The pipeline is a research tool. It is not clinically validated and it makes no claim of regulatory compliance. The
compliance notes in the README explain how the design relates to UAE law, the GDPR and HIPAA, including where it falls
short.

## 2. Map of the repository

| Where | What is in it |
|---|---|
| `src/dicom_deid/` | The pipeline: pseudonyms, de-identification rules, the verifier, reading DICOM, the database, the command line |
| `experiments/` | One script per experiment (E1 to E7), the synthetic cohort generator and shared helpers (`common.py`) |
| `tests/` | The pytest suite; every experiment script has tests that use only small made-up files |
| `docs/` | The frozen protocol, the results schema, the MIDI-B guide, the tests overview and this page |
| `tools/` | `sync_to_main.py`: runs the tests and a secret scan, pushes a branch and opens its pull request |
| `scripts/` | Workshop demos and `leak_scan.py`, an independent check of the pipeline's output |
| `AWS-Managed-Healthcare/` | The setup guide for the AWS-managed path |
| `data/` | A few synthetic CSV files that are tracked; everything else generated locally is git-ignored |
| `TESTING.md` | The test report: every test, what it proves, the defects found and fixed, and what is not tested |

## 3. How a file moves through the pipeline

1. **Read.** DICOM files are found and read, including compressed multi-frame images.
2. **De-identify.** Private tags, overlays and curves are removed. Listed attributes are removed or emptied. Generic rules
   then catch what nobody listed: person names are emptied, dates are shifted by a per-patient offset, and UIDs are
   remapped. The patient becomes a keyed token (HMAC-SHA256).
3. **Verify.** A separate scan looks through every element, nested sequences and private tags included, for identifiers
   taken from the original file. It does not trust the rules.
4. **Quarantine.** A file that fails the scan, or whose pixels may carry burned-in text, is held back and not released.
5. **Store and audit.** Every decision is recorded in a relational database with an audit log.

Pixel data is not inspected. Images that may carry burned-in text are flagged and quarantined instead.

## 4. The two profiles

| Profile | Age | Size and weight |
|---|---|---|
| `basic` (default) | 10-year band only | removed |
| `utility` | exact age in the finest DICOM unit, capped at 90 years (`090Y`) | kept |

Both profiles give identical tokens, UIDs and date shifts, so their outputs stay linkable. The utility profile makes
records easier to single out, so use it only where that risk has been assessed. Neither profile is designed to meet the
HIPAA Safe Harbor method: both keep shifted dates, and the utility profile keeps exact ages under 90.

## 5. The study (E1 to E7)

The protocol fixes every experiment before it is run, and reports the primary metric whatever its value. No success
thresholds are set.

| Experiment | Question | Primary metric |
|---|---|---|
| E1 | How well does the pipeline remove patient data on the public MIDI-B benchmark? | Pass rate per MIDI-B category, scored by the benchmark's own script |
| E2(a) | When the rules miss something on MIDI-B, does quarantine stop the file? | Share of leaking files that were quarantined (and the share of other files quarantined anyway) |
| E2(b) | Does the verifier find identifiers planted in four places the rules do not look? | Verifier sensitivity per location |
| E3 | Does each patient keep one token, and do the gaps between a patient's studies survive date shifting? | Linkage, collisions and interval changes |
| E4 | How often, and why, is a file quarantined? | Quarantine rate per modality and per reason |
| E5 | Do two clinicians agree on which removed attributes matter? | Cohen's kappa, with a weighted kappa and 95% bootstrap intervals |
| E6 | How fast is the pipeline? | Files per second, median of 5 runs |
| E7 | How much age accuracy does each profile give up, and how unique do records stay? | Age error and share of unique records, per profile |

Proportions come with counts, denominators and 95% Wilson intervals. Files from one patient are not independent, so
file-level results are also given per patient where the data allows.

**Data.** MIDI-B has a Validation and a Test split. The pipeline is developed on Validation only. Test is run once, after
development has stopped. The synthetic cohort is built from a fixed seed. Hospital files may be used on site under the
rules in section 2.0 of the protocol, and no hospital data ever enters the repository.

## 6. How the study is run

- **The protocol is frozen.** It was released as v0.2.0. It changes only through a dated entry under "Deviations from this
  protocol", which says what changed, why and which results it affects.
- **The Test set is used once.** MIDI-B Test is run a single time, after development has stopped, and no rule changes
  after its results are seen (protocol, section 2.1). A technical failure and its re-run are reported as a deviation.
- **Official runs.** An official run happens once, from a merged commit, with its output kept outside the tracked tree.
  Each run writes a `run.json` with the commit, the seed, a hash of the input files and the environment, so any number can
  be traced to the code and data that produced it.
- **AWS.** Only the MIDI-B scoring (E1, with E2(a) and E4) runs on AWS, on public data only. What is there, each
  upload and each session are listed in [aws_runs.md](aws_runs.md).
- **Review.** Every change goes in through a pull request. The main branch is protected and needs one approving review.
- **Scripts before results.** Each experiment script is reviewed and merged with tests that use only small made-up files,
  and an official run starts only after that merge.

## 7. Working in the repository

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt   # the package (editable) plus the test extras
pytest                            # fully offline
```

Python 3.10 or newer is required. The pinned environment in `requirements-lock.txt` and CI use 3.11 and 3.12.

If you keep more than one checkout of the repository, the editable install points at only one of them. Run
`PYTHONPATH=src pytest` so the tests use the code of the checkout you are standing in.

To send a change: commit on a branch, then run `python tools/sync_to_main.py --title "Short summary"`. It runs the tests and
a secret scan, pushes the branch and opens the pull request for review.

Experiment scripts are run as `python experiments/<script>.py`; each one documents its options in its docstring. Result
files follow [docs/results_schema.md](results_schema.md).

## 8. Data and privacy rules

- Everything tracked in the repository is synthetic or public. Do not put real patient data in the repository, in a fork,
  or in an issue or pull request.
- Real patient data is never committed, uploaded to a public service or archived with a release. Folders that hold local
  data are kept out of git.
- Do not commit `.env` files, keys or personal contact details.
- The published protocol records the scope of any hospital approval. The approval documents themselves are not part of the
  repository.

## 9. Standards and references

- DICOM PS3.15, Annex E: Attribute Confidentiality Profiles, including the Basic Application Level Confidentiality Profile.
  https://dicom.nema.org/medical/dicom/current/output/chtml/part15/chapter_E.html
- Rutherford et al., *Medical Image De-Identification Resources: Synthetic DICOM Data and Tools for Validation*
  (MIDI-B), arXiv:2508.01889.
- 45 CFR 164.514(b): the HIPAA expert determination and Safe Harbor methods.
- Aryanto, Oudkerk and van Ooijen, *Free DICOM de-identification tools in clinical research: functioning and safety of
  patient privacy*, European Radiology 2015;25(12):3685-3695.

## 10. Glossary

| Term | Meaning |
|---|---|
| DICOM | The standard file format for medical images and their metadata |
| PHI | Protected health information: anything that identifies a patient |
| Token | The keyed pseudonym that replaces a patient's name and ID |
| Date shift | A per-patient offset, in whole weeks, applied to every date so gaps between studies stay exact |
| Quarantine | Holding a file back because the verifier found a residual identifier or the pixels may carry text |
| Verifier | The separate scan that re-reads every output for identifiers taken from the original file |
| MIDI-B | A public benchmark of synthetic DICOM with planted identifiers, an answer key and a scoring script |
| Validation and Test | MIDI-B's two splits. Validation is for development and may be run often; Test is run once, after development stops |
| Synthetic data | Made-up records that belong to no real person; the test files and the cohort are generated from fixed seeds |
| Released | A file that passed every check and is written to the output folder |
| Residual identifier | A value from the original file that the verifier still finds in the output; the file is quarantined |
| Burned-in text risk | Text may be drawn into the image pixels (typical of ultrasound), which header changes cannot remove; the file is quarantined |
| Check | One item the MIDI-B scorer tests, such as "this attribute was removed"; results are grouped by the rule set behind them |
| DICOM, HIPAA and TCIA categories | The three rule sets MIDI-B scores against: the DICOM standard's de-identification table, the HIPAA Safe Harbor identifiers, and the stricter TCIA policy |
| HIPAA-A to HIPAA-R | Safe Harbor identifier types by letter, e.g. A names, B geographic data, C dates, D phone numbers, G Social Security numbers, H medical record numbers, R other unique numbers |
| TCIA-PTKB-K | Private (manufacturer) attributes that TCIA's policy allows to be kept; the basic profile removes all private attributes, so it fails these checks by design |
| Leaking file | A MIDI-B file where at least one identifier the answer key says to remove or change is still in the output (E2(a)) |
| Profile | A set of de-identification rules: basic keeps the least; utility also keeps exact age, size and weight |
| Wilson interval | A confidence interval for a proportion that behaves well for small counts and values near 0 or 1 |
| Cohen's kappa | Agreement between two raters beyond what chance would give; the weighted form counts near misses as smaller disagreements |
| Deviation | A dated entry in the protocol recording any change made after the freeze |

## 11. How to cite

Cite the concept DOI for the software in general, or a version DOI for the exact release used.

- All versions: https://doi.org/10.5281/zenodo.24508517
- v0.3.0 (development complete): https://doi.org/10.5281/zenodo.24782506
- v0.2.0 (protocol frozen): https://doi.org/10.5281/zenodo.24649900
- v0.1.0: https://doi.org/10.5281/zenodo.24508518
- Paper, version 2 (latest), a preprint (not peer reviewed): https://doi.org/10.5281/zenodo.24899378
- Paper, version 1, a preprint: https://doi.org/10.5281/zenodo.24713147

The authors and the study team are listed in the README. The software is released under the MIT licence.
