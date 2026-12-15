# E8 run 1: first threshold tuning (10 December 2026)

**Rule written first.** Largest docTR confidence threshold at which method 3 holds back at least 99% of synthetic leaking files, with at most 2% of clean files held back. **Set.** 600 leaking, 600 harmless and 600 clean files. **Result.** The rule was not met. At threshold 0.1 method 3 held back 67.3% of leaking files, and 64.2% at 0.9; harmless held back 0, clean held back 0. Any text was read in 498 leaking files at 0.1. Nothing was frozen and nothing was retuned. **Source.** `results/e8_dev/tuning.json`.
