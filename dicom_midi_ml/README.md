# dicom_midi_ml

Two pre-specified experiments that extend the DICOM de-identification study (software: [DICOMtoAWSHealthcare](https://github.com/HaliSyed/DICOMtoAWSHealthcare), release v0.3.0, doi:10.5281/zenodo.24782506).

- **E8**: a pretrained text detector inside the verifier, compared with the header rule for files with identifying text burned into the pixels, on MIDI-B.
- **E9b**: a small brain-age network on public IXI MRI, trained with exact, basic-profile and utility-profile age labels, to compare label quality. The pretrained network planned first failed its check four times and is not used.

Release v0.6.0, doi:10.5281/zenodo.25188992. Paper version 3: doi:10.5281/zenodo.25066500. Synthetic data (3,600 images, CC BY 4.0): doi:10.5281/zenodo.25135442.

Record: every experiment, passed or failed, has a page in [docs/experiment-record/](docs/experiment-record/README.md); every deviation from the protocol, 1 to 19, is in [docs/deviation-annex.md](docs/deviation-annex.md); supplement tables are in [docs/supplement/](docs/supplement/); what did not go as planned is in [docs/negative_findings.md](docs/negative_findings.md). Every measured number here is read from a result file and checked by `tools/check_numbers.py`.

## E8: what is compared

Question: does a pretrained text detector in the verifier catch files with identifying text burned into the pixels that the header rule misses, and at what cost in clean files held back?

| Method | Holds a file back when |
|---|---|
| 1. Rule baseline | the header rule of release v0.3.0 flags it (a header tag and a modality list; pixels are not read) |
| 2. Any text | the detector reads any text in the pixels at or above the threshold |
| 3. Text matches header | text read in the pixels matches an identifier in the file's own header |
| 4. Presidio | the Presidio DICOM image redactor finds an entity to redact (development figures only; not run on Test, Deviation 17) |
| 5. AWS pipeline | Amazon Rekognition reads text and Amazon Comprehend Medical finds an identifier in it (development figures only; not run on Test, Deviation 17) |
| 6. Rule, or any text where the rule is blind | method 1 flags it, or its modality is CR, DX or MG and the detector reads any text |

**Primary comparison (fixed before any Test result, confirmed by the authors on 10 Dec 2026).** Method 6 is judged better than method 1 only if both hold:
1. on the synthetic leaking files, method 6 holds back at least **X = 20 percentage points** more than method 1, with the paired 95% interval of the difference above 0;
2. on the clean files of MIDI-B Test, method 6 holds back at most **C = 2%**.

**Clarification of where each part is measured.** The 20-point part is measured on synthetic leaking files. The 2% part is measured on the clean files of MIDI-B Test. The Test files whose pixels must be hidden are too few to decide anything; they are reported as counts with exact intervals and are not used for the decision.

**Why method 6.** On MIDI-B Validation the header rule flagged 2 of the 35 files whose pixels must be hidden, and 26 of 23,921 files in all. Every one of those 35 files is CR, DX or MG.

## Frozen values

| Value | Frozen at | How it was fixed |
|---|---|---|
| X | 20 percentage points | before any Test result; confirmed by the authors |
| C | 2% of clean files | before any Test result; confirmed by the authors |
| Detector confidence threshold | 0.3 | **chosen after seeing data** (Deviation 16) |
| Detector | docTR 1.2.0 with torch 2.15.0 | chosen on Validation; versions pinned in `requirements-e8-lock.txt` |

**The 99% rule was not met.** The threshold was to be the largest one at which method 3 holds back at least 99% of synthetic leaking files. No threshold met this. First run: at most 67.3% (404 of 600). After the one allowed revision (Deviation 15), on a fresh set: at most 72.2% (433 of 600 at threshold 0.3), with 0 of 600 harmless and 0 of 600 clean files held back. The rule was not loosened. The threshold 0.3 is the largest value that gives the highest measured rate inside the clean limit; it is a reporting value chosen after seeing data, and the paper says so.

**Method 6 on clean files: option B.** There is no clean CR, DX or MG Validation file outside the development sample and the synthetic sources, so the false-alarm side of method 6 could not be checked before the Test run. Both the pooled rate and the rate among clean CR, DX and MG files are reported from the Test run. Known beforehand: at the frozen threshold, text was read in 26 of the 56 clean source files.

## Results, every experiment (passed and failed)

| Experiment | Pre-set rule or metric | Result | Outcome |
|---|---|---|---|
| E1 metadata de-identification, MIDI-B Test | pass rate, no threshold | 5,643,566 of 8,035,948 checks passed (70.2%) | reported as measured |
| E2(a) leak capture, MIDI-B Test | share of leaking files held back | 18,816 of 20,385 (92.3%) | reported as measured |
| E3 linkage, basic profile | 100% linkage, 0 collisions, 0 days error | 100.00% linkage, 0 collisions, 0 days | matched |
| E4 quarantine volume, MIDI-B Test | rate per modality and reason | 22,663 of 29,660 files held back for any reason | reported as measured |
| E5 rater agreement | Cohen's kappa | 55 of 63 items agreed; kappa 0.74 (0.59 to 0.88) | reported as measured |
| E6 performance | files per second, median of runs | 28.2 files per second | reported as measured |
| E7 uniqueness | share of unique records per profile | basic 85.6%; utility 97.6% | reported as measured |
| E8 threshold tuning, run 1 | method 3 holds back at least 99% of synthetic leaking files | at most 67.3% | **rule not met** |
| E8 threshold tuning, run 2 (Deviation 15) | same rule, fresh set | at most 72.2% | **rule not met**; threshold chosen under Deviation 16 |
| E8 development arms on Validation | none (development only) | Presidio 9 of 35 pixel-text and 20 of 163 other files; AWS pipeline 12 of 35 and 1 of 163 | development figures from the Validation sample, which includes the 56 synthetic sources; not results |
| E8 dry run of the final runner, Validation | pipeline check only | pixel-text files: method 1 2 of 35, method 6 35 of 35; clean files: method 1 8 of 107, method 6 8 of 107 | pipeline ran; not a result |
| Rehearsal of the Test job script on Validation copies (13 Dec) | every pre-set condition of the rehearsal | every condition met; two process faults recorded (a log not copied before power-off; 6 minutes without a safety stop after a restart) | not a result; see `docs/experiment-record/E8-rehearsal.md` |
| E8 primary, 20-point part (synthetic leaking files) | method 6 at least 20 points above method 1, interval above 0 | method 1 0 of 600; method 6 520 of 600; difference 86.7 points (95% interval 82.0 to 91.2, over 56 source images); over 43 patients (Deviation 19): 81.5 to 91.8) | **this part met**; with the 2% part met on MIDI-B Test, method 6 is judged better than method 1 under the pre-set rule |
| E8 primary, 2% part (MIDI-B Test clean files) | method 6 holds back at most 2% | method 6 held back 182 of 29,633 (0.61%; 0.29 to 1.29%) of the clean files; method 1 103 of 29,633 (0.35%; 0.09 to 0.98%); among clean CR, DX and MG files method 6 held back 80 of 115 (69.6%) | **this part met**; with the 20-point part met, method 6 is judged better than method 1 under the pre-set rule |
| E8 Test files whose pixels must be hidden | counts with exact intervals, not used for the decision | method 1 1 of 27 (0.1 to 19.0%); method 2 27 of 27 (87.2 to 100.0%); method 3 15 of 27 (35.3 to 74.5%); method 6 27 of 27 (87.2 to 100.0%) | reported as measured; exact intervals; not used for the decision |
| SFCN development check, attempts 1 to 4 | correlation at least 0.80, mean absolute error at most 4.0 years, no subject off by more than 8 years | attempt 2: correlation 0.77, mean absolute error 6.38 years, largest error 14.5 years on 24 development subjects; attempt 3: correlation 0.71, mean absolute error 6.75 years, largest error 16.2 years on 24 development subjects; attempt 4: correlation 0.65, mean absolute error 5.62 years, largest error 12.2 years on 24 development subjects | **failed four times**; arm dropped |
| E9b sanity check (IXI, 488 subjects) | mean absolute error at most 10.0 years under exact labels, and better than predicting the mean age (baseline 14.47 years) with the interval above 0 | mean absolute error 6.25 years under exact labels on 488 subjects (mean-age baseline 14.47); improvement 8.22 years (95% interval 7.44 to 9.01) | **passed** |
| E9b label comparison | difference in error, band and utility labels against exact labels | mean absolute error: exact 6.25, basic-profile label 6.92, utility-profile label 6.25 years; basic minus exact 0.67 (0.33 to 1.03); utility minus exact 0.00 (0.00 to 0.00) | basic against exact: a difference whose interval does not span zero; utility against exact: no detectable difference at this model quality |

One page per experiment: [docs/experiment-record/](docs/experiment-record/README.md). Every deviation, 1 to 19: [docs/deviation-annex.md](docs/deviation-annex.md) (also Table S3 in [docs/supplement/](docs/supplement/)).

**How to read the 20-point figure.** Method 1 reads the header only and cannot see pixels. A synthetic leaking file is a clean source image with text drawn into it, and the header fields the rule reads are still those of the clean image, so method 1 flags none of these files by construction (0 of 600). The large difference therefore follows from how the set is built. It shows that the detector reads drawn text in most of these files (520 of 600) and misses it in the rest; it is not evidence of a benefit on real images. The evidence that matters is the 2% limit on the clean files of MIDI-B Test and the counts on the 27 Test files whose pixels must be hidden, both from the Test run.

## E8 on MIDI-B Test, in one figure

![Share of files held back by methods 1, 2, 3 and 6 on MIDI-B Test](docs/figures/e8_test_rates.png)

E8 on MIDI-B Test: share of files held back by methods 1, 2, 3 and 6, for the 27 files with identifying text in the pixels, the 29,633 clean files of all modalities and the 115 clean CR, DX and MG files. Error bars are exact (Clopper-Pearson) 95% intervals with files as units. One run, commit d8cf046, tag v0.5.0, threshold 0.3. All 27 pixel-text files are CR, DX or MG, so their bars are the same in both scopes and are drawn once. Every method shown was measured on every group, so no bar is left out. Methods 4 and 5 were never run on Test (Deviation 17) and have no bars. Values: e8_exact_intervals.json, derived from the run's per-file output by tools/derive_e8_final_intervals.py.

## Limitations

- The detector threshold was chosen after seeing data (Deviation 16). The 99% target is not met and is not claimed.
- The 20-point part of the primary comparison is measured on the same synthetic set on which the threshold was chosen, so it is not an independent test of the threshold. Its interval was run over the source images; addendum section 1 fixes patients, so it is also given over the patients (Deviation 19); both are reported.
- Method 1 cannot see pixels, so it flags no synthetic leaking file by construction. The size of the 20-point difference follows from how the set is built and is not evidence of a benefit on real images.
- The synthetic leaking files are drawn by our own script on 56 clean source images; they are not real burned-in text.
- MIDI-B has few files whose pixels must be hidden (35 in Validation), so the benchmark cannot decide the safety question on its own.
- Method 6 reads text only in plain X-ray images (CR, DX and MG). These are under 0.5% of the MIDI-B Test set, so its overall rate of clean files held back (0.61%) is well under the 2% limit. Within those X-ray images, though, it held back 80 of 115 clean files (69.6%). Both figures are reported because the overall rate alone would hide this.
- Method 6 reads text in clean images too (26 of 56 clean sources), and on MIDI-B Test it held back 80 of 115 clean CR, DX and MG files (69.6%); the 2% part is met because these modalities are few in Test.
- The Test set is used a second time, for E8 (Deviation 10). Methods 4 and 5 have no Test figure (Deviation 17).
- The pretrained brain-age network failed its check four times and is not used. E9b is a small network for a label-quality comparison only; it is not a brain-age benchmark and makes no clinical claim.
- All data are public synthetic or research data. Nothing here shows performance on hospital data, and nothing here is a statement about any regulation.
- Costs are list-price estimates.

## Reproduction steps

1. Get the data yourself: MIDI-B Synthetic Validation and Test from TCIA; IXI T1 scans and the demographics sheet from the IXI site. No data file is in this repository.
2. Create the environment from `requirements-e8-lock.txt` (Python 3.12).
3. Build the synthetic set: `python experiments/e8/make_synthetic_set.py <clean source files> <out> 600 <seed>` (seeds are in the addendum).
4. Tuning tables: `python experiments/e8/tune_threshold.py collect ...` then `tune ...`.
5. Validation dry run: `python experiments/e8/run_e8.py --source <validation files> --answer-key <list> --out <dir>`.
6. Test run: only from a clean checkout of the tag v0.5.0, with `--final`. The program refuses anything else, and refuses a second run.
7. Check every published number: `python tools/check_numbers.py docs/experiment-record/claims.csv` and `python tools/recheck_e8_e9.py`.

## Data and licences

| Item | Licence | Note |
|---|---|---|
| This code | MIT | |
| MIDI-B Synthetic Validation and Test (TCIA) | CC BY 4.0 (TCIA collection page, read on 14 Dec 2026, for every MIDI-B file) | originals not redistributed here |
| The 3,600 synthetic images (modified copies of 56 MIDI-B Synthetic Validation images) | CC BY 4.0, with credit to MIDI-B and a list of the changes | released in the separate data record, doi:10.5281/zenodo.25135442, not in this repository |
| IXI | CC BY-SA 3.0 | not redistributed; no registered or derived image is released |
| docTR 1.2.0 | Apache 2.0 | pretrained weights downloaded by the library |

## What is not released

No original MIDI-B file and no IXI file; no MIDI-B Test image, answer key or per-file Test result; no per-file text read from pixels; no per-subject prediction; no trained weights; no hospital data (none was used); no internal working notes. The synthetic images are released, but in the data record named above, not in this repository.

## Cost

List-price estimate for the E8 and E9 work so far: USD 12.10. Items are in `docs/experiment-record/costs.md`.

## How to cite

First study: software release v0.3.0 (doi:10.5281/zenodo.24782506) and paper version 2 (doi:10.5281/zenodo.24899378). This extension: software release v0.6.0 (doi:10.5281/zenodo.25188992), paper version 3 (doi:10.5281/zenodo.25066500) and the synthetic data record (doi:10.5281/zenodo.25135442).

## Layout

```
src/dicom_midi_ml/   library code
experiments/e8, e9/  one script per experiment
tools/               checks, record and table builders
docs/                addendum (released copy), experiment record, deviation annex, supplement, figures
results/             result files (aggregates; small)
tests/
```

## Set up

```bash
python -m venv venv && source venv/Scripts/activate   # Windows bash
pip install -e ".[dev]"
cp .env.example .env                                   # then fill in
pytest
```
