# Experimental protocol

**Status: FROZEN on merge.** Every open decision is resolved (see
[Open decisions](#open-decisions)). This version is merged into `main` before
any experiment is run, so the commit timestamp records the plan ahead of the
results. From then on, any change is made in a new commit, listed under
[Deviations](#deviations-from-this-protocol), and reported in the paper.

**Software under test:** this repository. Every result file records the
commit hash it was produced from (see [results_schema.md](results_schema.md)).
The frozen protocol is released as v0.2.0 ("protocol frozen"), which gives it
a Zenodo DOI and timestamp. v1.0.0 is released after the experiments.

---

## 1. Aim

Measure how well the pipeline removes identifying metadata from DICOM files,
how much the independent verifier adds on top of the de-identification
rules, and what the privacy safeguards cost in research utility.

This is a software evaluation. It does not test clinical outcomes, and no
result will be presented as proof of anonymity or of regulatory compliance.

## 2. Data

| Dataset | Used in | Notes |
|---|---|---|
| **MIDI-B** (Medical Image De-Identification Benchmark, NCI, on TCIA): DICOM files with synthetic identifiers planted, an answer key and an official scoring script | E1, E2(a), E4, E6 | Collections `MIDI-B-Synthetic-Validation` (216 patients) and `MIDI-B-Synthetic-Test` (322 patients): in total 538 patients, 605 studies, 708 series and 53,581 instances (Rutherford et al., arXiv:2508.01889). DOI: 10.7937/cf2p-aw56. Licence: CC BY 4.0 under the TCIA Data Usage Policy; citation required (confirmed on the TCIA collection page). Cite as: "Data in Support of the MIDI-B Challenge (MIDI-B-Synthetic-Validation, MIDI-B-Curated-Validation, MIDI-B-Synthetic-Test, MIDI-B-Curated-Test)", Version 1. Collection version: 1, updated 2025-05-02. Access date: 2026-07-02 (first download). The copy used in this repository's runs was downloaded again on 2026-11-28; both downloads are Version 1, and the checksums of the copy used are recorded in `results/datasets.json`. Sizes listed on TCIA: Synthetic Validation 7.63 GB, 216 subjects; Synthetic Test 11.09 GB, 322 subjects. Only the two Synthetic collections are used; the Curated collections are not. Scoring script: https://github.com/CBIIT/MIDI_validation_script pinned at commit `ccc0939317d5ffd14edda33bc04641490d6f2254` (2026-06-22; latest tag v3.14), also written to each `run.json`. The test answer key is public, so the test set is run once, at the frozen commit, and never used for tuning. File checksums are written to `results/datasets.json` by the scripts. **Never committed to git.** Splits: see 2.1. |
| **Synthetic cohort** (part of this study, built by `experiments/cohort.py`; `dicom-deid synth` is not used): 100 synthetic patients with 3 to 5 studies each, including at least 20 children under 2 years at their first study and at least 5 patients over 90, generated with seed `20261125` | E3, E7 | Generated, never downloaded; the seed and generator commit are recorded. |
| **Seeded-identifier set**: 200 planted synthetic identifiers in at least 20 synthetic files, seed `20261125` | E2(b) | See E2(b). |
| **Hospital files**: modified real patient files, approximately 100 records (see 2.0) | E2(b), E4, E6 (on site only, after the freeze) | Stay on the hospital's server in Pakistan; only aggregate results leave. Not used in E1, E3 or E7. |
| **Attribute list** of everything the pipeline removes or changes | E5 | Produced from the de-identification rules at the frozen commit. |

### 2.0 Data derived from real sources (modified)

Some modified patient files from a partner hospital in Pakistan are
used in this study, and in no other study. They come from real patients. The
modification is not proof of anonymity.

- **Use.** On site only, in E2(b), E4 and E6, run after the freeze from the
  v0.2.0 release. They are not used in E1 (there is no answer key for them),
  E3 (the synthetic cohort covers it) or E7 (the true ages were replaced with
  dummy values).
- **Earlier tests.** Tests run at the hospital before the freeze are not part
  of this study and are not reported.
- **Consent.** Obtained from each patient individually. A patient's records
  were provided to us only after that patient gave approval, so records
  arrive as and when approvals are given.
- **Approval.** Written approval on 8 June 2026 by the hospital's ethics and
  compliance team, before any records were released.
  No reference number is recorded.
- **How the files were modified before handover.** At the hospital's
  premises, before the joint teams collected them, partly by hand and partly
  with Python tools that generate dummy IDs and dummy information for each
  record. All required fields were replaced with dummy data, following the
  doctors' instructions and the 18 mandatory identifier fields of the global
  standard. The hospital holds the key to the modification and does not give
  it to us. The Python tools are not part of this repository, by choice: the
  modification was done at the source hospital, which holds the key.
- **Counts.** Approximately 100 records, as of 29 November 2026. Records
  arrive in batches on demand, so there is no single access date; each
  batch's date and counts are logged.
- **Storage.** The files stay on the hospital's dedicated colocation server in
  Pakistan and never leave the country. Temporary copies made for a run are
  deleted after each run. Nothing from the files enters the repository, logs
  or this project's cloud accounts.
- **Input manifest.** Before each run, a manifest of SHA-256 hashes of the
  input files is written on site. The manifest stays on site; only its own
  SHA-256 and the file and patient counts are exported.
- **What leaves the site.** Aggregate results only, in the
  [results_schema.md](results_schema.md) format: counts, rates with 95%
  intervals, timings and quarantine reasons. No dates, ages, names, IDs, UIDs,
  file names or attribute values. Any modality or category cell with fewer
  than 5 files is suppressed. The hospital's compliance team reviews each
  export before it leaves.
- **Reporting.** Hospital results are reported separately from the MIDI-B and
  synthetic-cohort results.
- The only DICOM files in this repository are five public Rubo Medical demo
  samples in `tests/data/dicom/` (patient name "Rubo DEMO"). They are used by
  the test suite only, in no experiment.

**Data citation.** Rutherford, M. W., Nolan, T., Pei, L., Wagner, U., Pan, Q.,
Farmer, P., Smith, K., Kopchick, B., Opsahl-Ong, L., Sutton, G., Clunie, D. A.,
Farahani, K., & Prior, F. (2025). Data in Support of the MIDI-B Challenge
(MIDI-B-Synthetic-Validation, MIDI-B-Curated-Validation,
MIDI-B-Synthetic-Test, MIDI-B-Curated-Test) (Version 1) [Data set]. The Cancer
Imaging Archive. https://doi.org/10.7937/cf2p-aw56

### 2.1 Tuning and test discipline

- De-identification and verifier rules, and the tuned comparator
  configuration (E1), may be developed **only** on the MIDI-B **validation**
  set.
- The MIDI-B **test** set is run **once**, at the frozen commit, after all
  development has stopped. If that run fails for a technical reason (crash, not a
  score), the fix and the re-run are reported as a deviation.
- No rule is added, removed or changed after the test-set results are seen.

## 3. Experiments

**No success thresholds are set.** Each experiment instead pre-specifies its
primary metric, and the paper reports it whatever its value:

| Experiment | Primary metric |
|---|---|
| E1 | Pass rate per MIDI-B category (and overall) on the test set |
| E2(a) | Share of E1 failures caught by quarantine |
| E2(b) | Verifier sensitivity per planting location |
| E3 | Linkage, collision and interval checks (expected 100% / 0 / 0 days) |
| E4 | Quarantine rate per modality and per reason |
| E5 | Cohen's kappa between the two raters |
| E6 | Files per second (median of 5 runs) |
| E7 | Age error and share of unique records, per profile |

Unless stated otherwise, proportions are reported with counts, denominators
and **95% Wilson score confidence intervals**. Files from one patient are not
independent, so file-level results are also given per patient where the
data allows (cluster bootstrap by patient, 2,000 resamples, as a sensitivity
analysis).

### E1: Metadata de-identification on MIDI (headline result)

- **Question.** How well does the pipeline remove patient data on a public
  benchmark others also use?
- **Method.** Run the pipeline (basic profile) on the MIDI test set. Score the
  output with MIDI's official scoring script against the answer key.
- **Metrics.** Pass/fail rate per MIDI category and overall, as produced by
  the scoring script, with 95% CIs.
- **Comparison.** pydicom's `deid` package on the same files, scored with
  the same script, run twice: once with its default recipe, and once with a
  recipe tuned on the validation set only. Its version and both recipes are
  recorded. RSNA CTP is added only if time allows, under the same rules, and
  reported as a deviation if added.
- **Primary metric.** Per-category pass rate with 95% CIs. No threshold.

### E2: Does the verifier catch what the rules miss? (main contribution)

- **Question.** When the de-identification rules miss an identifier, does the
  independent verifier stop the file from being released?
- **E2(a), on MIDI.** For every file that E1 scores as still leaking, check
  whether the pipeline quarantined it.
  Primary metric: share of leaking files that were quarantined, with 95% CI.
  These are the mistakes that never leave the pipeline.
- **E2(b), seeded identifiers.** Plant 50 synthetic identifiers in each of 4
  locations, 200 in total, spread over at least 20 synthetic files (seed
  `20261125`):
  1. top-level attributes;
  2. nested sequences;
  3. private tags;
  4. free-text attributes.
  The plants are generated from this specification, independently of the
  de-identification and verifier rules.
  Primary metric: verifier sensitivity per location and overall, with 95%
  CIs. Secondary: false-positive rate on files with no plant.
- **E2(b) on the hospital files.** Run on site, after the freeze. Take a
  seeded random sample of files from the on-site manifest and make temporary
  copies. In each copy, plant that file's own identifying values in the same
  four locations (top-level attribute, nested sequence, private tag and free
  text), with the same counts and seed rule as the synthetic E2(b): 50 per
  location, 200 in total, spread over at least 20 files, seed `20261125`. The
  copies are deleted on site when the run ends. Results are reported
  separately (see 2.0).
- **No success threshold.**

### E3: Longitudinal linkage and time intervals

- **Question.** After pseudonymisation, are a patient's scans still linked,
  with the gaps between them unchanged?
- **Method.** The synthetic cohort (100 patients, 3 to 5 studies each, known
  dates), basic and utility profiles.
- **Metrics.**
  - Linkage: every patient keeps exactly one token (expected 100%).
  - Collisions: no two patients share a token (expected 0).
  - Intervals: every gap between two studies of one patient is unchanged to
    the day (expected 100%; any non-zero error is reported with its size).
- **Expected result.** All three expectations met; any failure is reported as a defect, not a threshold miss.

### E4: Quarantine volume and reasons

- **Question.** How many files are held back for review, and why?
- **Method.** From the E1 run, count quarantined files by modality (CT, MR,
  US, and so on) and by recorded reason (`status_reason`: burned-in text risk,
  residual-identifier check failed).
- **Metrics.** Quarantine rate per modality and per reason, with 95% CIs.
  Ultrasound is reported separately because of its role in obstetrics.
- **Hospital files.** They have no E1 run, so the same counts come from a
  separate ingest on site, after the freeze. The on-site results are reported
  separately, with the hospital server's hardware stated (see 2.0). Any
  modality or reason cell with fewer than 5 files is suppressed.
- **No success threshold.**

### E5: Clinical relevance of removed attributes

- **Question.** Which removed or changed details would clinicians need?
- **Raters.** Dr. Syeda Sana Ali (Specialist Obstetrician and Gynaecologist,
  Al Tadawi Specialty Hospital, Dubai, UAE) and Dr. Syeda Itrat Fatima
  (Senior Clinical Fellow, Paediatrics, Addenbrooke's Hospital, Cambridge, UK).
- **Method.** The two raters, independently and without seeing each other's
  ratings, rate every attribute the pipeline removes or changes:
  *essential*, *useful* or *not needed*, with a one-line reason.
- **Dr. Itrat Fatima's two forms.** She rated in two clinical roles and filled
  one form for each. Her Paediatrics form is primary because it matches her
  clinical role; her Paediatrics and Oncology form is a sensitivity analysis.
  This was fixed after an informal agreement check on the returned forms and
  before the E5 script ran. Her agreement with herself across the two forms is
  reported separately and is not counted as inter-rater agreement.
- **Limitations, stated in the paper.** Both raters are co-authors and
  therefore not independent of the study. Neither is a radiologist, and no
  radiologist rated the attributes, so the ratings reflect the needs of
  obstetric and paediatric users of imaging, not of image interpretation.
- **Metrics.** Cohen's kappa with a 95% bootstrap CI (primary), and linearly
  weighted kappa (secondary, because the scale is ordered), between Dr. Itrat
  Fatima's Paediatrics form and Dr. Sana Ali's form. The same statistics for
  the Paediatrics and Oncology form are the sensitivity analysis. Disagreements are
  resolved by discussion after kappa is computed; both the independent and
  the resolved ratings are published.
- **No success threshold.**

### E6: Performance

- **Question.** How fast is the pipeline?
- **Method.** Time the full ingest on a stated machine (CPU, RAM, disk, OS,
  Python version recorded). 5 runs after one warm-up run, on the MIDI-B
  validation set.
- **Metrics.** Files per second and MB per second (median and range over the
  5 runs) and peak memory. Peak memory is the process's peak resident set size, read with `psutil` (an
  experiment-only dependency, version recorded).
- **Hospital files.** The same timing is run on the hospital's server, after
  the freeze. The on-site results are reported separately, with the server's
  hardware stated (CPU, RAM, disk, OS and Python version; see 2.0).
- **No success threshold.**

### E7: Age accuracy versus re-identification risk

- **Question.** How wrong does a patient's age become under each
  de-identification profile, and does keeping exact age make records easier
  to single out?
- **Profiles.**
  - *basic*: 10-year age band, ages 90 and over collapsed into `90+`.
  - *utility*: `PatientAge` kept in its finest DICOM unit (days, weeks, months
    or years), computed at the study date, with ages of 90 and over capped
    at `090Y`; size and weight kept.
- **Method.** The synthetic cohort, whose true ages are known, including
  the children under 2 and the patients over 90.
- **Metrics.**
  - Age error: absolute difference, in years, between the **true** age and
    the age the output allows; median and 95th percentile, reported
    separately for children under 2, adults under 90 and patients aged 90
    and over. Error is always measured against the true age, never against
    a capped or banded value. For *basic* the age allowed is the band
    midpoint (`0-9` is 4.5 years, `10-19` is 14.5, and so on). For the
    `90+` band, and for *utility* at 90 and over, the age allowed is 90 (the
    value written as `090Y`), so the error is `true age - 90`. Patients
    aged 90 and over are reported separately and the paper explains that
    the cap, not the pipeline, causes their error. For *utility* below 90
    the age is kept exactly, so the error is 0. Children under 2 are the
    group where the profiles differ most.
  - Uniqueness: share of records that are unique (k = 1) and share with
    k < 5, over four quasi-identifiers (age as kept by the profile,
    PatientSex, Modality, and study year-month after date shifting), under
    each profile. The **primary unit is one study**, the unit of release.
    Secondary: the share of patients with at least one unique study.
- **No success threshold.**

### E8: reserved (see Deviation 9)

Earlier drafts listed here "AI-agent use of de-identified data (OctoTools)". That is future work F1 and out of
scope for this study. The experiment names E8 and E9 are used for the machine-learning extension described in Deviation 9.

## 4. What we will not do

- Tune any rule on the MIDI test set, or re-run the test set to improve a score.
- Drop files, categories or patients from the results without reporting them.
- Report a percentage without its count and denominator.
- Describe the results as anonymisation, as regulatory compliance or as
  clinical validation.
- Claim anything about burned-in pixel text beyond what the quarantine rule
  does: pixel data is not inspected.

## 5. Reproducibility

Each experiment has one script under `experiments/` (E1 to E7). Each script
writes its results and the commit hash, configuration, seed, dataset
checksums and software versions it ran with (see
[results_schema.md](results_schema.md)). Separate scripts rebuild every figure
from the saved results alone. The README section "Reproducing the paper"
gives the exact commands.

## Open decisions

All resolved; the protocol is frozen.

| # | Where | Decision | Answer |
|---|---|---|---|
| 1 | E7, age error | Age allowed by the `90+` band | Resolved: 90 (`090Y`); error is `true age - 90` |
| 2 | E7, uniqueness | Unit of a record | Resolved: one study (primary); patients with a unique study (secondary) |
| 3 | Section 2 | MIDI-B licence check, collection version, access date, scoring script commit hash | Resolved: CC BY 4.0 (TCIA Data Usage Policy); version 1 (2025-05-02); access date 2026-07-02 (first download), re-downloaded 2026-11-28 for this repository's runs; scorer pinned at `ccc0939` |
| 4 | E5 | Hospital of the two raters | Resolved: Dr. Sana Ali, Al Tadawi Specialty Hospital, Dubai, UAE; Dr. Itrat Fatima, Addenbrooke's Hospital, Cambridge, UK |
| 5 | E5 | Titles of the two raters | Resolved: Specialist Obstetrician and Gynaecologist (Dr. Sana Ali); Senior Clinical Fellow, Paediatrics (Dr. Itrat Fatima) |
| 6 | Section 2.0 | Which experiments (E1 to E7) use the modified hospital files | Resolved: E2(b), E4 and E6, on site only, after the freeze; not E1, E3 or E7 |
| 7 | Section 2.0 | Consent and its scope; ethics or institutional approval (issuing body, reference, date, or state that none exists) | Resolved: consent is per patient; written approval on 8 June 2026 by the hospital's ethics and compliance team; no reference number recorded |
| 8 | Section 2.0 | Exactly how the files were modified before handover; file and patient counts | Resolved: dummy data per the doctors' instructions and the 18-field standard; tools kept outside the repository; approximately 100 records |
| 9 | Section 2.0 | Where the files are held | Resolved: the hospital's dedicated colocation server in Pakistan; never leaves the country |
| 10 | E5 | Which of Dr. Itrat Fatima's two forms is primary | Resolved: Paediatrics is primary (matches her clinical role); Paediatrics and Oncology is a sensitivity analysis; fixed after an informal agreement check and before the E5 script ran |

## Deviations from this protocol

Each deviation is listed here with its date, what changed, why, and which
results it affects.

**1. 2026-11-29. E7: the age error of the utility profile below 90 is not 0.**
- *What changed.* The sentence in E7, "For *utility* below 90 the age is kept
  exactly, so the error is 0", is wrong. A DICOM Age String holds whole units
  (days, weeks, months or years), so the age written under the utility profile
  is rounded down to its unit. Its error below 90 is up to one unit: under one
  month for infants, under one year for adults. E7 measures against the
  continuous true age (days between birth and study date, divided by 365.25),
  as the protocol's own rule requires ("Error is always measured against the
  true age"). The measurement is unchanged; only the expected value is
  corrected.
- *Why.* The sentence assumed an exact age could be stored, and DICOM cannot
  store one.
- *Results affected.* E7 age error for the utility profile below 90, which is
  reported as measured and not as 0. The basic profile, patients aged 90 and
  over, and the uniqueness results are not affected.
- *Timing.* Decided before any E7 result was produced for reporting. On the
  same day a dry run of the E7 script on the synthetic cohort was made to check
  that it ran at full size; its output was deleted and is not used in any result.

**2. 2026-11-29. Clarification: "from the v0.2.0 release" means at or after v0.2.0.**
- *What changed.* Section 2.0 says the on-site runs happen "from the v0.2.0
  release". The experiment scripts were added to the repository after v0.2.0,
  so no run can come from v0.2.0 itself. The sentence is read as "at or after
  v0.2.0", and the exact commit of every run is recorded in its `run.json`.
- *Why.* The scripts could only be added after the protocol was frozen.
- *Results affected.* None. The protocol and the analysis plan are unchanged;
  only the tooling was added. This applies to every experiment, including the
  on-site runs.

**3. 2026-11-30. E5: the raters' consensus meeting took place before the official kappa run.**
- *What changed.* E5 says disagreements are resolved by discussion after kappa
  is computed. The two raters met on 2026-11-30 and resolved their 8
  disagreements (of 63 attributes) before the official kappa run, because the
  pull request holding the E5 script was still waiting to be merged.
- *Why.* The script could only be run from a merged commit, and the meeting
  could not wait for the merge.
- *Results affected.* None expected. Kappa is computed only from the raters'
  independent forms, which were not changed: the official run records their
  SHA-256 in `run.json`. The resolved ratings are reported as resolved ratings
  and kept apart from the independent ones.

**4. 2026-11-30. E1: the tag `v0.3.0` ("development complete") is the gate for the Test run.**
- *What changed.* Section 2.1 says the MIDI-B Test set is run once, at the
  frozen commit, after all development has stopped. That rule is made
  checkable. The E1 script refuses the Test split unless the tag `v0.3.0`
  exists and HEAD is at or after it. `v0.3.0` is created only after every
  experiment script is merged, the pipeline's rules have been checked against
  the standard's de-identification table (PS3.15 Table E.1-1) with every gap
  fixed, and E1 and E2(a) have been developed and rerun on the Validation set.
  The tag `v0.2.0` (the frozen protocol) alone is not enough. The script also
  refuses without `--confirm-test-run`, and refuses a second Test run unless a
  deviation is named.
- *Why.* To show that nothing was tuned on the Test set.
- *Results affected.* None. No analysis choice changes; a lock is added.

**5. 2026-11-30. Clarification: what counts as a leaking file in E2(a), and E2(a) reports two rates.**
- *What changed.* E2(a) says "every file that E1 scores as still leaking" without
  defining it. A file is leaking if at least one HIPAA-category check of the
  official MIDI-B scorer failed with the action `text_removed`, `date_shifted`,
  `pixels_hidden` or `uid_changed`. A failed retention check (a check that
  expects an attribute to be kept) is not a leak. E2(a) reports two rates, each
  with a 95% CI: the share of leaking files that were quarantined (the primary
  metric), and the share of files with no such failed check that were
  quarantined anyway.
- *Why.* The scorer also fails files for retention checks, which expose no
  identifier. The capture rate alone cannot show what quarantine costs: a
  pipeline that held every file would score 100%.
- *Results affected.* E2(a) only. The development run on the Validation set,
  which is not a result for reporting, gave 90.8% of leaking files and 43.2% of
  the other files quarantined. The paper reports the Test values of both rates.
  The definition was fixed on the Validation set, before any Test run.

**6. 2026-11-30. The pipeline's rules were checked against every row of PS3.15 Table E.1-1, and every gap was fixed.**
- *What changed.* The pipeline removed attributes by a list of about 45 names
  plus generic rules by VR, and had not been checked against the standard's
  table. Table E.1-1 (edition 2026e, 656 attributes) is now checked row by row:
  the pipeline is run on a dataset that carries every attribute, and each
  outcome is compared with the row's Basic Profile code (X removed; Z emptied or
  a dummy; D a dummy; U a remapped UID). Of the 654 rows the check can build,
  the earlier rules left 352 as gaps (355 when the attributes sit inside a
  sequence), among them Clinical Trial Time Point ID (code Z) and Description
  (code X). After the change there are none, for the basic and the utility
  profile, at the top level and inside sequences. The rules now follow the table
  (`src/dicom_deid/ps315.py` and the data in `ps315_e11.py`, built from the
  standard's page by `tools/build_ps315_table.py`). `python -m
  dicom_deid.ps315_check` repeats the check.
- *What the pipeline keeps on purpose.* Three options of the standard are used,
  and the attributes they cover are listed in the code and the tests: dates and
  date-times are shifted and a time of day is kept (Retain Longitudinal
  Temporal Information Modified Dates Option); the study, series and protocol
  descriptions are kept with names and dates redacted (Clean Descriptors
  Option); the patient's sex is kept, and in the utility profile also age,
  size and weight (Retain Patient Characteristics Option). As PS3.15 E.1.1
  requires, the output declares the profile and these options in
  De-identification Method Code Sequence (0012,0064), with the code values and
  meanings of CID 7050 (scheme DCM): 113100 Basic Application Confidentiality
  Profile, 113105 Clean Descriptors Option, 113107 Retain Longitudinal Temporal
  Information Modified Dates Option and 113108 Retain Patient Characteristics
  Option. Patient Identity Removed is set to YES. A test checks the declaration
  and that it names exactly the options the table check allows.
- *Two smaller corrections.* A UID whose keyword ends in "ClassUID" was left
  unchanged; only SOP class UIDs stay now, and a device's class UID is
  remapped. Two existing tests pinned behaviour the table forbids (a Request
  Attributes Sequence kept with its names emptied; a planted identifier in
  Derivation Description, which the table removes) and were changed.
- *Why.* The reviewer agreed on 2026-11-30 that the missing rule for the
  clinical-trial attributes is a defect against the standard, not a score
  chase, and asked for every row to be checked and every gap fixed in one pull
  request, before `v0.3.0`.
- *Results affected.* E1 and E2(a) on the Validation set, which are rerun with
  the new rules and reported in both versions. Nothing here touches the Test
  set. The official E3, E7, E2(b) and E5 results were produced with the earlier
  rules and are not rerun by this entry. The preprint v1 reports E3, E7, E2(b)
  and E5 at the commits recorded in their `run.json` files. For v1.0.0 and the
  journal version, E3, E7 and E2(b) are rerun on the rules of `v0.3.0` and
  reported as primary; if anything changes, both are reported with the reason.

**7. 2026-12-03. E1: the comparison with pydicom's `deid` package is not run.**
- *What changed.* E1 compares the pipeline with pydicom's `deid` package on the
  same files, scored with the same script, with its default recipe and with a
  recipe tuned on the Validation set only. No script for this comparison was
  written before `v0.3.0`, and it is not run. E1 reports the pipeline alone.
  The comparison is listed as future work.
- *Why.* The comparison was not scripted before development stopped. Writing
  it after the tag, tuning a recipe and running the Test set for it within the
  time available would add a second analysis built after the pipeline's Test
  results were seen, which the frozen protocol is meant to avoid.
- *Results affected.* The E1 comparison rows only. The pipeline's own E1 run on
  the Test set (once, at `v0.3.0`, 2026-12-03) is not affected. RSNA CTP, which
  E1 allowed only if time permitted, is not added either.

**8. 2026-12-06. De-identification: Retain Patient Characteristics Option (113108) is declared only by the utility profile, which keeps every characteristic; the basic profile empties Patient's Sex.**
- *What changed.* `v0.3.0` declared 113108 on the output of both profiles but kept
  only Patient's Sex in the basic profile, and only sex, age, size and weight
  in the utility profile. PS3.15 E.3.7 says that under this option "information
  about age, sex, height and weight and other characteristics present in the
  Attributes shall be retained, as described in Table E.1-1", so the option
  does not allow keeping a subset. After this change the basic profile does
  not use the option: Patient's Sex (0010,0040), code Z, is emptied, the
  characteristics stay removed, and 113108 is not declared. The utility
  profile declares 113108 and keeps every attribute that Table E.1-1 marks K
  and that is present (sex, size, weight, ethnic group, smoking and pregnancy
  status, and the others), at the top level; age is still written as an exact
  age from the dates, capped at 90. Tokens, UIDs and date shifts are unchanged,
  so outputs stay linkable with `v0.3.0` outputs.
- *Why.* The reviewer could not confirm that declaring 113108 while keeping a
  subset conforms, and the text of E.3.7 says it does not. A test now checks
  each profile against the table, the declaration of each profile, and that a
  profile declares an option exactly when the table check shows it using it.
- *Results affected.* None of the reported results: every official run was made
  at `v0.3.0` or earlier, and the Test set is not run again. Until a release
  contains this change, the paper states it as a limitation of the `v0.3.0`
  basic-profile output. The E7 uniqueness figure for the basic profile uses
  Patient's Sex as a quasi-identifier and would change if E7 were rerun on the
  new rules; it is not rerun for the preprint. Deviation 6 describes the rules
  as of `v0.3.0`; this entry replaces its sentence on Patient Characteristics.


**9. 2026-12-09 (takes effect at the freeze of the E8 and E9 addendum). Scope: E8 and E9 are added.**
- *What changed.* Two experiments are added after the v0.2.0 freeze: E8 (a learned text detector inside the verifier, compared with the rule-based burned-in check) and E9 (a downstream model trained on de-identified age labels). The former E8 (OctoTools) stays future work and is renamed F1. Their own protocol is frozen before they run.
- *Why.* The scope grew after the benchmark results were known; the extension answers whether learned methods add safety over rules.
- *Results affected.* None: E1 to E7 and every reported number are unchanged.

**10. 2026-12-09 (takes effect at the freeze). E8: the MIDI-B Test set is scored a second time.**
- *What changed.* The Test set was scored once for E1 at v0.3.0. E8 scores it once more at a later tagged release, with every E8 setting frozen beforehand on Validation and synthetic data.
- *Why.* E8 needs the benchmark's own answer key for files whose pixels must be hidden.
- *Results affected.* E1 is not rerun and is unchanged. E8 is reported with this statement.

**11. 2026-12-09 (takes effect at the freeze). Compute: E8 and E9 run on an AWS GPU instance.**
- *What changed.* E8 and E9 use one instance type and one disk image for development and final runs, recorded in each result file. Earlier experiments ran on other machines.
- *Why.* A text detector and an image model need a GPU to run in reasonable time.
- *Results affected.* E8 speeds are not comparable with E6.

**Pending agreement (not numbered). 2026-12-16. Wording: the source hospital is no longer named.**
- *What changed.* The hospital that provided the modified files of section 2.0 is now called "a partner hospital in Pakistan" or "the hospital". Its name and city, and the name of the person who leads its ethics and compliance team, are removed from this protocol, from `docs/aws_runs.md` and from the docstring of `experiments/e4_quarantine.py`. Nothing else changes: the same files, the same on-site experiments (E2(b), E4 and E6), and the same storage and export rules.
- *Why.* Public files of the study do not need to name the hospital, and the paper does not name it. The frozen text at `v0.2.0` is not changed, so that tag and its archived copy on Zenodo still name the hospital; this change stops new public files from naming it, but cannot remove the name from those earlier copies.
- *Results affected.* None. Hospital results are reported separately (section 2.0, Reporting) and are not among the results reported in the paper.
