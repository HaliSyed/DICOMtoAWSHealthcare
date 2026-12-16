# Review of the E8 and E9b result files

Written by `tools/recheck_e8_e9.py` on 13 Dec 2026 at commit 55154d2.

What this is: each derived figure and each flag in the result files is recomputed from the counts in the same file, with separate arithmetic, and compared with the frozen values. What it is not: it does not check that the counts are right (unless the per-file output is given), it does not read images or the answer key, and it is not a review by a person.

Result: 92 of 92 lines without a failure; 0 failed.

| File | Check | Outcome | Detail |
|---|---|---|---|
| `results/e8_dry/e8_summary.json` | counts are between 0 and the number of files | ok |  |
| `results/e8_dry/e8_summary.json` | Wilson 95% intervals recomputed from the counts | ok |  |
| `results/e8_dry/e8_summary.json` | every scored method uses the same number of files (leaking) | ok | n = [35] |
| `results/e8_dry/e8_summary.json` | every scored method uses the same number of files (clean) | ok | n = [107] |
| `results/e8_dry/e8_summary.json` | methods with no decisions | not checked | methods 4, 5 are empty in this file |
| `results/e8_dry/e8_summary.json` | difference in points (method 6 minus method 1) recomputed | ok | 94.2857 against 94.2857 |
| `results/e8_dry/e8_summary.json` | clean share held back by method 6 recomputed | ok | 0.074766 against 0.074766 |
| `results/e8_dry/e8_summary.json` | interval of the difference contains the difference | ok | [85.71, 100.00] |
| `results/e8_dry/e8_summary.json` | X and C are the frozen values | ok | X 20.0, C 0.02 |
| `results/e8_dry/e8_summary.json` | X flag follows from the figures | ok | stored True |
| `results/e8_dry/e8_summary.json` | C flag follows from the figures | ok | stored False |
| `results/e8_dry/e8_summary.json` | overall flag is X and C together | ok | stored False |
| `results/e8_dry/e8_summary.json` | method 6 holds back at least what method 1 does | ok | leaking 35 and 2, clean 8 and 8 |
| `results/e8_dry/e8_summary.json` | method 2 holds back at least what method 3 does | ok | leaking 35 and 10 |
| `results/e8_dry/e8_summary.json` | files scored plus unscored equals files read | ok | 142 + 2 against 144 |
| `results/e8_dry/e8_summary.json` | leaking plus clean equals files scored | ok | 35 + 107 against 142 |
| `results/e8_dry/e8_summary.json` | detector and confidence threshold are the frozen ones | ok | {'detector': 'docTR', 'confidence': 0.3} |
| `results/e8_dry2/e8_summary.json` | counts are between 0 and the number of files | ok |  |
| `results/e8_dry2/e8_summary.json` | Wilson 95% intervals recomputed from the counts | ok |  |
| `results/e8_dry2/e8_summary.json` | exact intervals for the leaking counts recomputed | ok |  |
| `results/e8_dry2/e8_summary.json` | each patient interval contains its share | ok |  |
| `results/e8_dry2/e8_summary.json` | intervals resample patients, 2000 resamples | ok | bootstrap over patients, percentile method |
| `results/e8_dry2/e8_summary.json` | every scored method uses the same number of files (leaking) | ok | n = [35] |
| `results/e8_dry2/e8_summary.json` | every scored method uses the same number of files (clean) | ok | n = [107] |
| `results/e8_dry2/e8_summary.json` | methods with no decisions | not checked | methods 4, 5 are empty in this file |
| `results/e8_dry2/e8_summary.json` | difference in points (method 6 minus method 1) recomputed | ok | 94.2857 against 94.2857 |
| `results/e8_dry2/e8_summary.json` | clean share held back by method 6 recomputed | ok | 0.074766 against 0.074766 |
| `results/e8_dry2/e8_summary.json` | interval of the difference contains the difference | ok | [85.19, 100.00] |
| `results/e8_dry2/e8_summary.json` | X and C are the frozen values | ok | X 20.0, C 0.02 |
| `results/e8_dry2/e8_summary.json` | X flag follows from the figures | ok | stored True |
| `results/e8_dry2/e8_summary.json` | C flag follows from the figures | ok | stored False |
| `results/e8_dry2/e8_summary.json` | overall flag is X and C together | ok | stored False |
| `results/e8_dry2/e8_summary.json` | method 6 holds back at least what method 1 does | ok | leaking 35 and 2, clean 8 and 8 |
| `results/e8_dry2/e8_summary.json` | method 2 holds back at least what method 3 does | ok | leaking 35 and 10 |
| `results/e8_dry2/e8_summary.json` | files scored plus unscored equals files read | ok | 142 + 2 against 144 |
| `results/e8_dry2/e8_summary.json` | leaking plus clean equals files scored | ok | 35 + 107 against 142 |
| `results/e8_dry2/e8_summary.json` | detector and confidence threshold are the frozen ones | ok | {'detector': 'docTR', 'confidence': 0.3} |
| `results/e8_dry3/e8_summary.json` | counts are between 0 and the number of files | ok |  |
| `results/e8_dry3/e8_summary.json` | Wilson 95% intervals recomputed from the counts | ok |  |
| `results/e8_dry3/e8_summary.json` | exact intervals for the leaking counts recomputed | ok |  |
| `results/e8_dry3/e8_summary.json` | each patient interval contains its share | ok |  |
| `results/e8_dry3/e8_summary.json` | intervals resample patients, 2000 resamples | ok | bootstrap over patients, percentile method |
| `results/e8_dry3/e8_summary.json` | every scored method uses the same number of files (leaking) | ok | n = [35] |
| `results/e8_dry3/e8_summary.json` | every scored method uses the same number of files (clean) | ok | n = [107] |
| `results/e8_dry3/e8_summary.json` | methods with no decisions | not checked | methods 4, 5 are empty in this file |
| `results/e8_dry3/e8_summary.json` | difference in points (method 6 minus method 1) recomputed | ok | 94.2857 against 94.2857 |
| `results/e8_dry3/e8_summary.json` | clean share held back by method 6 recomputed | ok | 0.074766 against 0.074766 |
| `results/e8_dry3/e8_summary.json` | interval of the difference contains the difference | ok | [85.19, 100.00] |
| `results/e8_dry3/e8_summary.json` | X and C are the frozen values | ok | X 20.0, C 0.02 |
| `results/e8_dry3/e8_summary.json` | X flag follows from the figures | ok | stored True |
| `results/e8_dry3/e8_summary.json` | C flag follows from the figures | ok | stored False |
| `results/e8_dry3/e8_summary.json` | overall flag is X and C together | ok | stored False |
| `results/e8_dry3/e8_summary.json` | method 6 holds back at least what method 1 does | ok | leaking 35 and 2, clean 8 and 8 |
| `results/e8_dry3/e8_summary.json` | method 2 holds back at least what method 3 does | ok | leaking 35 and 10 |
| `results/e8_dry3/e8_summary.json` | files scored plus unscored equals files read | ok | 142 + 2 against 144 |
| `results/e8_dry3/e8_summary.json` | leaking plus clean equals files scored | ok | 35 + 107 against 142 |
| `results/e8_dry3/e8_summary.json` | detector and confidence threshold are the frozen ones | ok | {'detector': 'docTR', 'confidence': 0.3} |
| `results/e8_synthetic_primary/e8_summary.json` | counts are between 0 and the number of files | ok |  |
| `results/e8_synthetic_primary/e8_summary.json` | Wilson 95% intervals recomputed from the counts | ok |  |
| `results/e8_synthetic_primary/e8_summary.json` | exact intervals for the leaking counts recomputed | ok |  |
| `results/e8_synthetic_primary/e8_summary.json` | each patient interval contains its share | ok |  |
| `results/e8_synthetic_primary/e8_summary.json` | intervals resample patients, 2000 resamples | ok | bootstrap over patients, percentile method |
| `results/e8_synthetic_primary/e8_summary.json` | every scored method uses the same number of files (leaking) | ok | n = [600] |
| `results/e8_synthetic_primary/e8_summary.json` | every scored method uses the same number of files (clean) | ok | n = [] |
| `results/e8_synthetic_primary/e8_summary.json` | methods with no decisions | not checked | methods 4, 5 are empty in this file |
| `results/e8_synthetic_primary/e8_summary.json` | difference in points (method 6 minus method 1) recomputed | ok | 86.6667 against 86.6667 |
| `results/e8_synthetic_primary/e8_summary.json` | clean share held back by method 6 recomputed | ok | nan against nan |
| `results/e8_synthetic_primary/e8_summary.json` | interval of the difference contains the difference | ok | [82.01, 91.16] |
| `results/e8_synthetic_primary/e8_summary.json` | X and C are the frozen values | ok | X 20.0, C 0.02 |
| `results/e8_synthetic_primary/e8_summary.json` | X flag follows from the figures | ok | stored True |
| `results/e8_synthetic_primary/e8_summary.json` | C flag follows from the figures | ok | stored False |
| `results/e8_synthetic_primary/e8_summary.json` | overall flag is X and C together | ok | stored False |
| `results/e8_synthetic_primary/e8_summary.json` | method 6 holds back at least what method 1 does | ok | leaking 520 and 0, clean 0 and 0 |
| `results/e8_synthetic_primary/e8_summary.json` | method 2 holds back at least what method 3 does | ok | leaking 520 and 433 |
| `results/e8_synthetic_primary/e8_summary.json` | files scored plus unscored equals files read | ok | 600 + 0 against 600 |
| `results/e8_synthetic_primary/e8_summary.json` | leaking plus clean equals files scored | ok | 600 + 0 against 600 |
| `results/e8_synthetic_primary/e8_summary.json` | detector and confidence threshold are the frozen ones | ok | {'detector': 'docTR', 'confidence': 0.3} |
| `E8 final result` | not present | not checked | the Test run has not been made |
| `results/e8_dev/tuning.json` | leaking share recomputed from the counts at every threshold | ok |  |
| `results/e8_dev/tuning.json` | frozen threshold 0.3 is in the table | ok |  |
| `results/e8_dev/tuning.json` | the chosen threshold follows from the 99% rule | ok | chosen None, thresholds meeting the rule: none |
| `results/e8_rev1/tuning.json` | leaking share recomputed from the counts at every threshold | ok |  |
| `results/e8_rev1/tuning.json` | frozen threshold 0.3 is in the table | ok |  |
| `results/e8_rev1/tuning.json` | the chosen threshold follows from the 99% rule | ok | chosen None, thresholds meeting the rule: none |
| `results/e8_rev1/tuning.json` | best leaking share within C recomputed | ok | 0.7217 |
| `results/e9_prerun_facts.json` | subjects used is 488 | ok | 488 |
| `results/e9_prerun_facts.json` | total minus development subjects equals subjects used | ok |  |
| `results/e9_prerun_facts.json` | scanner counts add up to subjects used | ok | {'Guys': 283, 'HH': 138, 'IOP': 67} |
| `results/e9_prerun_facts.json` | pooled baseline equals the size-weighted mean of the fold values (to rounding) | ok | 14.467 against 14.47 |
| `E9b result` | not present | not checked | E9b has not been run |
| `results/costs.json` | list total equals the sum of the items | ok | 7.48 against 7.48 |
| `results/costs.json` | planning total equals the sum of the items | ok | 9.46 against 9.46 |
