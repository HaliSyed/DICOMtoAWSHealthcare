# Testing Report: Phase 0

**Date:** 2026-09-30 (updated 2026-11-26: utility age capped at 090Y; 2026-11-25: PatientAge units fix, pinned dependencies, CI, `basic`/`utility` profiles, experiment cohort generator)
**Scope:** **Path A** (the manual Python pipeline): DICOM read (including compressed multi-frame) → extract → de-identify → verify → local DB, plus the workshop scripts (Demo 1 CSV table, Demo 2 referral letters). **Path B** (AWS-managed, see [AWS-Managed-Healthcare](AWS-Managed-Healthcare/README.md)) has no tests yet; its infrastructure code comes next.
**Result:** ✅ **75 / 75 automated tests passed.** Manual end-to-end and leak-scan checks also passed. **PostgreSQL 18.0 was tested** on a local server (see [3.9](#39-postgresql-testspostgrespy)); the PostgreSQL test is skipped unless `DEID_TEST_POSTGRES_URL` is set, so the standard run shows 75 passed, 1 skipped.

All data used in testing is synthetic (Faker, fixed seeds) or comes from public
sources: the sample files that ship with pydicom, and the five Rubo Medical demo
files in `tests/data/dicom/`. No real patient data was used.

---

## 1. Test environment

This section lists every component the tests ran on, what it is for, and where
this project uses it. Anything marked *planned* is not in the code yet.

### 1.1 Platform

| Item | Version tested | What it is | Purpose in this project |
|---|---|---|---|
| **OS** | Windows 10 Pro 10.0.19045 | Operating system of the test machine | The only OS tested locally. The code has no Windows-specific parts (it uses `pathlib` for all paths). A GitHub Actions matrix (Ubuntu, macOS, Windows × Python 3.11, 3.12) runs on every push and PR (`.github/workflows/tests.yml`). First full green run: 2026-11-24, commit `2af77c0` (PR #7), all 6 jobs passed. |
| **Python** | 3.11.9 (minimum 3.10) | The programming language and interpreter | Runs all code. 3.10+ is required because the code uses modern type hints such as `str \| None`. |
| **SQLite** | 3.45.1 (via Python's built-in `sqlite3` module) | A file-based SQL database engine that needs no server | **The Phase 0 local database** (`data/db/deid.sqlite`). It stores patients, studies, series, instances and the audit log. It was chosen for Phase 0 because it needs no install and works offline, e.g. in a workshop room. PostgreSQL replaces it in Phase 1 without code changes. |

### 1.2 Core libraries (installed with the package)

These are declared under `dependencies` in `pyproject.toml`, so every install gets them.

| Library | Version tested | What it is | Purpose in this project | Used in |
|---|---|---|---|---|
| **pydicom** | 3.0.2 | The standard Python library for reading, editing and writing DICOM files | **The core of the pipeline.** It reads DICOM files (any transfer syntax, including compressed, without decoding pixels) and walks every element, including nested sequences. It edits, removes and empties tags, removes private tags, writes the de-identified file with correct file meta, and exports the header as DICOM JSON. Its bundled sample files (`pydicom.data`) are also the real-vendor test set. | `dicom_deid.py`, `verify.py`, `reader.py`, `pipeline.py`, `synthetic.py`, `leak_scan.py`, tests |
| **SQLAlchemy** | 2.1.1 | A database toolkit and ORM (object-relational mapper) for Python | Defines the tables as Python classes and runs all inserts and queries. It also creates the schema and turns on SQLite foreign keys. **Its main job is database portability:** the same code runs on SQLite now and PostgreSQL in Phase 1 by changing only `DATABASE_URL`, and the JSON column becomes JSONB on PostgreSQL automatically. | `db.py`, `pipeline.py`, tests |
| **numpy** | 2.4.6 | The standard array library for numerical Python | Holds decoded image frames as arrays. pydicom needs it to decode pixel data, and the loader uses it for display scaling (8-bit conversion, windowing). | `loader.py`, tests |
| **Pillow** | 12.3.0 | The standard Python imaging library | pydicom's decoder for **JPEG Baseline** and **JPEG 2000** pixel data (the supplied angiography files are JPEG Baseline), and the PNG writer for `export_png` / `dicom-deid inspect --export-png`. | `loader.py` (via pydicom), tests |
| **Faker** | 40.40.0 | A generator of realistic fake data (names, addresses, phone numbers, dates) | Produces **all synthetic PHI** used in tests: patient and physician names, addresses and phone numbers. It runs with fixed seeds, so outputs are repeatable. This lets the project test de-identification without any real patient data. Note that name lists can change between Faker versions. | `synthetic.py`, `generate_synthetic_data.py`, `generate_referral_letters.py` |

### 1.3 Optional libraries (installed as extras)

Extras are declared under `optional-dependencies` in `pyproject.toml`. `requirements.txt` installs `aws`, `dev` and `experiments`.

| Library | Version tested | Extra | What it is | Purpose in this project |
|---|---|---|---|---|
| **pytest** | 9.1.1 | `dev` | Python's most widely used test framework | Runs the 75 automated tests. It provides temporary folders (so tests never touch your real `data/`), shared fixtures (a synthetic DICOM set generated once per test run) and parametrised tests (one test run against 4 vendor files). |
| **boto3** (+ botocore) | 1.43.105 | `aws` | The official AWS SDK for Python | Makes the Amazon Comprehend Medical `DetectPHI` call in `scripts/deidentify_with_comprehend_medical.py`. It is installed but **not exercised in testing**, since that needs AWS credentials. In Phase 1+ it will also be used for S3, AWS HealthImaging, Secrets Manager/KMS and Textract. |
| **psutil** | 7.2.2 | `experiments` | A cross-platform library for process and system information | Measures peak memory (resident set size) in experiment E6, the same way on Linux, macOS and Windows. Experiment-only: the pipeline itself does not import it. |
| **psycopg** 3 | 3.3.9 | `postgres` | The PostgreSQL driver for Python | Lets SQLAlchemy talk to PostgreSQL (`DATABASE_URL=postgresql+psycopg://…`). Tested against a local PostgreSQL 18.0 server, see section 3.9. |

### 1.4 Build and install tooling

| Tool | Version | Purpose |
|---|---|---|
| **pip** | 26.2.1 | Installs the package and its dependencies from `requirements.txt` |
| **`requirements-lock.txt`** | — | A pip constraints file with the exact version of every dependency the suite was verified with (Python 3.11). `requirements.txt` applies it, so local installs and CI resolve the same versions. `pyproject.toml` keeps the looser supported ranges. |
| **GitHub Actions** | `actions/checkout@v4`, `actions/setup-python@v5` | Continuous integration (`.github/workflows/tests.yml`): pinned install, `pytest`, then synth → ingest → leak scan, on Ubuntu, macOS and Windows with Python 3.11 and 3.12 |
| **setuptools** | ≥ 68 (fetched automatically at build time) | Builds the `dicom_deid` package from `pyproject.toml` and creates the `dicom-deid` command |
| **venv** | built into Python | Keeps this project's libraries in an isolated environment (`venv/`, git-ignored) |

### 1.5 Python standard library modules used

These ship with Python, so there is nothing to install. The security-relevant
ones are listed first.

| Module | Purpose in this project |
|---|---|
| `hmac`, `hashlib` | **Pseudonymisation.** HMAC-SHA256 keyed with `DEID_SECRET` generates patient and accession tokens, remapped UIDs and date-shift offsets. SHA-256 also gives the file fingerprints used in the audit log and the `instances` table. |
| `re` | Regex redaction of free text (names, dates, phone numbers, addresses) and the verifier's whole-word identifier matching |
| `uuid` | Builds valid `2.25.*` DICOM UIDs from HMAC output, and generates a unique `run_id` per ingest |
| `datetime` | Date shifting, age-at-study calculation, audit timestamps (UTC) |
| `pathlib`, `io` | Cross-platform file paths; writing DICOM to memory before saving (so the file hash is computed on exactly what is written) |
| `argparse` | Command-line options for `dicom-deid` and all scripts |
| `csv`, `json` | Demo 1 CSV input/output; JSON output of `ingest` and `report` |
| `random` | Seeded randomness for the synthetic generators (repeatable output) |
| `dataclasses`, `collections` | The `DeidResult` and `IngestSummary` result objects; counting de-identification actions |
| `os`, `warnings`, `sys` | Reading environment variables; warning when the development secret is in use; script exit codes |
| `subprocess` | Tests run the workshop scripts exactly as a user would, as separate processes |

### 1.6 Planned for later phases (not in the code yet)

| Library / tool | Phase | Purpose |
|---|---|---|
| **PostgreSQL 16** + psycopg | 1 | Production database: concurrency, roles, row-level security, encryption, backups |
| **pylibjpeg** (+ plugins) | 1 | Decode JPEG Extended / Lossless / JPEG-LS, which Pillow cannot (currently reported as not decodable) |
| **Alembic** | 1 | Database schema migrations (replaces `create_all`) |
| **pynetdicom** | 1 | Receive images directly from PACS/modalities over the DICOM network protocol (C-STORE SCP) |
| **hl7apy** or **python-hl7** | 1 | Parse HL7 v2 messages (ADT, ORM/OMI, ORU) so they can be de-identified and linked to DICOM studies |
| OCR (Amazon Textract / Rekognition, or Tesseract via `pytesseract` for on-premises data) on frames from `loader.iter_frames` | 1 | Find and mask burned-in text in quarantined ultrasound and screenshot images |
| Defacing tool (e.g. `pydeface`) | 1 | Remove facial features from head CT/MR volumes |
| **fhir.resources** | 2 | Python FHIR R4 models for building and validating `Patient`, `ImagingStudy`, `DiagnosticReport`, etc. |
| **HAPI FHIR JPA server** (or AWS HealthLake) | 2 | The FHIR server itself (a Java service running on PostgreSQL), subject to UAE data-residency checks |
| **pgvector** | Later | Vector similarity search inside PostgreSQL, only once the AI phase produces image embeddings |

## 2. How to reproduce

```bash
pip install -r requirements.txt

# Automated suite
pytest -v

# Manual end-to-end run (same as README Quick Start) + leak scan
dicom-deid synth
dicom-deid ingest
dicom-deid report
python scripts/leak_scan.py

# Read the committed sample files (no identifying values are printed)
dicom-deid inspect tests/data/dicom
```

### 2.1 Testing with additional public DICOM files

DICOM test data must come from **public repositories** (sources are listed in the
[README](README.md#getting-dicom-test-data-public-sources)). Never use hospital or
patient exports.

```bash
# 1. download into data/incoming/ (git-ignored as a whole folder, including extension-less DICOM files)
# 2. vet the files
dicom-deid inspect data/incoming
dicom-deid ingest --src data/incoming
python scripts/leak_scan.py --raw data/incoming     # must report 0 leaks
# 3. the test suite decodes every frame of each DICOM file found there
pytest
```

A file only moves into `tests/data/dicom/` (published) when it is small, public
and redistributable, and its source is recorded in section 4.4.

---

## 3. Automated tests (pytest)

```text
75 passed, 1 warning
```

The single warning is expected. pydicom complains about the deliberately truncated file used in `test_corrupt_file_is_recorded_and_run_continues`.

### 3.1 Pseudonymisation: `tests/test_pseudonym.py`

| # | Test | What it proves | Result |
|---|---|---|---|
| 1 | `test_patient_token_is_deterministic_and_keyed` | The same MRN gives the same token. A different MRN, or a different secret key, gives a different token. The token does not contain the MRN digits. | ✅ PASS |
| 2 | `test_date_shift_whole_weeks_never_zero` | Over 500 patients, every shift is a whole number of weeks, never zero, within ±26 weeks, and both directions occur | ✅ PASS |
| 3 | `test_remapped_uid_is_valid_and_stable` | Remapped UIDs are deterministic, start with `2.25.`, are ≤ 64 chars and digits-only (valid DICOM UI) | ✅ PASS |
| 4 | `test_age_and_bands` | Age is correct around birthdays; bands `0-9`, `40-49`, `90+`, `unknown` | ✅ PASS |

### 3.2 DICOM de-identification: `tests/test_dicom_deid.py`

| # | Test | What it proves | Result |
|---|---|---|---|
| 5 | `test_direct_identifiers_removed` | PatientName and PatientID become the token and the DOB is emptied. Accession becomes an `AC-` token. National ID, address, phone, institution, operators, physicians, age and device serial are removed. No private tags remain. De-identification markers are set, and the method string is ≤ 64 chars. None of the original values appear in the dataset. | ✅ PASS |
| 6 | `test_person_name_inside_sequence_is_emptied` | A physician name nested inside `RequestAttributesSequence` is emptied, and order IDs inside the sequence are removed | ✅ PASS |
| 7 | `test_dates_shifted_consistently_and_uids_remapped` | StudyDate moves by exactly the patient's shift. SeriesDate stays aligned. Study UID is remapped, SOP Class UID is unchanged, file-meta UID matches, and the sending AE title is removed. | ✅ PASS |
| 8 | `test_same_patient_same_token_across_studies` | Every file for one patient gets one token, and different patients get different tokens (longitudinal linkage survives) | ✅ PASS |
| 9 | `test_verifier_catches_what_rules_missed` | The independent verifier flags an MRN left in free text and a short surname inside a nested sequence. Its messages name the attribute, never the value. | ✅ PASS |
| 10 | `test_burned_in_risk_rules` | CT is not flagged. US with no flag is flagged. `BurnedInAnnotation=NO` clears the flag and `=YES` sets it. | ✅ PASS |
| 11 | `test_real_vendor_files_come_out_clean[CT_small.dcm]` | Real vendor CT with **179 private tags**: the verifier reports zero issues | ✅ PASS |
| 12 | `test_real_vendor_files_come_out_clean[MR_small.dcm]` | Real vendor MR | ✅ PASS |
| 13 | `test_real_vendor_files_come_out_clean[JPEG2000.dcm]` | Compressed pixel data (JPEG 2000) is handled without decoding | ✅ PASS |
| 14 | `test_real_vendor_files_come_out_clean[rtplan.dcm]` | Non-image object (radiotherapy plan) | ✅ PASS |
| 40–50 | `test_patient_age_units_are_converted_to_years[…]` (11 cases) | When there is no birth date, `PatientAge` is converted to whole years from every DICOM unit: `045Y`→45, `092Y`→92, `005M`→0, `120M`→10, `003W`→0, `052W`→0 (364 days), `053W`→1, `030D`→0, `400D`→1. Malformed values (`45Y`, `045X`) give *unknown*, not 0. | ✅ PASS |

### 3.3 Pipeline and database: `tests/test_pipeline.py`

| # | Test | What it proves | Result |
|---|---|---|---|
| 15 | `test_ingest_end_to_end` | Every DICOM file ends up either clean or quarantined, and the non-DICOM file is skipped and audited. Quarantined rows carry a reason. Stored files are in the correct folder and re-read as de-identified. Each of the 5 patients appears exactly once. Every study has an age band. | ✅ PASS |
| 16 | `test_no_phi_anywhere_in_outputs` | **Leak scan.** Names, MRNs, national IDs, DOBs, accessions, institution, physicians, original UIDs and the PHI folder names from the raw input are searched for byte-for-byte in every output file and in the SQLite file itself. None were found. | ✅ PASS |
| 17 | `test_reingest_is_idempotent` | A second run over the same input stores nothing new, reports every file as a duplicate, and adds audit events | ✅ PASS |
| 18 | `test_corrupt_file_is_recorded_and_run_continues` | A truncated DICOM file is recorded as failed / not-DICOM, and the good file in the same run is still processed | ✅ PASS |
| 19 | `test_foreign_keys_enforced` | SQLite foreign-key enforcement is switched on | ✅ PASS |

### 3.4 Workshop scripts: `tests/test_scripts.py`

| # | Test | What it proves | Result |
|---|---|---|---|
| 20 | `test_csv_generator_is_reproducible` | Two runs of `generate_synthetic_data.py` produce byte-identical CSVs | ✅ PASS |
| 21 | `test_csv_deidentify` | PHI columns are removed from the schema and no raw name, MRN or DOB appears in the output. Repeat patients keep one token, and the dataset really does contain repeat patients. | ✅ PASS |
| 22 | `test_redact_free_text` | `"Stephanie Miller - 2024-07-17"` → `"[REDACTED] - [REDACTED-DATE]"`, and `"PT: Walker"` → `"[REDACTED]"` | ✅ PASS |
| 23 | `test_referral_letter_redaction` | Patient name, DOB, physician (including the repeat in the signature), phone, letter date and military APO address are all removed. The clinic name is kept by design. | ✅ PASS |
| 24 | `test_referral_letters_script` | The script processes all 10 letters, and no patient name survives | ✅ PASS |

### 3.5 Reading DICOM files: `tests/test_loader.py`

| # | Test | What it proves | Result |
|---|---|---|---|
| 25 | `test_read_info_synthetic` | The summary lists which identifying attributes are present, counts private tags, and never includes an identifying value | ✅ PASS |
| 26–28 | `test_compressed_frames_decode[…]` | JPEG Baseline colour, RLE monochrome and RLE colour pydicom samples decode to the right shape | ✅ PASS |
| 29 | `test_undecodable_is_reported_not_raised` | A JPEG Extended file (no decoder installed) is reported as not decodable, with the reason, instead of crashing | ✅ PASS |
| 30 | `test_multiframe_selection_and_uint8` | A 4-frame file yields 4 frames, frame selection returns the right frames, and the 8-bit conversion spans 0–255 | ✅ PASS |
| 31 | `test_export_png` | PNG export respects `every_nth` and `max_frames` and writes greyscale images | ✅ PASS |
| 32 | `test_cli_inspect` | `dicom-deid inspect` output shows no patient name or ID | ✅ PASS |
| 33–37 | `test_local_dicom_files_fully_decode[…]` | Every frame of each sample file in `tests/data/dicom/` decodes with the header's dimensions and frame count. Extra files placed in `data/` are also tested where present. | ✅ PASS (all 5 sample files) |

### 3.6 Sample files through the pipeline: `tests/test_samples.py`

| # | Test | What it proves | Result |
|---|---|---|---|
| 38 | `test_samples_ingest` | All 5 sample files ingest without failure and all are quarantined (XA/US without a burned-in flag). They resolve to 4 patients and 4 series (3 XA, 1 US), because two files share a patient and series. | ✅ PASS |
| 39 | `test_samples_no_leak` | No patient name, ID, birth date, accession, institution or original UID from the samples appears in the de-identified files or the database | ✅ PASS |

### 3.7 De-identification profiles: `tests/test_profiles.py`

| # | Test | What it proves | Result |
|---|---|---|---|
| 51–60 | `test_age_string_uses_finest_unit[…]` (10 cases) | Exact age is written in the finest DICOM unit at the study date: day of birth `000D`, newborn `010D`, 27 days `027D`; 28 days `004W`, 140 days `020W`; 7 months `007M`; one day before 4 years `047M`, 4th birthday `004Y`; 92 years `092Y`. A birth date after the study date gives no age. | ✅ PASS |
| 61 | `test_utility_age_without_birth_date_keeps_recorded_value` | With no birth date, a valid recorded `PatientAge` (`005M`) is kept as recorded; a malformed one (`45Y`) is dropped, not guessed | ✅ PASS |
| 62 | `test_utility_keeps_age_size_weight_and_nothing_else` | `basic` removes age, size and weight; `utility` keeps them. Token, date shift, age band, StudyDate, Study/Series/SOP UIDs and accession token are identical under both, so outputs stay linkable. The profile is named in `DeidentificationMethod` (≤ 64 chars) and the verifier reports no issues. | ✅ PASS |
| 63 | `test_unknown_profile_is_refused` | An unknown profile name raises an error instead of silently falling back | ✅ PASS |
| 64 | `test_utility_ingest_has_no_leaks_and_records_profile` | Full ingest with `--profile utility`: no failures, every audit event records the utility profile, the byte-level leak scan of files and database finds nothing, and every released file carries `PatientAge` | ✅ PASS |
| 64a | `test_utility_age_is_capped_at_90[…]` (6 cases) | The utility profile never writes an age over 89: 91 years from dates and exactly 90 give `090Y`; one day short of 90 stays `089Y`; a recorded `096Y` gives `090Y`, a recorded `089Y` is kept; a malformed value is dropped | ✅ PASS |
| 64b | `test_utility_output_never_holds_age_over_89` | End to end through `deidentify`: a 96-year-old's released `PatientAge` is `090Y` | ✅ PASS |

### 3.8a Figure and table script: `tests/test_make_figures.py`

Fixture only: small made-up result files in a temporary folder. The script `paper/figures/make_figures.py` reads saved result files (CSV and JSON), never DICOM files or a database, and writes SVG charts and Markdown tables. It uses only the standard library. Run on real results with `python paper/figures/make_figures.py --results <folder> --out <folder>`; inputs that do not exist yet are skipped and named.

| # | Test | What it proves | Result |
|---|---|---|---|
| 189 | `test_number_formats` | Years print to two decimals, percentages to one, ranges as `81.8 to 88.7%` | ✅ PASS |
| 190 | `test_values_on_a_rounding_boundary_round_half_up_as_written_in_the_file` | A value written as `2.675` or `0.8865` rounds half up as written; binary float noise does not push it down | ✅ PASS |
| 191 | `test_age_error_chart_is_valid_svg_with_a_title_and_a_description` | The chart parses as SVG and carries a title and a text description | ✅ PASS |
| 192 | `test_bar_heights_are_proportional_to_the_values` | A bar 100 times larger is drawn 100 times taller (within 1%); equal values give equal bars | ✅ PASS |
| 193 | `test_every_bar_sits_on_the_baseline_and_inside_the_plot` | Every bar ends on the axis and none rises above the plot | ✅ PASS |
| 194 | `test_whiskers_run_from_the_lower_to_the_upper_bound` | Every interval whisker spans from its lower bound up to its upper bound | ✅ PASS |
| 195 | `test_percentage_chart_is_capped_at_100` | The percentage chart's axis ends at 100 and is written without a decimal | ✅ PASS |
| 196 | `test_bar_labels_round_the_same_way_as_the_tables` | A value of `0.475` is labelled `0.48` in the chart and in the table, never `0.47` | ✅ PASS |
| 197 | `test_legend_is_drawn_for_two_series_and_not_for_one` | Two series get a legend; a single series does not | ✅ PASS |
| 198 | `test_legend_does_not_overlap_the_plot_or_the_group_labels` | The legend sits below the group labels, inside the image | ✅ PASS |
| 199 | `test_a_single_group_does_not_produce_slab_bars` | With one group, bars are capped at 96 px wide | ✅ PASS |
| 200 | `test_text_in_a_title_is_escaped` | `<`, `>` and `&` in a title survive a round trip through the SVG | ✅ PASS |
| 201 | `test_age_error_table_reproduces_the_file_values` | Every cell of the age error table equals the file value, formatted | ✅ PASS |
| 202 | `test_uniqueness_table_reproduces_the_file_values` | Counts, rates and intervals in the uniqueness table equal the file | ✅ PASS |
| 203 | `test_linkage_table_counts_unchanged_gaps` | Gaps unchanged = gaps checked minus gaps changed | ✅ PASS |
| 204 | `test_e2b_table_labels_the_false_positive_row` | The false-positive row is named as such and is not drawn as a bar | ✅ PASS |
| 205 | `test_e2a_table_reports_the_cost_of_quarantining_clean_files` | The E2(a) table states the clean files quarantined anyway and the specificity | ✅ PASS |
| 206 | `test_e5_table_handles_defined_and_undefined_kappa` | An undefined kappa or interval is written as such, not as a number | ✅ PASS |
| 207 | `test_build_writes_what_it_can_and_names_what_is_missing` | Present inputs give files; absent ones are listed as skipped | ✅ PASS |
| 208 | `test_build_gives_identical_bytes_when_run_twice` | A second build gives byte-identical files | ✅ PASS |
| 209 | `test_output_has_no_timestamps_dashes_or_curly_quotes` | No dates, em or en dashes, or curly quotes in any output | ✅ PASS |
| 210 | `test_validation_split_is_not_used_unless_asked_for` | E2(a) reads the Test split by default; the Validation split needs an explicit option and is named in the file name | ✅ PASS |
| 211 | `test_e2b_output_is_drawn_when_its_file_exists` | The E2(b) chart and table appear once their file exists | ✅ PASS |
| 212 | `test_command_line_prints_what_was_written_and_skipped` | The command prints what it wrote and what it skipped | ✅ PASS |
| 213 | `test_nothing_is_written_to_the_repo_results_folder` | The tests leave the repository's `results/` unchanged | ✅ PASS |

### 3.8 Experiment cohort: `tests/test_cohort.py`

The synthetic cohort for experiments E3 and E7 (see `docs/protocol.md`), built by `experiments/cohort.py`.

| # | Test | What it proves | Result |
|---|---|---|---|
| 65 | `test_protocol_spec_is_met` | Seed is the protocol seed `20261125`; 100 patients; every patient has 3 to 5 studies; at least 20 are under 2 and at least 5 are over 90 at their first study | ✅ PASS |
| 66 | `test_ground_truth_matches_files` | Every manifest row matches its DICOM file (ID, birth date, study date, study UID, sex, modality, recorded age); no study before birth or after the reference date; one distinct ID per patient | ✅ PASS |
| 67 | `test_same_seed_same_cohort_different_seed_different` | The same seed rebuilds a byte-identical cohort and manifest; a different seed gives a different cohort | ✅ PASS |
| 68 | `test_manifest_written_and_folders_carry_no_names` | The manifest on disk equals the one returned; folder names are opaque (`p000/s0`), never patient names | ✅ PASS |

### E1 adapter: `tests/test_e1_midi_score.py`

Fixture only: the synthetic fixture files copied under `.dcm` names, and a stand-in scorer. The real scorer is **not** run and no MIDI-B file is read.

| # | Test | What it proves | Result |
|---|---|---|---|
| 111 | `test_every_file_is_written_even_if_it_would_be_quarantined` | Every readable file is de-identified and written, so E1 scores all outputs and E2(a) can ask which leaking ones were held back | ✅ PASS |
| 112 | `test_the_uid_mapping_holds_every_new_uid_the_scorer_will_look_up` | Study, series and SOP UIDs are all in our mapping, old and new | ✅ PASS |
| 113 | `test_the_uid_mapping_agrees_with_what_is_in_each_file` | The new UID in the mapping is the one written in the output file | ✅ PASS |
| 114 | `test_the_patient_mapping_sends_each_original_id_to_the_token_written_in_the_files` | The patient-ID mapping equals the tokens in the outputs | ✅ PASS |
| 115 | `test_the_quarantine_decision_equals_the_pipelines_own` | The adapter's quarantine decision equals the pipeline's `ingest` decision on the same files (both outcomes occur) | ✅ PASS |
| 116 | `test_a_file_that_is_not_dicom_is_skipped_and_counted` | A non-DICOM file is counted as skipped, not an error | ✅ PASS |
| 117 | `test_only_dcm_files_are_picked_up_from_a_retriever_folder` | The retriever's per-series `.csv` and metadata files are ignored | ✅ PASS |
| 118 | `test_the_config_has_every_key_the_scorer_checks` | The scorer's JSON config has every key it requires, with forward-slash paths | ✅ PASS |
| 119 | `test_the_scorer_runs_only_at_the_pinned_commit` | A scorer checkout that is not the pin stops the run; the two scorer stages run in order from the scorer folder | ✅ PASS |
| 120 | `test_a_failed_scorer_stage_is_an_error_without_quoting_its_output` | A failing stage raises an error with its exit code only | ✅ PASS |
| 121 | `test_categories_follow_the_scorers_own_rule` (15 cases) | Category and subcategory match the scorer's own `check_category` for every action | ✅ PASS |
| 122 | `test_scores_count_pass_fail_and_blank_per_category` | Pass, fail and blank are counted per category, with the scorer's total and Wilson intervals | ✅ PASS |
| 123 | `test_a_validation_run_writes_provenance_scores_and_the_scorer_output` | `run.json` (scorer pin, dataset DOI and dates), `scores.csv` and the copied scorer output; no paths or file names; nothing written to `results/` | ✅ PASS |
| 124 | `test_a_missing_answer_key_stops_before_anything_is_run` | Without the extracted key nothing is created | ✅ PASS |
| 125 | `test_the_test_split_needs_confirmation` | The Test split needs `--confirm-test-run` | ✅ PASS |
| 126 | `test_the_test_split_waits_for_the_release_tag` | The Test split is refused until the development-complete tag exists | ✅ PASS |
| 175 | `test_the_lock_requires_the_development_complete_tag_v0_3_0` | The lock checks the tag `v0.3.0` | ✅ PASS |
| 176 | `test_the_frozen_protocol_tag_alone_is_not_enough_for_the_test_split` | With only `v0.2.0` (the frozen protocol) the Test split is refused, and the message names `v0.3.0` | ✅ PASS |
| 127 | `test_the_test_split_needs_head_at_or_after_the_tag` | HEAD must be at or after the tag | ✅ PASS |
| 128 | `test_the_test_split_is_allowed_once_and_a_repeat_needs_a_deviation` | A second Test run is refused unless a deviation is named | ✅ PASS |
| 129 | `test_a_test_run_is_refused_before_any_work_without_the_tag` | A refused Test run creates no folders | ✅ PASS |
| 177 | `test_the_status_file_records_why_each_file_was_held_and_matches_the_pipeline` | The status file has one column per reason (burned-in text risk, residual identifier); a file is held exactly when one applies; both columns agree with the reasons `ingest` stores in the database | ✅ PASS |
| 178 | `test_a_residual_identifier_is_recorded_as_its_own_reason` | A patient's name placed in a field the rules leave alone is recorded as a residual-identifier hold | ✅ PASS |

### 3.9 MIDI-B scorer pin: `tests/test_midi_b_pin.py`

| # | Test | What it proves | Result |
|---|---|---|---|
| 69 | `test_scorer_is_pinned_to_a_full_commit_hash` | The scoring-script reference is a 40-character commit hash, not a branch name | ✅ PASS |
| 70 | `test_protocol_and_schema_state_the_same_pin` | The commit in `experiments/midi_b.py` is the one written in the protocol and the results schema; dataset DOI and access date are in the protocol | ✅ PASS |
| 71 | `test_midi_b_row_has_no_record_markers_left` | No `[RECORD` placeholder remains in the protocol | ✅ PASS |

---

### E2(b) script: `tests/test_e2b_planted_identifiers.py`

Fixture only: a 30-patient cohort in a temporary folder, plus stand-in verifiers to check the accounting. The script is **not** run for results.

| # | Test | What it proves | Result |
|---|---|---|---|
| 100 | `test_plant_writes_the_value_into_each_location` | A plant really lands in a top-level attribute, a nested sequence item, a private tag and a free-text comment | ✅ PASS |
| 101 | `test_unknown_location_is_rejected` | An unknown location is an error, not a silent skip | ✅ PASS |
| 102 | `test_two_hundred_plants_fifty_per_location_over_at_least_twenty_files` | 200 plants, 50 in each location, spread over 25 files | ✅ PASS |
| 103 | `test_sensitivity_rows_are_consistent` | Location counts add up to the overall count; intervals contain the estimate; the false-positive row counts files tested | ✅ PASS |
| 104 | `test_a_blind_verifier_gets_zero_sensitivity` | A verifier that finds nothing scores 0 detected | ✅ PASS |
| 105 | `test_a_verifier_that_only_reads_comments_detects_only_free_text` | Detection is attributed per location | ✅ PASS |
| 106 | `test_a_flag_that_was_already_there_is_not_counted_as_a_detection` | A file flagged before planting does not count as detecting a plant | ✅ PASS |
| 107 | `test_run_json_records_provenance` | Experiment, seed, 40-character commit, dataset hash | ✅ PASS |
| 108 | `test_outputs_hold_no_planted_values_ids_or_paths` | The planted value, IDs and paths are not stored | ✅ PASS |
| 109 | `test_same_seed_gives_identical_files` | A second run gives byte-identical CSVs | ✅ PASS |
| 110 | `test_nothing_is_written_to_the_repository_results_folder` | The tests leave the repository's `results/` unchanged | ✅ PASS |
| 174 | `test_a_source_folder_with_stray_files_runs_and_counts_them` | On site, files that are not DICOM (a thumbnail, a log) are left out and counted in `run.json`, and the run still completes | ✅ PASS |

### 3.9 PostgreSQL: `tests/test_postgres.py`

Run on 2026-11-26 against a throwaway local PostgreSQL 18.0 server (Windows, psycopg 3.3.9, `DEID_TEST_POSTGRES_URL=postgresql+psycopg://…`). Without that variable the test is skipped. The test drops and recreates the `public` schema, so it needs a disposable database.

| # | Test | What it proves | Result |
|---|---|---|---|
| 76 | `test_postgres_matches_sqlite_and_reingest_is_idempotent` | The same synthetic files ingested into SQLite and PostgreSQL (utility profile) give identical database reports (patients, studies, series, instances, status and modality counts, audit events); no failures. The audit `actions` column is `jsonb`. Ingesting again adds no rows (all files are duplicates). | ✅ PASS (with a server) |

Also checked once with a one-off script: the PostgreSQL tables (all text values of all five tables) contain none of the 166 PHI values collected from the raw files, 0 leaks; 3 foreign keys exist; 0 `FAILED` audit events.

### E4 script: `tests/test_e4_quarantine.py`

Fixture only: the synthetic fixture files copied under `.dcm` names. The script is **not** run for results.

| # | Test | What it proves | Result |
|---|---|---|---|
| 145 | `test_the_decision_equals_the_pipelines_status_and_reasons` | The quarantined count, and the burned-in and residual-identifier counts, equal what `ingest` records in the database (both outcomes occur) | ✅ PASS |
| 146 | `test_totals_add_up_by_modality_and_overall` | Modality totals sum to the overall row; the all-except-ultrasound row excludes ultrasound | ✅ PASS |
| 147 | `test_any_is_at_least_each_reason_and_at_most_their_sum` | A file with both reasons is counted once under "any" | ✅ PASS |
| 148 | `test_every_rate_has_its_count_denominator_and_an_ordered_interval` | Every rate is count over total, inside its Wilson interval | ✅ PASS |
| 149 | `test_quarantine_csv_has_the_schema_columns` | The CSV has the columns in `docs/results_schema.md` | ✅ PASS |
| 150 | `test_cells_under_five_files_are_suppressed_on_site` | On site, a row with fewer than 5 files or fewer than 5 quarantined shows "<5" with no rate or interval | ✅ PASS |
| 151 | `test_nothing_is_suppressed_when_the_flag_is_off` | Public data is not suppressed | ✅ PASS |
| 152 | `test_run_json_records_provenance_and_the_suppression_rule` | Experiment, seed, commit, dataset hash and the suppression threshold are recorded | ✅ PASS |
| 153 | `test_a_file_that_is_not_dicom_is_counted_as_skipped` | An unreadable file is counted, not an error | ✅ PASS |
| 154 | `test_outputs_hold_no_file_names_uids_or_paths` | No file names, UIDs or paths in any output | ✅ PASS |
| 155 | `test_same_input_gives_an_identical_table` | A second run gives an identical table | ✅ PASS |
| 156 | `test_nothing_is_written_to_the_repository_results_folder` | The tests leave `results/` unchanged | ✅ PASS |

### 3.10 E7 script: `tests/test_e7_age_fidelity.py`

Fixture only: a 30-patient cohort built in a temporary folder. The script is **not** run for results.

| # | Test | What it proves | Result |
|---|---|---|---|
| 77 | `test_band_midpoints_follow_the_protocol` | `0-9` is 4.5, `10-19` is 14.5, `90+` is 90 | ✅ PASS |
| 78 | `test_age_strings_convert_to_years` | Days, weeks, months and years convert to years; bad strings give none | ✅ PASS |
| 79 | `test_true_age_is_continuous_and_groups_split_at_2_and_90` | True age is days / 365.25; groups split at 2 and 90 | ✅ PASS |
| 80 | `test_outputs_exist_and_cover_both_profiles` | `run.json`, `age_error.csv`, `uniqueness.csv`; every profile and age group present | ✅ PASS |
| 81 | `test_run_json_records_provenance` | Experiment, seed, 40-character commit, timestamps, dataset hash, environment | ✅ PASS |
| 82 | `test_ninety_plus_is_capped_so_error_is_true_age_minus_90` | The over-90 group has a capped age, so its error is the true age minus 90 | ✅ PASS |
| 83 | `test_utility_keeps_infant_age_within_one_unit_but_basic_does_not` | Utility infant error is at most one month; basic is at least 2.5 years | ✅ PASS |
| 84 | `test_age_error_has_ordered_intervals` | Each estimate lies inside its bootstrap interval | ✅ PASS |
| 85 | `test_uniqueness_counts_are_consistent_and_utility_is_not_less_unique` | k = 1 ≤ k < 5 ≤ records; exact age is not less unique than a 10-year band | ✅ PASS |
| 86 | `test_outputs_hold_no_identifiers_or_paths` | No patient IDs, file names or paths in any output | ✅ PASS |
| 87 | `test_same_seed_gives_identical_files` | A second run gives byte-identical CSVs | ✅ PASS |
| 88 | `test_nothing_is_written_to_the_repository_results_folder` | The tests leave the repository's `results/` unchanged | ✅ PASS |
| 89 | `test_clean_tree_is_required_by_default` | A dirty working tree stops a real run | ✅ PASS |

### E6 script: `tests/test_e6_performance.py`

Fixture only: the synthetic fixture files copied under `.dcm` names. Timing numbers from these tests mean nothing; they only check the mechanics. The script is **not** run for results.

| # | Test | What it proves | Result |
|---|---|---|---|
| 157 | `test_one_measurement_reports_files_bytes_seconds_and_peak_memory` | One ingest reports files, bytes, seconds and peak memory; its temporary output is deleted and the input is untouched | ✅ PASS |
| 158 | `test_peak_memory_is_a_positive_number_of_bytes` | The peak-memory reading works on this platform | ✅ PASS |
| 159 | `test_a_fresh_process_reports_its_own_measurement` | A child process returns its own measurement line | ✅ PASS |
| 160 | `test_a_failed_child_is_an_error_with_its_exit_code_only` | A failing run raises an error with its exit code, not its output | ✅ PASS |
| 161 | `test_a_child_without_a_result_line_is_an_error` | A silent child is an error | ✅ PASS |
| 162 | `test_rows_use_files_per_second_and_megabytes_of_a_million_bytes` | Files per second and MB per second (10^6 bytes) are computed as stated | ✅ PASS |
| 163 | `test_the_summary_leaves_out_the_warm_up_and_gives_median_and_range` | Median, minimum and maximum come from the 5 measured runs only | ✅ PASS |
| 164 | `test_a_run_makes_one_warm_up_then_five_measured_runs` | One warm-up plus five runs, the warm-up marked in `timing.csv` | ✅ PASS |
| 165 | `test_the_machine_is_stated_in_run_json` | OS, CPU, RAM, Python, disk size, package versions and the operator's note are recorded | ✅ PASS |
| 166 | `test_a_real_run_end_to_end_on_the_fixture` | Real child processes complete a warm-up and measured runs; outputs hold no paths or file names; `results/` is unchanged | ✅ PASS |

### 3.11 E3 script: `tests/test_e3_linkage.py`

Fixture only. The statistics function is tested on hand-made records, then the real pipeline on a 30-patient cohort. The script is **not** run for results.

| # | Test | What it proves | Result |
|---|---|---|---|
| 90 | `test_perfect_linkage_gives_full_rates` | One token per patient, no collisions, no changed gaps on correct records | ✅ PASS |
| 91 | `test_a_patient_split_across_two_tokens_is_detected` | A patient with two tokens is not counted as linked | ✅ PASS |
| 92 | `test_a_shared_token_is_counted_as_a_collision` | One token for two patients is one collision | ✅ PASS |
| 93 | `test_a_changed_gap_is_counted_with_its_size` | A gap that moved is counted and its size is reported | ✅ PASS |
| 94 | `test_every_pair_of_studies_is_checked_not_only_neighbours` | 4 studies give 6 gaps | ✅ PASS |
| 95 | `test_pipeline_meets_all_three_expectations_on_the_cohort` | On the fixture cohort both profiles keep every patient linked, with 0 collisions and 0 changed gaps | ✅ PASS |
| 96 | `test_files_and_run_json` | `linkage.json` equals the returned result; `run.json` has the experiment, seed, commit and dataset hash | ✅ PASS |
| 97 | `test_outputs_hold_no_tokens_ids_or_paths` | No tokens, IDs or paths in any output | ✅ PASS |
| 98 | `test_same_seed_gives_identical_results` | A second run gives an identical file | ✅ PASS |
| 99 | `test_nothing_is_written_to_the_repository_results_folder` | The tests leave the repository's `results/` unchanged | ✅ PASS |

### 3.14 E5 script: `tests/test_e5_agreement.py`

Fixture only: small stand-in `.xlsx` forms built in a temporary folder. The script is **not** run on the real forms for results.

| # | Test | What it proves | Result |
|---|---|---|---|
| 130 | `test_kappa_matches_a_hand_calculation` | The classic 50-item example gives kappa 0.40 | ✅ PASS |
| 131 | `test_perfect_agreement_is_one_and_chance_level_is_zero` | Kappa is 1 for identical ratings and 0 at chance level | ✅ PASS |
| 132 | `test_kappa_is_undefined_when_both_raters_use_one_category` | A degenerate case gives no kappa, not a wrong number | ✅ PASS |
| 133 | `test_weighted_kappa_equals_kappa_for_two_categories_and_penalises_near_misses_less` | Linear weights behave as defined | ✅ PASS |
| 134 | `test_bootstrap_interval_contains_the_estimate_and_is_reproducible` | The 95% bootstrap interval holds the estimate and repeats with the same seed | ✅ PASS |
| 135 | `test_a_form_is_read_after_the_filler_rows` | The form reader finds the header, attribute names, ratings and reasons | ✅ PASS |
| 136 | `test_a_blank_or_unknown_rating_is_refused_without_quoting_it` | A bad rating stops the run and names the item, not the value | ✅ PASS |
| 137 | `test_forms_must_list_the_same_attributes_in_the_same_order` | Mismatched forms are refused | ✅ PASS |
| 138 | `test_the_primary_pairing_is_sana_against_the_paediatrics_form` | Primary is Dr. Sana vs the Paediatrics form; sensitivity is the Paediatrics and Oncology form | ✅ PASS |
| 139 | `test_her_agreement_with_herself_is_reported_separately` | Dr. Itrat Fatima's two forms are compared separately and flagged as not inter-rater agreement | ✅ PASS |
| 140 | `test_agreement_json_has_kappa_weighted_kappa_intervals_and_the_confusion_matrix` | Kappa and weighted kappa with intervals, and a confusion matrix that adds up | ✅ PASS |
| 141 | `test_ratings_csv_keeps_both_independent_ratings_and_leaves_resolved_empty` | Both independent ratings and reasons are kept; `resolved` stays empty until the consensus round | ✅ PASS |
| 142 | `test_run_json_hashes_the_three_forms` | `run.json` has the experiment, seed, commit and a hash of the three forms | ✅ PASS |
| 143 | `test_outputs_contain_no_paths_and_the_run_is_reproducible` | No file paths in outputs; a second run is identical | ✅ PASS |
| 144 | `test_nothing_is_written_to_the_repository_results_folder` | The tests leave `results/` unchanged | ✅ PASS |


### E2(a) script: `tests/test_e2a_leak_capture.py`

Fixture only: a hand-made scorer table and status file with seven files whose outcomes are known. The script is **not** run for results.

| # | Test | What it proves | Result |
|---|---|---|---|
| 179 | `test_overall_capture_counts_only_decided_leaking_files` | Capture is leaking files that were quarantined, with a Wilson interval; a file with no quarantine decision is counted apart and left out of the rate | ✅ PASS |
| 180 | `test_capture_is_split_by_reason` | Captured files are split into held by the residual-identifier check and held only by the burned-in-text flag | ✅ PASS |
| 181 | `test_each_hipaa_category_is_reported_and_a_file_can_count_in_two` | One row per HIPAA category; a file failing two categories counts in both | ✅ PASS |
| 182 | `test_a_failed_retention_check_is_not_a_leak` | Failed retention checks are not counted as leaks | ✅ PASS |
| 183 | `test_the_cost_of_quarantining_clean_files_is_reported` | The share of clean files quarantined anyway, and its complement (specificity), are reported | ✅ PASS |
| 184 | `test_the_definition_is_written_in_the_output` | The definition of a leaking file is written into the output | ✅ PASS |
| 185 | `test_run_json_hashes_the_two_inputs` | `run.json` has the experiment, seed, commit and the hash of both inputs | ✅ PASS |
| 186 | `test_outputs_hold_no_uids_or_paths_and_the_run_is_reproducible` | No UIDs or paths in any output; a second run is identical | ✅ PASS |
| 187 | `test_a_pipeline_that_held_everything_would_show_it_in_the_cost` | A pipeline that quarantined everything scores 100% capture and 0% specificity, so the cost line cannot be missed | ✅ PASS |
| 188 | `test_nothing_is_written_to_the_repository_results_folder` | The tests leave `results/` unchanged | ✅ PASS |

### PS3.15 Table E.1-1: `tests/test_ps315_table_e11.py`

Fixture only: datasets built in memory from the standard's table (`src/dicom_deid/ps315_e11.py`, edition 2026e). The check runs the pipeline on a dataset that carries every attribute and compares each outcome with the row's code. Before the change it found **352 gaps** in 654 rows (355 inside sequences); after it, none. These tests need the pipeline code of the checkout: run them with `PYTHONPATH=src` when the package is installed from another folder.

| # | Test | What it proves | Result |
|---|---|---|---|
| 230 | `test_the_module_holds_every_row_of_table_e11` | 653 fixed rows and 3 repeating-group rows (656 in all); no tag twice; edition 2026e | ✅ PASS |
| 231 | `test_the_action_codes_are_those_of_the_standard_and_each_has_an_action` | Counts per code (X 416, D 93, U 55, Z 42, X/D 23, X/Z 11, X/Z/D 8, Z/D 6, X/Z/U* 2); each code has an action | ✅ PASS |
| 232 | `test_the_builder_reads_the_layout_of_the_standards_table` | The table builder finds the right table in a page and writes the rows as data | ✅ PASS |
| 233–236 | `test_no_row_of_table_e11_is_a_gap[…]` (4 cases) | No gap in the basic and the utility profile, at the top level and inside a sequence; every row except two is built | ✅ PASS |
| 237 | `test_the_rows_the_check_cannot_build_are_only_file_meta_and_directory_entries` | Only (0002,0003) and (0004,1511) are not built | ✅ PASS |
| 238 | `test_the_check_can_fail` | A pipeline that does nothing shows over 300 gaps, including Clinical Trial Time Point ID | ✅ PASS |
| 239 | `test_each_outcome_is_judged_by_its_code` | X allows only removal; Z, D and U allow removal, emptying or replacement; none allows a kept value | ✅ PASS |
| 240 | `test_only_the_three_options_the_pipeline_uses_allow_a_value_to_stay` | Exactly three options are used: modified dates, clean descriptors (study, series, protocol), patient characteristics (utility profile only: every row the table marks K; none in the basic profile) | ✅ PASS |
| 241 | `test_clinical_trial_time_point_id_is_emptied_and_its_description_removed` | (0012,0050) is emptied (Z) and (0012,0051) removed (X); other clinical-trial identifiers are gone | ✅ PASS |
| 242 | `test_an_attribute_the_table_removes_is_removed_inside_nested_sequences` | An X attribute two sequence levels deep is removed | ✅ PASS |
| 243 | `test_dates_are_shifted_and_a_time_of_day_is_kept` | Dates and the date part of a date-time move; a time of day stays | ✅ PASS |
| 244 | `test_sop_class_uids_stay_and_other_class_uids_are_remapped` | SOP class UIDs stay; a device class UID is remapped | ✅ PASS |
| 245 | `test_the_media_storage_uid_in_the_file_meta_follows_the_remapped_sop_instance_uid` | (0002,0003) follows the new SOP Instance UID | ✅ PASS |
| 246 | `test_a_dummy_value_has_the_vr_of_the_attribute` | A D attribute gets a non-empty dummy of its VR | ✅ PASS |
| 247 | `test_the_basic_profile_empties_sex_and_drops_the_characteristics_the_utility_profile_keeps_all_of_them` | The basic profile empties Patient's Sex and drops size, weight, age, ethnic group, smoking and pregnancy status; the utility profile keeps all of them (age rewritten from the dates) | ✅ PASS |
| 248–249 | `test_the_output_declares_the_profile_and_every_option_used[…]` (2 cases) | Both profiles write Patient Identity Removed = YES and De-identification Method Code Sequence with the codes of CID 7050, scheme DCM, with their meanings: 113100, 113105, 113107 for the basic profile; the same plus 113108 for the utility profile | ✅ PASS |
| 250 | `test_an_earlier_declaration_in_the_input_is_replaced_not_added_to` | An old declaration in the input is replaced by exactly the basic profile's three items | ✅ PASS |
| 251 | `test_the_declared_options_are_exactly_the_options_the_table_check_allows` | The options declared are the three the table check lets keep a value (modified dates, clean descriptors, patient characteristics), and each profile declares an option exactly when the check shows it using it | ✅ PASS |

Two existing tests changed because they pinned behaviour the table forbids: `tests/test_dicom_deid.py::test_person_name_inside_sequence_is_emptied` now uses a sequence and a name the table does not list, and `test_a_sequence_the_table_removes_is_removed_with_its_content` was added; `tests/test_e1_midi_score.py::test_a_residual_identifier_is_recorded_as_its_own_reason` now plants its identifier in Detector Description, which the table does not list.

## 4. Manual / end-to-end checks

### 4.1 README Quick Start, run exactly as written

```text
$ dicom-deid synth
Wrote 27 synthetic DICOM files (+1 non-DICOM decoy) to data\dicom\raw

$ dicom-deid ingest
{ "files_seen": 28, "clean": 19, "quarantined": 8, "duplicates": 0, "failed": 0, "not_dicom": 1 }

$ dicom-deid report
{ "patients": 6, "patients_with_multiple_studies": 2, "studies": 8, "series": 14,
  "instances": 27, "instances_by_status": { "CLEAN": 19, "QUARANTINED": 8 },
  "series_by_modality": { "CT": 9, "MR": 1, "US": 4 }, "audit_events": 28 }

$ python -m dicom_deid report    # alternative entry point: OK
```

✅ The numbers match the README. All 8 quarantined files are ultrasound: 5 with `BurnedInAnnotation=YES` and 3 with the flag missing.

The synthetic input is deliberately "dirty". It contains PHI in standard tags,
a UAE-format national ID, PHI in a vendor private block, a physician name nested
in a sequence, a patient name typed into `StudyDescription`, patient names as
folder names, and one non-DICOM file.

- ✅ The patient name in the description came out as `"Pelvic pain workup - [REDACTED]"`.
- ✅ Output paths are built from de-identified UIDs only, e.g. `data/dicom/deid/2.25.1000…/2.25…/2.25….dcm`.

### 4.2 Leak scan (`scripts/leak_scan.py`)

This runs independently of the pipeline code. It collects PHI values from the
**raw** files and searches for each one byte-for-byte in every output DICOM file
and in the raw database file.

```text
PHI values collected from raw input: 166
Files scanned: 28 (27 DICOM + database)
Leaks found: 0
```

The values checked were patient names, MRNs, national IDs, DOBs, phone numbers,
addresses, accession numbers, institution, device serials, referring, performing
and operator names, and original Study/SOP UIDs and study dates.

> An earlier one-off version of this scan, run while developing, checked 145
> values and also found 0 leaks. `leak_scan.py` collects more attribute types,
> hence 166.

### 4.3 Real vendor DICOM files (bundled with pydicom)

Nine public sample files were ingested together:

| File | Modality | Outcome | Private tags removed | Notes |
|---|---|---|---|---|
| `CT_small.dcm` | CT | CLEAN | **179** | Heavy vendor private data |
| `693_J2KI.dcm` | CT | CLEAN | 0 | JPEG 2000 compressed |
| `MR_small.dcm` | MR | CLEAN | 0 | |
| `MR_small_bigendian.dcm` | MR | SKIPPED_DUPLICATE | – | Same SOP Instance UID as `MR_small.dcm`, so the duplicate was detected correctly |
| `emri_small.dcm` | MR | CLEAN | 0 | Multi-frame |
| `rtplan.dcm` | RTPLAN | CLEAN | 0 | Non-image object |
| `JPEG2000.dcm` | NM | QUARANTINED | 65 | Secondary Capture SOP class, so a burned-in text risk |
| `SC_rgb.dcm` | OT | QUARANTINED | 0 | Secondary Capture |
| `US1_UNCR.dcm` | US | QUARANTINED | 0 | Ultrasound without `BurnedInAnnotation` |

✅ 0 failures, and every quarantine decision was correct.

### 4.4 Sample DICOM files (`tests/data/dicom/`)

The repo owner supplied five DICOM files for testing. They carry patient
identity fields and have no de-identification markers, so they were first
**treated as potentially real data**: processed outside the repo, with only
counts and outcomes recorded. A check of the patient-name fields, which
reported only whether a marker was present and never the value, showed every
file carries the **"Rubo" demo placeholder**. They are the public **Rubo Medical
demo sample files**, and the repo owner then committed them under
`tests/data/dicom/` as permanent test data. Any other DICOM file stays
git-ignored (`*.dcm` / `*.DCM`).

| File | Modality | Compression | Frames | Outcome | Private tags removed |
|---|---|---|---|---|---|
| `0002.DCM` | XA (angiography) | JPEG Baseline | 96 | QUARANTINED | 14 |
| `0003.DCM` | XA | JPEG Baseline | 17 | QUARANTINED | 14 |
| `0004.DCM` | XA | JPEG Baseline | 17 | QUARANTINED | 14 |
| `0009.DCM` | XA | JPEG Baseline | 137 | QUARANTINED | 13 |
| `0020.DCM` | US multi-frame | RLE Lossless | 11 | QUARANTINED | 0 |

- ✅ **All five quarantined, which is correct.** `BurnedInAnnotation` is missing, and XA and US images very often have identifying text burned into the pixels. They need OCR review (Phase 1) before release.
- ✅ Header de-identification completed on every file: identity removed, private tags gone, every person name emptied, dates shifted, UIDs remapped. Multi-frame pixel data stayed intact in both compressed formats.
- ✅ Linkage: the 5 files resolved to **4 patients** (two files share one token).
- ✅ Leak scan: **25** identity values collected from the originals, **0** found in the output files or the database.
- ✅ **Pixel decoding** (`dicom-deid inspect`, `loader.iter_frames`): all **278 frames** decode. That is 96 + 17 + 17 + 137 frames of 512×512 8-bit JPEG Baseline angiography, and 11 frames of 430×600 RLE palette-colour ultrasound, which is expanded to RGB for PNG preview.

### 4.5 Workshop scripts

| Check | Result |
|---|---|
| `generate_synthetic_data.py` run twice → byte-identical output | ✅ 120 records, 76 patients |
| `deidentify.py` on the committed CSV | ✅ 120 records de-identified |
| `generate_referral_letters.py` + `deidentify_referral_letters.py` | ✅ All 10 letters: every address, phone, date, DOB, patient name and physician redacted. Only clinic names remain (by design). |
| `deidentify_with_comprehend_medical.py --help` | ✅ Parses. The real AWS call was **not** executed (no credentials, and synthetic-only policy). |

### 4.6 Repository hygiene before push

| Check | Result |
|---|---|
| `.env` (holds the GitHub token) is git-ignored | ✅ Confirmed with `git check-ignore` |
| `venv/`, `data/dicom/`, `data/db/`, `*.zip`, `*.dcm` not staged | ✅ 0 matches in the staged file list |
| Staged content scanned for the token pattern `github_pat_` | ✅ 0 matches (checked again immediately before push) |

---

## 5. Defects found by testing, and fixed

### 5.1 In the original code (baseline run before any changes)

| # | Defect | Impact | Fix |
|---|---|---|---|
| 1 | No code read DICOM files or wrote to a database. Only a CSV imitation existed. | The project's stated goal was not implemented | New `dicom_deid` package: reader, de-identifier, verifier, database, pipeline and CLI |
| 2 | `to_age_band()` used today's date | The de-identified output changed depending on the day it was run | Age is now calculated at the study date |
| 3 | `shift_date()` claimed to preserve day of week but shifted by arbitrary days | The documentation was wrong and a research feature was lost | Shift in whole weeks, never zero |
| 4 | Synthetic generators used `date.today()` and unseeded `uuid4()` | Regenerated data never matched the committed data | Fixed reference date and seeded UIDs |
| 5 | `patient_age` was computed from the year only | Off by up to one year | Proper age at the study date |
| 6 | Each of the 120 CSV records had a unique patient | Patient linkage, the main point of the token, was never demonstrated | About 35% repeat patients (76 patients / 120 studies) |
| 7 | Token was SHA-256 with a hard-coded public salt | MRNs could be brute-forced back from tokens | HMAC-SHA256 with the secret `DEID_SECRET` |
| 8 | README described a referral-letter (Demo 2) de-identification step that did not exist | Documentation did not match the code | Added `scripts/deidentify_referral_letters.py` |

### 5.2 In the new code (caught by the tests before release)

| # | Defect | Caught by | Fix |
|---|---|---|---|
| 9 | `DeidentificationMethod` was 76 characters, over the DICOM LO limit of 64 | pydicom warning during the first end-to-end run | Shortened the string; test 5 now asserts ≤ 64 |
| 10 | The verifier only matched short identifiers (< 5 chars) as a whole value, so "Doe" in "Reviewed with Jane Doe" was missed. This matters for common short names such as *Ali*, *Khan*, *Syed* and *Lee*. | Test 9 **failed** | Short identifiers now match as whole words anywhere in a value (fails safe) |
| 11 | The street-address regex missed military addresses (`PSC 5116, Box 3726, APO AP 44084`) | Manual review of letter output (referral_008) | Line-level rule: any line ending in `ST 12345` |
| 12 | The quarantine reason said "modality NM" when the actual trigger was the Secondary Capture SOP class | Vendor-file run (4.3) | The message now names the real trigger |
| 13 | PNG previews of the ultrasound sample (`0020.DCM`, PALETTE COLOR) would have been palette indices rather than colours | Manual decode of the sample files before writing the tests | `to_uint8` expands palette colour through the file's colour table; the preview is RGB |
| 14 | The documented vetting commands pointed the leak scan at `data/`, which also holds the pipeline's own output (false leaks). DICOM files without an extension, which are common, were not covered by the `*.dcm` ignore rule. | Review of the new README instructions | Downloads go to `data/incoming/`, which is git-ignored as a whole folder; the commands use it explicitly |
| 15 | *(test bug, not a code bug)* `test_samples_ingest` expected 4 XA series, but two sample files share one series | The test **failed** on first run | Expectation corrected to 3 XA + 1 US series, matching the earlier manual run (4 patients, 4 series) |
| 16 | `PatientAge` in months, weeks or days (`nnnM/W/D`) was read as age 0, so `120M` (10 years) landed in band `0-9`; malformed values also became 0 instead of *unknown*. Only affects files with no birth date. | Code review for the research paper | Converted to whole years per unit; tests 40–50 |

---

## 6. Not tested

| Area | Why | Plan |
|---|---|---|
| **PostgreSQL in CI, Alembic migrations, least-privilege roles, encryption at rest** | PostgreSQL 18.0 was tested locally (section 3.9), but not in GitHub Actions, and tables are still created with `create_all`. Only the new `test_postgres.py` ran against it; the other tests use SQLite. | Phase 1: add a PostgreSQL service to CI and run the whole suite against it |
| **Amazon Comprehend Medical** call | Needs AWS credentials; synthetic-only policy | Phase 1, with a residency review first |
| **Burned-in pixel text** | Phase 0 does not inspect pixels by design; risky images are quarantined instead | Phase 1 OCR + masking |
| **Real clinical DICOM / HL7** | Out of scope for this public repo | Phase 1, controlled environment only |
| **Performance at scale** | Largest run was 28 files | Load test in Phase 1 (thousands of studies) |
| **JPEG Extended / JPEG Lossless / JPEG-LS decoding** | No decoder plugin installed; such files are reported as *not decodable* (test 29) rather than failing | Add `pylibjpeg` plugins in Phase 1 |
| **Path B (AWS-managed)** | No AWS account was used; the guide is documentation only | Infrastructure code next, then deployment tests in a sandbox account with synthetic data |
