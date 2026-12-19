# Data counts and their sources

| Set | Patients | Studies | Series | Images |
|---|---|---|---|---|
| MIDI-B Synthetic Validation | 216 | 241 | 280 | 23,921 |
| MIDI-B Synthetic Test | 322 | 364 | 428 | 29,660 |
| Both | 538 | 605 | 708 | 53,581 |

E8 synthetic sets: 3600 files (1800 in set 1 and 1800 in the revision set, one manifest row per file).

**Sources.**
- Patients: one row per patient in the challenge's patient-ID mapping files, `MIDI-B-Patient-Mapping-Validation.csv` and `MIDI-B-Patient-Mapping-Test.csv`.
- Series: the series listed in the TCIA download manifests, `TCIA-MIDI-B-Synthetic-Validation_20250502.tcia` and `TCIA-MIDI-B-Synthetic-Test_20250502.tcia`.
- Studies and images: the counts TCIA lists for each collection, recorded in the provenance note of the first study (`data/midi/PROVENANCE.md`, commit b892da2), where they were checked against the files on disk. For Test, all four counts were also recounted from the file paths of our Test manifest (patient, study, series, file).
- Synthetic files: rows of `synthetic_set_1_manifest.csv` and `synthetic_set_rev1_manifest.csv` in the data package (data record doi:10.5281/zenodo.25135442).

The tool stops if two sources of the same count disagree. No image was read. Source file: `results/data_counts.json`, written by `tools/count_data_sources.py`.
