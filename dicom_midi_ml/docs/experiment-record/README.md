# Experiment record

Every experiment, failed or successful, with its finding. Aggregates only: no per-file words, no per-subject predictions, no weights. Every number is generated from a result file and checked by `tools/check_numbers.py` (claims in `claims.csv`).

| Experiment | Outcome | Page |
|---|---|---|
| E1 de-identification pass rate | completed; reported as measured | [E1.md](E1.md) |
| E2(a) leak capture | completed; reported as measured | [E2a.md](E2a.md) |
| E2(b) planted identifiers | completed; reported as measured | [E2b.md](E2b.md) |
| E3 linkage and intervals | completed; matched expectation | [E3.md](E3.md) |
| E4 quarantine volume | completed; reported as measured | [E4.md](E4.md) |
| E5 rater agreement | completed; reported as measured | [E5.md](E5.md) |
| E6 performance | completed; reported as measured | [E6.md](E6.md) |
| E7 age and uniqueness | completed; reported as measured | [E7.md](E7.md) |
| E8 development comparisons | done; development only | [E8-development.md](E8-development.md) |
| E8 run 1 tuning | rule not met | [E8-run1.md](E8-run1.md) |
| E8 diagnostic on run 1 | informed Deviation 15 | [E8-diagnostic.md](E8-diagnostic.md) |
| E8 run 2 (revision 1) | rule not met | [E8-run2.md](E8-run2.md) |
| E8 non-match diagnosis | cause clear for names, partly clear otherwise | [E8-nonmatch.md](E8-nonmatch.md) |
| E8 validation dry run | pipeline ran; development only | [E8-dryrun.md](E8-dryrun.md) |
| E8 freeze, Deviation 16 | threshold 0.3 frozen; all authors agreed in writing | [E8-freeze.md](E8-freeze.md) |
| SFCN check, attempt 1 | failed the rule | [SFCN-attempt1.md](SFCN-attempt1.md) |
| SFCN check, attempt 2 | failed the rule | [SFCN-attempt2.md](SFCN-attempt2.md) |
| SFCN check, attempt 3 | failed the rule | [SFCN-attempt3.md](SFCN-attempt3.md) |
| SFCN check, attempt 4 | failed the rule | [SFCN-attempt4.md](SFCN-attempt4.md) |
| E9b label-quality experiment | run once; sanity check passed | [E9b.md](E9b.md) |
| Cost summary | list-price estimates | [costs.md](costs.md) |
| Data counts and their sources | MIDI-B patients, studies, series, images; synthetic files | [data-counts.md](data-counts.md) |
| E8 dry run of the final runner | pipeline ran, stop and resume worked, counts unchanged; development only | [E8-dryrun2.md](E8-dryrun2.md) |
| E8 primary comparison, synthetic part | 20-point part met; with the 2% part met on MIDI-B Test, method 6 is judged better than method 1 under the pre-set rule | [E8-synthetic-primary.md](E8-synthetic-primary.md) |
| Rehearsal of the Test job script | every condition met; two process faults recorded; not a result | [E8-rehearsal.md](E8-rehearsal.md) |
| E8 final run on MIDI-B Test | run once; 2% part met; method 6 is judged better than method 1 under the pre-set rule | [E8-final.md](E8-final.md) |
| Deviations | numbering reconciled | [deviations.md](deviations.md) |
