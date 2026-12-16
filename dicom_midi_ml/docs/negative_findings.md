# E8 and E9: what did not go as planned

Status: draft, written 11 Dec 2026, held in the private repository. It is written so that it can be moved to the public study repository at release and cited from the paper as a reference. Nothing here is published yet. Numbers are from result files in `results/`; the paper's numbers are checked against them with `tools/check_numbers.py`. Per-subject IXI predictions and trained weights are not released.

Rule for this document: what happened, in the order it happened, with dates. Rules were written before each run, and none was loosened after seeing data.

## E8: detecting text burned into pixels

**Planned (before any run).** Compare six methods on MIDI-B. The text detector is docTR. Its confidence threshold is the one tuned setting. Rule written first: choose the largest threshold at which method 3 (text read from the pixels matches an identifier in the file's own header) holds back at least 99% of synthetic leaking files, with at most 2% of clean files held back.

**10 Dec 2026, first tuning run.** Synthetic set: 600 leaking, 600 harmless and 600 clean files built from 56 clean MIDI-B Validation files. No threshold met the rule. Method 3 held back at most 67.3% of leaking files (thresholds 0.1 to 0.4) and 64.2% at 0.9, with no harmless or clean file held back. Nothing was frozen and nothing was retuned.

**10 to 11 Dec, diagnostic (synthetic set only).** At threshold 0.3, 404 of 600 leaking files were held back, 91 had text read that did not match the header, and 105 had no text read. Dark text was missed far more often than bright text (93 of 278 dark-text files with no text read, against 12 of 322 bright); smaller text was missed more often than larger (62% held back at 18 px, 73% at 36 px). Tables: `results/e8_dev/`.

**11 Dec, Deviation 15, one revision.** Written before the run: (1) read each image in overlapping 1024 x 1024 tiles at native resolution, each read as it is and inverted; (2) ignore case and punctuation when matching and try names split at "^". Same rule, a fresh synthetic set (new seeds), the earlier set not reused. The generator was run in six shards after a sequential run proved too slow, recorded before the reading.

**11 Dec, outcome of the revision.** The rule was still not met. Method 3 held back at most 72.2% of leaking files (thresholds 0.1 to 0.3), falling to 62.2% at 0.9. Harmless and clean files held back by method 3: 0 of 600 each, at every threshold. Any text was read in 525 of 600 leaking, 510 of 600 harmless and 306 of 600 clean files at 0.1. Nothing was frozen and no further attempt was made. Table: `results/e8_rev1/tuning.json`.

**What the non-matches show (11 Dec, saved results only).** At 0.3, of 600 leaking files: 433 held back, 59 read as near misses, 28 with other text read only, 80 with no text read. For names, the likely main cause is that the drawn "^" is read as an extra letter, which joins family and given name into one word and defeats the whole-token rule for short name parts (33 of the 42 names that were read but not matched). The other near misses are single-character reading errors in numbers and letters. Why 80 files had no text read is not clear. Our generator draws names with a literal "^"; real burned-in names may use spaces or commas, which could make the real miss rate different. This has not been checked. Aggregates: `results/e8_rev1/nonmatch_diagnosis_threshold0.3.json`.

**Consequence for reporting.** The paper reports the measured rate on synthetic leaks and its limits, not the 99% target. A reporting threshold for the Test run would be a choice made after seeing data; it is proposed in a separate deviation that needs the authors' agreement (status: pending at the time of writing). The primary comparison (method 6 against method 1 on the Test set) does not depend on reaching 99%.

**Timing (docTR 1.2.0, torch 2.15.0, Python 3.12.10, NVIDIA L4).** Tiled and inverted reading: median 0.45 s per synthetic image. Single pass on 50 Validation images: median 0.046 s. File: `results/e8_rev1/time50_pinned.json`.

## E9: a downstream model trained on de-identified age labels

**Planned.** Use frozen features from a pretrained brain-age network (SFCN) on public IXI scans, with a regression fitted on IXI. Before use, a check on development subjects excluded from E9 had to pass a rule written first: correlation at least 0.80, mean absolute error at most 4.0 years, no subject off by more than 8 years.

**What happened.** The check was run four times on development subjects, each split fixed before any prediction was seen. All four failed.

| Attempt | Date | Change | Subjects | Result |
|---|---|---|---|---|
| 1 | 9 to 10 Dec 2026 | first recipe | 3 | failed the rule |
| 2 | 10 Dec | preprocessing corrected to the published recipe | 24 | r 0.77, MAE 6.4 y, largest error 14.5 y |
| 3 | 10 Dec | added bias-field correction | 24 | r 0.71, MAE 6.75 y, largest error 16.2 y |
| 4 | 10 Dec | one scanner only (beyond the agreed cap of two revisions, taken once to test a stated hypothesis) | 24 | r 0.65, MAE 5.6 y, largest error 12.2 y |

The rule was not loosened and no fifth attempt was made. The scanner-mismatch hypothesis is not supported by attempt 4. The pretrained-network arm is future work. No network was trained or fine-tuned, and no registered image or per-subject prediction is released.

**E9b.** A small 3D network trained from scratch on IXI is kept, with a sanity check written first and confirmed by the authors: in 5-fold cross-validation by subject, mean absolute error under exact age labels at most 10.0 years, and an improvement over predicting the mean age whose paired bootstrap 95% interval lies above 0. The baseline (mean age) gives 14.47 years (bootstrap standard error 0.36) on the 488 scans that remain after removing the 75 development subjects (Guys 283, HH 138, IOP 67). E9b measures how much a coarser age label costs a small model. It is not a brain-age benchmark and makes no claim about clinical use. It has not been run.

## Deviations, in order

| No. | Date | Planned | Observed | Changed |
|---|---|---|---|---|
| 9 to 11 | 9 Dec 2026 | see `docs/protocol.md` in the public study repository | | |
| 12 to 14 | 10 Dec 2026 | SFCN check: preprocessing, bias correction, one scanner | all failed the rule | recorded in the addendum |
| 15 | 11 Dec 2026 | E8 threshold rule, 99% | not met in two runs | one revision (tiles, inversion, matching), rule unchanged |
| 16 (proposed) | 11 Dec 2026 | reporting threshold for Test | pending the authors' agreement | not in force |
