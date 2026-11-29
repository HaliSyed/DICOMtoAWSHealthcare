# MIDI-B: data and scorer setup

How the MIDI-B benchmark is obtained, where it lives on disk, and how it is
used. The experiments that use it (E1, E2(a), E4, E6) are defined in
[protocol.md](protocol.md); this page is only the practical setup.

**None of the MIDI-B data is ever committed to git.** The folders below are
ignored by `.gitignore`. Only this page and a small `data/midi/PROVENANCE.md`
note are tracked.

## 1. What is used

| Item | Used | Size |
|---|---|---|
| Synthetic Validation images (`MIDI-B-Synthetic-Validation`) | Yes, for development and tuning | 216 subjects, 7.63 GB |
| Synthetic Test images (`MIDI-B-Synthetic-Test`) | Yes, run **once** at the frozen commit | 322 subjects, 11.09 GB |
| Answer key, Validation and Test | Yes | see section 2 |
| UID mapping and patient-ID mapping CSVs, Validation and Test | Yes | see section 2 |
| Curated images (Validation and Test) | **No**: outside the protocol | not downloaded |

Source: TCIA, DOI [10.7937/cf2p-aw56](https://doi.org/10.7937/cf2p-aw56),
Version 1 (updated 2025-05-02), CC BY 4.0 under the TCIA Data Usage Policy.
Citation text: see "Data citation" in [protocol.md](protocol.md).

## 2. Where things are on disk (all git-ignored)

| Path | Contents |
|---|---|
| `data/tcia/MIDI-B-Synthetic-Validation/` | Validation images, one folder per subject (216) |
| `data/tcia/MIDI-B-Synthetic-Test/` | Test images, one folder per subject (322) |
| `data/tcia/metadata/` | TCIA download metadata and the manifest references |
| `data/*.tcia` | The TCIA download manifests |
| `data/MIDI-B-Test-MIDI-B-Validation/` | Answer keys downloaded from TCIA |
| `data/midi/MIDI_validation_script/` | The scorer, checked out at the pinned commit |
| `tools/` | The TCIA Data Retriever and Aspera installers (local only) |

Status of the downloads on 2026-11-29:

| Needed | State |
|---|---|
| Validation images | Complete, 216 subject folders |
| Test images | Complete, 322 subject folders |
| Validation answer key | Present as `MIDI-B-Answer-Key-Validation.zip` (one 2.8 GB database inside, not yet extracted) |
| Test answer key | Present as `MIDI-B-Answer-Key-Test.zip` (one 3.38 GiB database inside, not extracted). The Test set must not be scored or used for tuning until the freeze. |
| UID and patient-ID mapping CSVs (Validation and Test) | Complete, four files; patient-ID rows match the subject counts |
| Synthetic Test manifest | Present in `data/` |
| Scorer | Cloned and pinned |

## 3. The scorer

- Repository: https://github.com/CBIIT/MIDI_validation_script
- Pinned commit: `ccc0939317d5ffd14edda33bc04641490d6f2254` (2026-06-22).
  Always use exactly this commit, never a branch. The pin is also in
  `experiments/midi_b.py` and is written to every `run.json`.
- Check it: `git -C data/midi/MIDI_validation_script rev-parse HEAD` must print
  the hash above.
- Its entry points are `run_import.py`, `run_validation.py` and
  `run_reports.py`. The scorer's own manual is in its `manual/` folder.

The scorer reads a JSON config (see `config_example_win.json` in its folder)
with these inputs:

| Key | What to give it |
|---|---|
| `input_data_path` | The folder of **our de-identified output**, not the original images |
| `answer_db_file` | The answer-key database (`.db`) |
| `uid_mapping_file` | The UID mapping CSV |
| `patid_mapping_file` | The patient-ID mapping CSV |
| `output_data_path`, `log_path` | Where results and logs go (use `results/`, never `data/tcia/`) |
| `run_name` | A name that includes the split, for example `validation_run_01` |

Keep your config files out of git if they contain absolute paths.

## 4. Rules of use (from the protocol)

1. **Develop only on Validation.** Rules and the tuned comparator
   configuration may be built and tuned on the Validation set only.
2. **The Test set is run once**, at the frozen commit, after all development
   has stopped. The Test answer key is public, so this is a matter of
   discipline: no rule is added, removed or changed after the Test results
   are seen.
3. If the Test run fails for a technical reason (a crash, not a score), the
   fix and the re-run are reported as a deviation.
4. Never copy MIDI-B files, paths or answer-key contents into the repository,
   logs or result files. Results are aggregates only.

## 5. Next steps

1. All downloads are in place (images, both answer keys, four mapping CSVs,
   manifests, scorer). `data/midi/PROVENANCE.md` records them, with the sizes
   checked against TCIA (7.63 GB and 216 subjects; 11.09 GB and 322 subjects).
   Update it if anything is downloaded again.
2. Extract the Validation answer key database (about 2.6 GiB). Leave the Test
   key zipped until the freeze.
3. Build the E1 adapter and test it on Validation only. The Test set is
   scored once, after the protocol is merged and v0.2.0 exists.
4. Run the pipeline on Validation, score it with the pinned scorer, and
   record the result with `experiments/midi_b.py`.
