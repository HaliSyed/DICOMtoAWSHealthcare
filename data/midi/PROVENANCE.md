# MIDI-B provenance

Record of the MIDI-B copy used in this study. Aggregates only: no subject IDs,
no file names, no identifiers. The data itself is never in git (see
[docs/midi_b.md](../../docs/midi_b.md)). Last checked 2026-11-29 (after the
mapping files were added).

## Source

| Item | Value |
|---|---|
| Collection | Data in Support of the MIDI-B Challenge (Synthetic Validation, Curated Validation, Synthetic Test, Curated Test) |
| Host | The Cancer Imaging Archive (TCIA) |
| DOI | 10.7937/cf2p-aw56 |
| Version | 1, updated 2025-05-02 |
| Licence | CC BY 4.0 under the TCIA Data Usage Policy; citation required |
| First access | 2026-07-02 |
| Copy used for this repository's runs | Downloaded 2026-11-28 |
| Collections used | `MIDI-B-Synthetic-Validation` and `MIDI-B-Synthetic-Test` only; the Curated collections are not used |

## Images: size check against TCIA

| Set | Subject folders | DICOM files (`.dcm`) | Bytes on disk | TCIA lists | Match |
|---|---|---|---|---|---|
| Synthetic Validation | 216 | 23,921 | 7,630,738,030 (7.63 GB) | 216 subjects, 241 studies, 280 series, 23,921 images, 7.63 GB | Yes |
| Synthetic Test | 322 | 29,660 | 11,094,310,579 (11.09 GB) | 322 subjects, 364 studies, 428 series, 29,660 images, 11.09 GB | Yes |

The folders hold more files than the images. The TCIA Data Retriever writes one
`.csv` and one extensionless file for every series: 280 of each in Validation
and 428 of each in Test. With those, the totals on disk are 24,481 files
(Validation) and 30,516 files (Test).

## Download manifests (SHA-256)

| Manifest | SHA-256 |
|---|---|
| `TCIA-MIDI-B-Synthetic-Validation_20250502.tcia` | `e6dceb5fcc354121049aee001333724fcc931ab214c9e78e9dbc406878f5a452` |
| `TCIA-MIDI-B-Synthetic-Test_20250502.tcia` (19,903 bytes; downloaded from the TCIA collection page on 2026-11-29) | `7352096ef8fd7892898e465569487f15e0ac5894e2b9c01d045128c222eb3cee` |

The Retriever's metadata folder records the Test image download as
`TCIA-MIDI-B-Synthetic-Test_20250502-2aa15544d9e5`.

A Curated Validation manifest file is also on disk. It is not used and no
Curated images were downloaded.

## Answer keys and mapping files

| Item | State |
|---|---|
| Validation answer key | Present: `MIDI-B-Answer-Key-Validation.zip`, 177,019,344 bytes, SHA-256 `29969c1eeab775aca65bbe5110dec578b9f4d2df0f9ce18b6c331dd4781748f3` (one database inside, 2,800,508,928 bytes = 2.61 GiB, matching the 2.6 GB on the TCIA page; zip integrity checked; not yet extracted) |
| Test answer key | Present: `MIDI-B-Answer-Key-Test.zip`, 231,489,035 bytes, SHA-256 `dfa352e47f99fb75407b6f09364370b87c9b63aeaaac7f8a428e83ed8f282deb` (one database inside, 3,633,639,424 bytes = 3.38 GiB, matching the 3.38 GB on the TCIA page; zip integrity checked; not yet extracted). Downloaded 2026-11-29 through Aspera. |
| Validation patient-ID mapping | Present: `MIDI-B-Patient-Mapping-Validation.csv`, 5,385 bytes, 216 rows, SHA-256 `9477af61aad9ef65d467b6374896ab6950db68488314dadfbd0ed6e287036adb` |
| Test patient-ID mapping | Present: `MIDI-B-Patient-Mapping-Test.csv`, 8,030 bytes, 322 rows, SHA-256 `1c492dd6d6880c35dd2d5d5728d26413ae2fd7f755409adbe78201456c68e313` |
| Validation UID mapping | Present: `MIDI-B-UID-Mapping-Validation.csv`, 3,129,967 bytes, 27,946 rows, SHA-256 `b4e147916da7f23d9c25a81908732490516883b445f1945429f168b86d8ff438` |
| Test UID mapping | Present: `MIDI-B-UID-Mapping-Test.csv`, 4,114,671 bytes, 36,738 rows, SHA-256 `e5e516aceb558709abc78e08ff510d5902e49862f9171e2dd147d6493ce87bbe` |

The patient-ID mappings have one row per subject (216 and 322), matching the
subject counts above.

## Scorer

| Item | Value |
|---|---|
| Repository | https://github.com/CBIIT/MIDI_validation_script |
| Pinned commit | `ccc0939317d5ffd14edda33bc04641490d6f2254` (2026-06-22) |
| Checked out | Yes, in `data/midi/MIDI_validation_script/` (HEAD matches the pin) |

## Download tools (SHA-256)

| File | SHA-256 |
|---|---|
| TCIA Data Retriever installer | `90d1971ebd8eee35a7d3df68415b31ee8941cad70a0f171b31fdf5605059d0f9` |
| IBM Aspera Desktop 1.1.1 (x64) | `e5ef8bdb9d6aa32aa3d80d051fabd1f8262218623dd6703949478b8dc7cb1c93` |
| IBM Aspera Connect 4.2.19.956 (Windows installer) | `4ec4436b019f336c05557a4df9f77488913c5338e0c69c77c7d1cf859746fc57` |

The installers are local only and are not committed.
