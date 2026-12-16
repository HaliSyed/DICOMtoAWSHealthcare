# E8 final run on MIDI-B Test

**Run.** Once, ended 2026-12-13T18:06:12+00:00, commit d8cf046, tag v0.5.0, cuda. 29,660 files, 29,660 scored, 0 not readable, 27 files whose pixels must be hidden, 322 patients, 1 start(s). **Outcome.** The 2% part is met: method 6 held back 182 of 29,633 (0.61%; 0.29 to 1.29%) of the clean files; method 1 103 of 29,633 (0.35%; 0.09 to 0.98%); among clean CR, DX and MG files method 6 held back 80 of 115 (69.6%). With the 20-point part met on the synthetic files, method 6 is judged better than method 1 under the pre-set rule. The Test set is scored once for E8, at the tagged release v0.5.0, with the threshold frozen at 0.3. Methods 4 and 5 are not run on Test (Deviation 17). **What decides.** The 2% part of the primary comparison is read from this run (clean files held back by method 6). The Test files whose pixels must be hidden are reported as counts with exact intervals and are not used for the decision (addendum 2.7 and its clarification).

| Method | Pixel-text files held back (count of total, exact 95% interval) | Clean files held back (count of total, 95% interval over patients) | Clean CR, DX and MG files held back |
|---|---|---|---|
| 1 rule baseline | 1 of 27 (0.1 to 19.0%) | 103 of 29,633 (0.35%; 0.09 to 0.98%) | 1 of 115 (0.9%) |
| 2 any text | 27 of 27 (87.2 to 100.0%) | 7086 of 29,633 (23.91%; 19.32 to 29.18%) | 80 of 115 (69.6%) |
| 3 text matches header | 15 of 27 (35.3 to 74.5%) | 0 of 29,633 (0.00%; 0.00 to 0.00%) | 0 of 115 (0.0%) |
| 6 rule, or any text in CR, DX, MG | 27 of 27 (87.2 to 100.0%) | 182 of 29,633 (0.61%; 0.29 to 1.29%) | 80 of 115 (69.6%) |
| 4 Presidio | not run (Deviation 17) | not run | not run |
| 5 AWS pipeline | not run (Deviation 17) | not run | not run |
