# Deviation annex

DRAFT for the public release, held in the private repository. Every deviation from the frozen protocol and from its addendum, with what was planned, what was observed, what was decided, and the date. Measured numbers on this page are generated from result files and checked by `tools/check_numbers.py`; dates, seeds and the values fixed in the protocol are quoted from the protocol. For deviations 1 to 8 the full text and its figures are in the public protocol and are not repeated here, so that no figure of the earlier paper versions can drift.

## Numbering

| No. | Where the full text is | Subject |
|---|---|---|
| 1 to 8 | public protocol, `docs/protocol.md` | the first study (E1 to E7) |
| 9, 10, 11 | public protocol | scope (E8 added, E9 arm dropped, E9b kept); second use of the Test set; GPU compute |
| 12, 13, 14 | addendum 3.8, 3.9, 3.10 | the SFCN development check: recipe revision 1, recipe revision 2, one more attempt on one scanner |
| 15 | addendum 2.5.1 | E8 revision 1 of the reading and matching |
| 16 | addendum 2.5.2 | E8 reporting threshold 0.3, chosen after seeing data |
| 17 | this annex | E8 methods 4 and 5 not run on Test |
| 18 | this annex | order of the addendum freeze and the development runs |

How the numbers map: the public protocol used 1 to 11. The addendum numbered its own entries from 12 in the order they were written, so the SFCN checks took 12 to 14 before the E8 revision was written; the E8 revision was therefore given 15, so that it does not clash with 12 to 14 or with the public protocol's 9 to 11. No number was reused and none is skipped. The first SFCN attempt has no number of its own: it is the check that Deviation 9 describes. At release, entries 12 to 19 are added to the public protocol in this order with these numbers.

## Deviation 1. E7: the age error of the utility profile below 90 is not 0

| | |
|---|---|
| Date | 29 Nov 2026 |
| Planned | The protocol said the utility profile keeps the exact age below 90, so its error would be 0. |
| Observed | A DICOM age holds whole units only, so the written age is rounded down to its unit. |
| Decided | The expected value was corrected before any E7 result was produced for reporting; the measurement is unchanged. |
| Results affected | E7 age error of the utility profile below 90, reported as measured. |

## Deviation 2. Clarification: "from the v0.2.0 release" means at or after v0.2.0

| | |
|---|---|
| Date | 29 Nov 2026 |
| Planned | Runs were to come "from the v0.2.0 release". |
| Observed | The experiment scripts could only be added after the protocol was frozen at v0.2.0. |
| Decided | The sentence is read as "at or after v0.2.0"; every run records its exact commit. |
| Results affected | None. |

## Deviation 3. E5: the raters' consensus meeting took place before the official kappa run

| | |
|---|---|
| Date | 30 Nov 2026 |
| Planned | Disagreements were to be resolved after kappa was computed. |
| Observed | The raters met before the official run, because the script was still waiting to be merged. |
| Decided | Kappa is computed only from the independent forms, whose checksums are recorded; resolved ratings are reported apart. |
| Results affected | None expected. |

## Deviation 4. E1: the tag v0.3.0 is the gate for the Test run

| | |
|---|---|
| Date | 30 Nov 2026 |
| Planned | The Test set is run once, after all development has stopped. |
| Observed | The rule was not checkable by a program. |
| Decided | The script refuses the Test split unless the tag v0.3.0 exists, and refuses a second run unless a deviation is named. |
| Results affected | None; a lock was added. |

## Deviation 5. Clarification: what counts as a leaking file in E2(a); two rates reported

| | |
|---|---|
| Date | 30 Nov 2026 |
| Planned | "Every file that E1 scores as still leaking", without a definition. |
| Observed | The scorer also fails files for retention checks, which expose no identifier. |
| Decided | A leaking file is defined by four scorer actions; the share of leaking files held back and the share of other files held back are both reported. Fixed on Validation before any Test run. |
| Results affected | E2(a) only. |

## Deviation 6. The pipeline's rules were checked against every row of PS3.15 Table E.1-1, and every gap was fixed

| | |
|---|---|
| Date | 30 Nov 2026 |
| Planned | The pipeline removed attributes by a list of names plus generic rules. |
| Observed | A row-by-row check against the standard's table found gaps. |
| Decided | The rules now follow the table; the options used are declared in the output. Done before v0.3.0 and before any Test run. |
| Results affected | E1 and E2(a) on Validation, rerun and reported in both versions. |

## Deviation 7. E1: the comparison with pydicom's deid package is not run

| | |
|---|---|
| Date | 3 Dec 2026 |
| Planned | E1 was to compare the pipeline with pydicom's deid package. |
| Observed | No script for the comparison existed before v0.3.0. |
| Decided | Not run; listed as future work, so that no analysis is built after the Test results were seen. |
| Results affected | The E1 comparison rows only. |

## Deviation 8. Retain Patient Characteristics Option (113108) is declared only by the utility profile

