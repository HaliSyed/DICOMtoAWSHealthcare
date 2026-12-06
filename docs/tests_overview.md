# Tests and experiments: overview

One page listing every kind of test and experiment in this project: what it is, why it exists, which data it uses,
when it runs and where the full details are. It is an index. Methods are in [docs/protocol.md](protocol.md), each
automated test is described in [TESTING.md](../TESTING.md), and results are reported in the paper, not here.

## 1. Two kinds of testing

| Kind | Purpose | Data |
|---|---|---|
| **Software tests** | Prove that the code does what it should, every time it changes | Small synthetic files made for the tests |
| **Study experiments (E1 to E7)** | Measure how well the pipeline works, once, under a frozen protocol, for the paper | Public MIDI-B benchmark, the synthetic cohort, clinician ratings and, on site only, hospital files |

Software tests run again and again. An official experiment run happens once, from a tagged release, and is repeated only
through a dated deviation in the protocol.

## 2. Software tests

| Test | What it checks | When it runs | Details |
|---|---|---|---|
| Unit and integration tests (`pytest`) | Pseudonyms, de-identification rules, both profiles, the verifier, reading DICOM, the pipeline and database, and every experiment script | Before every push, and in CI | [TESTING.md](../TESTING.md) section 3 |
| End-to-end run and leak scan | Synthetic files go through the full pipeline, then `scripts/leak_scan.py` independently re-reads the output; it must print `Leaks found: 0` | In CI, and by hand before a release | [TESTING.md](../TESTING.md) sections 4.1 and 4.2 |
| PS3.15 Table E.1-1 check | The pipeline's rules match the DICOM standard's de-identification table, attribute by attribute | In the pytest suite | [TESTING.md](../TESTING.md), `tests/test_ps315_table_e11.py` |
| MIDI-B scorer pin | The benchmark's scoring script is the exact pinned version, so scores stay comparable | In the pytest suite | [docs/midi_b.md](midi_b.md) |
| Real vendor and sample files | Files from real scanners (bundled with pydicom, no patient data) decode and de-identify without errors | In the pytest suite | [TESTING.md](../TESTING.md) sections 4.3 and 4.4 |
| PostgreSQL | The database layer works on PostgreSQL as well as SQLite | By hand, with a throwaway server | [TESTING.md](../TESTING.md), `tests/test_postgres.py` |
| Repository hygiene | No secrets and no ignored files in what is pushed | Every push, in `tools/sync_to_main.py` | [TESTING.md](../TESTING.md) section 4.6 |

CI (`.github/workflows/tests.yml`) runs the pytest suite and the end-to-end leak scan on Ubuntu, macOS and Windows with
Python 3.11 and 3.12, on every pull request and every push to `main`.

## 3. Study experiments

All seven are defined in [docs/protocol.md](protocol.md) section 3 before they are run. None has a success threshold: the
primary metric is reported whatever its value.

| Experiment | What it measures | Why it matters | Data | Where it runs |
|---|---|---|---|---|
| **E1** | Share of benchmark checks passed, per category (DICOM, HIPAA, TCIA rules) | The headline result, on a public benchmark others also use | MIDI-B Test | AWS, once |
| **E2(a)** | Share of files still leaking after de-identification that the verifier held back | Shows whether the safety net stops what the rules miss | MIDI-B Test (from the E1 run) | AWS, once |
| **E2(b)** | Verifier sensitivity for identifiers planted in four places: top-level attributes, nested sequences, private tags and free text | Tests the verifier on leaks of known type and place | Synthetic files; on site, temporary copies of hospital files | Laptop; hospital server |
| **E3** | Each patient keeps one token, no two patients share one, and gaps between studies survive date shifting | Research needs a patient's scans to stay linked in time | Synthetic cohort | Laptop |
| **E4** | How many files are quarantined, and why, per modality | Quarantined files need manual review, so the volume is a real cost | MIDI-B Test (from the E1 run); hospital files on site | AWS; hospital server |
| **E5** | Agreement between two clinicians on which removed attributes matter clinically | Shows what the pipeline takes away that clinicians may need | Clinician ratings of the attribute list (no patient data) | Laptop |
| **E6** | Speed: files per second, MB per second and peak memory | Shows whether the pipeline is practical at hospital volume | MIDI-B Validation; hospital files on site | Laptop; hospital server |
| **E7** | Age error and how unique records stay, under each profile | The trade-off between keeping age and the risk of singling a patient out | Synthetic cohort | Laptop |

### Data used

- **MIDI-B** is a public benchmark of synthetic DICOM files with planted identifiers, an answer key and an official scoring
  script ([docs/midi_b.md](midi_b.md)). Its **Validation** split is used for development and may be run any number of
  times. Its **Test** split is run once, after development has stopped.
- **The synthetic cohort** is generated from a fixed seed by `experiments/cohort.py`: made-up patients with known ages and
  dates.
- **Hospital files** are processed only on the hospital's own server, under protocol section 2.0. The files and the
  manifest stay on site. Only aggregate results leave, with any cell under 5 suppressed, and they are reported separately
  from MIDI-B and the synthetic cohort. No hospital data enters this repository or any cloud service.

### Status

| Experiment | Status |
|---|---|
| E1, E2(a), E4 on MIDI-B Test | Run once, 3 Dec 2026, from tag v0.3.0 |
| E2(b), E3, E7 on synthetic data | Run, and re-run at v0.3.0 with identical output |
| E5 | Run; agreed ratings recorded after the consensus meeting |
| E6 on MIDI-B Validation | Run on the laptop, 3 to 4 Dec 2026, from tag v0.3.0 |
| E2(b), E4, E6 on hospital files | Pending the on-site visit |

Where each official run was done, and what ran on AWS, is recorded in [docs/aws_runs.md](aws_runs.md).

## 4. Where the details are

| You want | Look in |
|---|---|
| Exactly how an experiment is run, and every change since the freeze | [docs/protocol.md](protocol.md) |
| What each automated test proves, defects found, and what is not tested | [TESTING.md](../TESTING.md) |
| The format of each result file | [docs/results_schema.md](results_schema.md) |
| How MIDI-B is obtained, pinned and scored | [docs/midi_b.md](midi_b.md) |
| The terms used on this page | [docs/WIKI.md](WIKI.md) section 10 |
| The results | The paper (see "How to cite" in [docs/WIKI.md](WIKI.md)) |
