# SFCN development check, attempt 2

**Rule written first.** Pearson correlation at least 0.80, mean absolute error at most 4.0 years, no subject off by more than 8 years. **Change.** preprocessing corrected to the published recipe. **Subjects.** 24, excluded from E9. **Result.** correlation 0.77; mean absolute error 6.38 years; largest error 14.5 years. **Outcome.** Failed the rule. Not loosened. Per-subject values are not kept in the repository. **Source.** `results/e9_dev/sfcn_attempts_aggregate.json`.