| | |
|---|---|
| Date | 6 Dec 2026 |
| Planned | v0.3.0 declared the option on both profiles while keeping a subset of the characteristics. |
| Observed | The standard's text does not allow keeping a subset under this option. |
| Decided | The basic profile no longer uses or declares the option; the utility profile keeps every characteristic the table marks. Stated as a limitation of the v0.3.0 output. |
| Results affected | None of the reported results; the Test set is not run again. |

## Deviation 9. Scope: E8 is added; the E9 pretrained-network arm is dropped; E9b is kept

| | |
|---|---|
| Date | 9 Dec 2026, amended 10 and 11 Dec 2026 |
| Planned | The frozen protocol had E1 to E7. |
| Observed | E8 and E9 were added after the first results. The pretrained network for E9 had to pass a development check written first (correlation at least 0.80, mean absolute error at most 4.0 years, no subject off by more than 8 years); it failed four times (Deviations 12 to 14). |
| Decided | E8 goes ahead under its own addendum. The pretrained-network arm is future work. E9b, a small network trained from scratch on public IXI scans (488 subjects after 75 development subjects are removed), goes ahead with a sanity-check rule fixed before any run. |
| Results affected | None of E1 to E7. |

## Deviation 10. E8: the MIDI-B Test set is scored a second time

| | |
|---|---|
| Date | 9 Dec 2026 (takes effect at the freeze) |
| Planned | The Test set is used once. |
| Observed | E8 needs the benchmark's own answer key for files whose pixels must be hidden. |
| Decided | The Test set is scored once more, for E8 only, at a later tagged release, with every E8 setting frozen beforehand on Validation and synthetic data. |
| Results affected | E1 is not rerun and is unchanged. |

## Deviation 11. Compute: E8 and E9 run on an AWS GPU instance

| | |
|---|---|
| Date | 9 Dec 2026 (takes effect at the freeze) |
| Planned | Earlier experiments ran on other machines. |
| Observed | A text detector and an image model need a GPU to run in reasonable time. |
| Decided | One instance type and one disk image, recorded in each result file. |
| Results affected | E8 speeds are not comparable with E6. |

## Deviation 12. SFCN development check, recipe revision 1

| | |
|---|---|
| Date | 10 Dec 2026 |
| Planned | The pretrained network had to pass the rule (correlation at least 0.80, mean absolute error at most 4.0 years, no subject off by more than 8 years) with the first preprocessing recipe. |
| Observed | The first attempt failed (mean absolute error 8.44 years on 3 subjects). The recipe differed from the published one. |
| Decided | One revision: the recipe was corrected to the published one, on a split fixed before any prediction was seen. Result: correlation 0.77, mean absolute error 6.38 years, largest error 14.5 years on 24 development subjects. Failed the rule; the rule was not loosened. |
| Results affected | None; development only. |

## Deviation 13. SFCN development check, recipe revision 2

| | |
|---|---|
| Date | 10 Dec 2026 |
| Planned | At most two recipe revisions were agreed. |
| Observed | Attempt 2 failed. |
| Decided | Second and last agreed revision: bias-field correction added. Result: correlation 0.71, mean absolute error 6.75 years, largest error 16.2 years on 24 development subjects. Failed the rule. |
| Results affected | None; development only. |

## Deviation 14. SFCN development check, one attempt beyond the agreed cap

| | |
|---|---|
| Date | 10 Dec 2026 |
| Planned | No attempt after two revisions. |
| Observed | Attempt 3 failed; one stated hypothesis (scanner mismatch) had not been tested. |
| Decided | One more attempt on scans from a single scanner, recorded as beyond the cap. Result: correlation 0.65, mean absolute error 5.62 years, largest error 12.2 years on 24 development subjects. Failed the rule; the hypothesis is not supported. No fifth attempt; the arm is closed. |
| Results affected | None; development only. The E9 pretrained-network arm is dropped (Deviation 9). |

## Deviation 15. E8 revision 1: reading and matching

| | |
|---|---|
| Date | 11 Dec 2026 (written before the run) |
| Planned | One tuned setting, the detector's confidence threshold, chosen by a rule written first: the largest threshold at which method 3 holds back at least 99% of synthetic leaking files. |
| Observed | In the first tuning run no threshold met the rule: method 3 held back at most 67.3% of 600 leaking files. |
| Decided | One revision, fixed before the run: tiled reading at native resolution with an inverted pass, and matching that ignores case and punctuation and tries names split at "^". Fresh synthetic set, same rule, one revision only. Outcome: the rule was still not met; method 3 held back at most 72.2% of leaking files, with 0 harmless and 0 clean files held back. No further attempt. |
| Results affected | E8 only. The 99% target is reported as not met. |

## Deviation 16. E8: reporting threshold 0.3, chosen after seeing data

| | |
|---|---|
| Date | 11 Dec 2026 |
| Planned | The threshold was to follow from the 99% rule. |
| Observed | The rule was not met in either run, so no value follows from it. |
| Decided | The threshold is frozen at 0.3: on the fresh synthetic set it is the largest threshold with the highest measured rate inside the 2% clean limit. It was chosen after seeing data and is reported as such. Accepted by the founder on 11 Dec 2026; all three other authors agreed in writing; the no-objection window ends on 13 Dec 2026 at 12:00 Dubai time. |
| Results affected | E8: every figure of methods 2, 3 and 6 depends on this value. The primary comparison values X and C are unchanged. |

