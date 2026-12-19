# Table S2 (version 2 Table S2)

Copied unchanged by `tools/extract_v2_tables.py` from the published paper version 2, `DICOM-deid-preprint-v2-2026-12-06.pdf`, Zenodo record 24899378, MD5 efcdd1d114dde48268474d0e4418c4e6. Page footers of the PDF are left in place where a table runs over a page.

## Version 2, Table S2 (pages 30 to 31), page text

```text
Table S2. The eight E5 items on which the raters disagreed, and the agreed rating. On
the other 55 items, Dr. Sana Ali and Dr. Itrat Fatima (paediatrics form) gave the same
rating. Both raters confirmed their ratings in writing. The agreement figures in Section V
use the independent ratings, not the agreed ones.

#  Item              S. S. Ali  S. I.      Agreed Reason agreed at the meeting
                     Useful     Fatima

4  PatientBirthDate  Not        Essential  Essential  A 10-year band hides neonatal, infant
                     needed                           and reproductive age detail unless
                                                      exact PatientAge is kept, as in the
                     Useful                           research-utility profile.

5  PatientBirthTime             Useful     Useful     Needed in early neonatal studies (first
                                                      24 to 72 hours of life), for example HIE
                                                      or surfactant timing; maternal birth
                                                      time is not needed in obstetrics and
                                                      gynaecology.

6  PatientAge                   Essential  Essential  Exact age in days, weeks or months is
                                                      needed for paediatric growth and
                                                      development studies and helps
                                                      reproductive-ageing cohorts; kept by
                                                      the research-utility profile.

                                                                                Page 30 of 31

#   Item           S. S. Ali  S. I.      Agreed Reason agreed at the meeting
                              Fatima

7   PatientSize    Useful     Essential  Essential  Needed for paediatric growth
                                                    percentiles and organ normalisation,
                                                    and supports maternal BMI and pelvic
                                                    proportion modelling; kept by the
                                                    research-utility profile.

8   PatientWeight  Useful     Essential  Essential  Needed for paediatric dosing, contrast
                                                    normalisation and growth curves, and
                                                    helps maternal BMI and ultrasound
                                                    attenuation analysis; kept by the
                                                    research-utility profile.

9   All dates and date- Not   Useful     Useful Exact intervals between scans are

    times          needed                           enough for gestational tracking, but

                                                    shifting by whole weeks loses seasonal

                                                    peaks such as RSV in paediatric

                                                    cohorts.

17  ProtocolName   Useful     Essential  Essential  Needed to check low-dose paediatric
                                                    CT and fluoroscopy protocols and age-
                                                    adapted MRI sequences, and to
                                                    confirm standard pelvic and obstetric
                                                    protocols.

61  ImageComments  Essential Useful      Essential  Frame-level comments carry
                                                    anatomical labels (fetal biometry,
                                                    gestational sac, ovaries, pylorus, hip
                                                    angles) on obstetric and paediatric
                                                    ultrasound.

                                                                                     Page 31 of 31
```

## The same eight rows as a table (checked against `E5/ratings.csv`: the same eight items and the same two independent ratings for each; the agreed rating is not in that file)

| # | Item | S. S. Ali | S. I. Fatima | Agreed | Reason agreed at the meeting |
|---|---|---|---|---|---|
| 4 | PatientBirthDate | Useful | Essential | Essential | A 10-year band hides neonatal, infant and reproductive age detail unless exact PatientAge is kept, as in the research-utility profile. |
| 5 | PatientBirthTime | Not needed | Useful | Useful | Needed in early neonatal studies (first 24 to 72 hours of life), for example HIE or surfactant timing; maternal birth time is not needed in obstetrics and gynaecology. |
| 6 | PatientAge | Useful | Essential | Essential | Exact age in days, weeks or months is needed for paediatric growth and development studies and helps reproductive-ageing cohorts; kept by the research-utility profile. |
| 7 | PatientSize | Useful | Essential | Essential | Needed for paediatric growth percentiles and organ normalisation, and supports maternal BMI and pelvic proportion modelling; kept by the research-utility profile. |
| 8 | PatientWeight | Useful | Essential | Essential | Needed for paediatric dosing, contrast normalisation and growth curves, and helps maternal BMI and ultrasound attenuation analysis; kept by the research-utility profile. |
| 9 | All dates and date-times | Not needed | Useful | Useful | Exact intervals between scans are enough for gestational tracking, but shifting by whole weeks loses seasonal peaks such as RSV in paediatric cohorts. |
| 17 | ProtocolName | Useful | Essential | Essential | Needed to check low-dose paediatric CT and fluoroscopy protocols and age-adapted MRI sequences, and to confirm standard pelvic and obstetric protocols. |
| 61 | ImageComments | Essential | Useful | Essential | Frame-level comments carry anatomical labels (fetal biometry, gestational sac, ovaries, pylorus, hip angles) on obstetric and paediatric ultrasound. |
