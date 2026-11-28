# MIDI-B provenance

Record of the MIDI-B copy used in this study. Aggregates only: no subject IDs,
no file names, no identifiers. The data itself is never in git (see
[docs/midi_b.md](../../docs/midi_b.md)). Last checked 2026-11-29.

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

| Set | Subject folders | Files | Bytes on disk | TCIA lists | Match |
|---|---|---|---|---|---|
| Synthetic Validation | 216 | 24,481 | 7,630,738,030 (7.63 GB) | 216 subjects, 7.63 GB | Yes |
| Synthetic Test | 322 | 30,516 | 11,094,310,579 (11.09 GB) | 322 subjects, 11.09 GB | Yes |

## Download manifests (SHA-256)

| Manifest | SHA-256 |
|---|---|
| `TCIA-MIDI-B-Synthetic-Validation_20250502.tcia` | `e6dceb5fcc354121049aee001333724fcc931ab214c9e78e9dbc406878f5a452` |
| Synthetic Test | The `.tcia` file is not kept on disk. The TCIA retriever's metadata folder records the download as `TCIA-MIDI-B-Synthetic-Test_20250502-2aa15544d9e5`. |

A Curated Validation manifest file is also on disk. It is not used and no
Curated images were downloaded.

## Answer keys and mapping files

| Item | State |
|---|---|
| Validation answer key | Present: `MIDI-B-Answer-Key-Validation.zip`, 177,019,344 bytes, SHA-256 `29969c1eeab775aca65bbe5110dec578b9f4d2df0f9ce18b6c331dd4781748f3` (one database inside, not yet extracted) |
| Test answer key | Not yet downloaded |
| UID and patient-ID mapping CSVs, both sets | Not yet downloaded |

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