## Deviation 17. E8: methods 4 and 5 are not run in the final run on MIDI-B Test

| | |
|---|---|
| Date | 12 Dec 2026 (written before the v0.5.0 tag and before any Test run; agreed in writing by all three other authors on 13 Dec 2026, as stated by the founder) |
| Planned | Methods 4 (Presidio) and 5 (AWS pipeline: Rekognition and Comprehend Medical) were secondary comparison arms; the addendum says a dropped arm is recorded, with the reason, before the run. |
| Observed | The Presidio version was not pinned in the frozen environment. The cloud arm would have sent every Test image to two AWS services. The final runner has no step for either arm. [Corrected 14 Dec 2026; listed in the v3.0 approval email: the earlier cost wording is removed, as confirmed by the founder.] |
| Decided | Neither is run on Test. Reported instead, as development figures from the Validation sample, which includes the 56 synthetic sources: Presidio flagged 9 of 35 pixel-text files and 20 of 163 others; the AWS pipeline flagged 12 of 35 and 1 of 163. |
| Results affected | Secondary comparisons only. No Test figure exists for methods 4 and 5. |

## Deviation 18. Order of the addendum freeze and the development runs

| | |
|---|---|
| Date | 13 Dec 2026 (written after a reviewer's point; agreed in writing by all three other authors on 13 Dec 2026, as stated by the founder; reply times in the saved export kept offline by the founder) |
| Planned | The addendum frozen as v0.4.0 before any E8 or E9 run. The public protocol, Deviation 9, says of E8 and E9: "Their own protocol is frozen before they run." The addendum says: "Items marked [TO FILL] must be filled, and the whole addendum approved by all authors, before it is frozen as release v0.4.0. After the freeze, changes need a dated deviation entry." |
| Observed | The addendum was first committed on 9 Dec 2026 at 06:46 UTC (3dd939c) and tagged v0.4.0 on 11 Dec 2026 at 10:28 UTC (29f2e29). The tag came after the four pretrained-network attempts (10 Dec), the confirmation of the primary comparison (10 Dec), the first E8 synthetic run (10 Dec) and the E8 revision run (11 Dec). |
| Decided | Nothing is re-run. The order is stated in the paper and in the record. |
| Results affected | None changed. The threshold (Deviation 16) and the closing of the pretrained-network arm (Deviations 12 to 14) rest on runs made before the tag. |

## Deviation 19. E8: the interval of the 20-point part resampled source images, not patients

| | |
|---|---|
| Date | 14 Dec 2026 (found while checking the frozen text; accepted by the founder on 14 Dec 2026; listed in the v3.0 approval email) |
| Planned | Addendum section 1: "bootstrap resampling patients (E8)". |
| Observed | The synthetic primary run (12 Dec 2026) resampled the 56 source images, which come from 43 MIDI-B Validation patients. |
| Decided | The interval is recomputed at patient level from the synthetic results only (2000 resamples, seed 20,261,211); no Test data is read. The run kept only its summary, so the per-file decisions come from the revision 1 tuning output on the same files, which reproduces the saved counts and the image-level interval exactly (`experiments/e8/dev19_patient_interval.py`). Both intervals are reported. |
| Results affected | None changed. Difference 86.7 points; over patients 81.5 to 91.8, over source images 82.0 to 91.2. The lower bound stays above 0, so the 20-point part is met either way. |

## Clarifications and notes that are not deviations

- **Clarification of addendum 2.7 (accepted by the founder 12 Dec 2026; authors' written agreement asked by 13 Dec 2026).** A notice to the authors described the primary comparison as "method 6 against method 1 on the Test set". The comparison is as written in 2.7: the 20-point part is measured on the synthetic leaking files; the 2% part is measured on the clean files of MIDI-B Test; the Test files whose pixels must be hidden are reported as counts with exact intervals and are not used for the decision. No value or rule changes.
- **Method 6 false-alarm check, option B (founder, 11 Dec 2026).** No clean CR, DX or MG Validation file exists outside the development sample and the synthetic sources (0 of 56), so no pre-check was possible. The pooled rate of clean files held back by method 6 and the rate among clean CR, DX and MG files are both reported from the Test run itself. Known before the Test run: text was read in 26 of the 56 clean source files at the frozen threshold.
- **Note of 12 Dec 2026 (addendum 2.8).** The Test guard accepts only the tag v0.5.0; results are saved as they are produced, and finishing a stopped run is the same single scoring; intervals resample patients; the list of Test files whose pixels must be hidden is built by a committed script inside the run. No value or rule changes.
- **Erratum of 12 Dec 2026 (addendum 3.4).** The small E9b network has 184,001 parameters, not "about 0.3 million". The network is unchanged.
