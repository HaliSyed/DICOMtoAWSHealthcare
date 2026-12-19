# Protocol addendum for E8 and E9: amendments after tag v0.4.0

The addendum was frozen at tag v0.4.0 (commit 29f2e29, 11 Dec 2026); the redacted copy of that file is `protocol_addendum_E8_E9_v0.4.0_redacted.md`. This file lists every change made to the addendum after the tag, in the order of the document, with the date, the commit of the private working repository and the old and new text word for word. Where an old text held an item removed from the release, the same "[removed: <category>]" marker is used as in the redacted copy. The tag itself is not moved.

Amendments: 12.

## 1. Section 1 Common rules

Date: 12 Dec 2026. Commit: c38312c.

Old text:

> Nothing from [removed: hospital name].

New text:

> No hospital data. **[Edit of 12 Dec 2026, made after the v0.4.0 tag, for the public release: the name of a hospital was removed from this sentence, and an AWS account number was replaced by "[account number withheld]" in section 2.6 (comparison arms). No value, setting or rule changed. The v0.4.0 tag is not moved.]**

## 2. Section 2.5.2 Frozen detector threshold (new paragraph after the dry run)

Date: 11 Dec 2026. Commit: af9a774.

Old text:

> (none: new text added)

New text:

> **Method 6 false-alarm check: option B chosen by the founder (11 Dec 2026).** No pre-check on clean CR, DX and MG files (none exist in Validation outside the sample and the 56 sources). The pooled rate of clean files flagged by method 6 (against the 2% limit) and the rate among clean CR, DX and MG files only are both reported from the Test run itself. The finding that 26 of the 56 clean source files had text read at threshold 0.3 was seen before the Test run.

## 3. Section 2.5.2 Frozen detector threshold (new paragraph)

Date: 11 to 12 Dec 2026. Commit: af9a774, 0c821c5, ae89149, 40cd350, 8d35d6e, 6f00e3d, 4d0194e, b9b44fe, 6957829, 214b3d2 (ten edits as events happened; final text shown).

Old text:

> (none: new text added)

New text:

> **48-hour notice (11 Dec 2026).** Sent by the founder to Syed Raza Abbas, Dr Syeda Sana Ali and Dr Syeda Itrat Fatima. Two versions went out. First version: sent at 09:00 UK time (09:00 UTC, 13:00 Dubai) on 11 Dec 2026, as given by the founder; it was sent before the v0.4.0 tag existed (tag at 10:28:42 UTC) and so did not name it. Final version (names v0.4.0, commit 29f2e29): sent automatically when the copy was given, exact time **[TO FILL: from the sent message]**. **Deadline (fixed by the founder, changed 11 Dec 2026 from 13:00 to 12:00 because everyone is away at 13:00 on the Sunday): Sunday 13 December 2026, 12:00 Dubai time (08:00 UTC, 08:00 UK).** The authors had not been given a fixed time before this. **The notice with this fixed deadline (12:00 Dubai, reply requirements, option B) was sent officially by the founder on 11 Dec 2026; reported to me at 11:20 UTC (15:20 Dubai); the exact send time was not given and is not needed, since the deadline is fixed.** Written replies that cover the final notice, the v0.4.0 tag and Deviation 16, accept this deadline and choose option B may close the window early once all three are in. It is not calculated from any send time. Send times are approximate and are recorded as the founder gave them: first version, morning of 11 Dec 2026 (09:00 UK as first given); final version, approximately 13:00 Dubai on 11 Dec. The authors' written replies, with their own timestamps, are the record. Known inconsistency, left open: the final text names v0.4.0, tagged at 10:28:42 UTC, so a send before 09:00 UTC cannot have contained it. Verbal and WhatsApp go-aheads are recorded as reported and not counted; an author counts as agreed only on a pasted written reply that also accepts the deadline. Written replies as of 12 Dec 2026: Syed Raza Abbas replied by email with "I agree!" above the founder's 11 Dec request, which sets out the full paragraph (final notice, v0.4.0 tag at commit 29f2e29, Deviation 16, the deadline, option B); this is counted as his agreement to that paragraph (pasted by the founder on 12 Dec 2026; the time of the reply is not in the paste). His reply answers the founder's email of 11 Dec, 11:32 UK time. Later on 12 Dec 2026 the founder reported that Dr Syeda Sana Ali and Dr Syeda Itrat Fatima have also confirmed in writing, and decided that these emails need not be pasted; they are recorded on the founder's word, the replies are held by the founder and their text is not copied into this repository (the founder's decision of 12 Dec 2026 replaces the pasted-reply recording practice stated above). **Closed on 12 Dec 2026 by the founder: all three authors (Syed Raza Abbas, Dr Syeda Sana Ali, Dr Syeda Itrat Fatima) have agreed in writing to the paragraph above (final notice, v0.4.0 tag at commit 29f2e29, Deviation 16, the deadline, option B). No objection was received.** The times of the replies are not recorded and are not needed, because the window is not closed early: it closes at the fixed deadline, Sunday 13 December 2026, 12:00 Dubai time (08:00 UTC). v0.5.0 is not tagged and Test is not run.

## 4. Section 2.6 Comparison arms (development note)

Date: 12 Dec 2026. Commit: c38312c.

Old text:

> account [removed: account number],

New text:

> account [account number withheld],

## 5. Section 2.8 Test-set use (new note)

Date: 12 Dec 2026. Commit: 5b44aaa.

Old text:

> (none: new text added)

New text:

> **Note of 12 Dec 2026 (founder's decisions, written before the v0.5.0 tag and before any Test run; no value, threshold or decision rule changes).**
> 1. *Guard.* The guard now accepts only the tag v0.5.0 with a clean working tree; any other tag is refused. Before this change it accepted any tagged release. Shown on a clean checkout of v0.4.0: refused. The guard binds only code that contains it; v0.4.0 and earlier carry the earlier guard and are not used for Test.
> 2. *Results are saved as they are produced.* The runner writes each file's decision to a progress file as it is made. **Resuming a stopped run is the same single scoring, not a second one:** the same tag and commit, the same settings, the same file list and the same answer-key list, and only the files not yet scored are read by the detector. The runner checks all of these and refuses to resume if any differs; it refuses to start again over a stopped run without the resume flag, and refuses to run where a finished result exists. Every start is recorded in the result with its time and position. A stop and resume is reported in the paper.
> 3. *Intervals resample patients,* as section 1 says. Until this date the runner resampled files, which was not what section 1 says; no final figure was produced that way (the Validation dry run of 11 Dec, a pipeline check, was). The patient key is the PatientID of each file's header, held in memory only and written to no file. The runner first reads the headers of all files; if any readable file has no PatientID it stops before anything is scored, which is not a scoring. On Validation every one of the 23,921 files has one (216 patients, checked 12 Dec 2026). Test was not checked beforehand. The exact (Clopper-Pearson) intervals of 2.1 for the leaking counts are now in the result as well.
> 4. *The list of files whose pixels must be hidden* is built by `experiments/e8/make_positives_list.py` from the answer key (definition of 2.1). On 12 Dec 2026 it reproduced the Validation list of 9 Dec byte for byte (35 files, SHA-256 b9edc726d3f34ea99330d0088d2166f83126c61e60547edc93ba1a7117dc5192). For Test it is under the same guard, runs only inside the Test run, prints only a count and a checksum, and its output is not opened by anyone before the results are fixed.

## 6. Section 3.3 Model

Date: 12 Dec 2026. Commit: e746537.

Old text:

> Choice (proposed by [removed: tool name], authors confirm)

New text:

> Choice (proposed during review, authors confirm)

## 7. Section 3.4 Evaluation (E9b settings)

Date: 12 Dec 2026. Commit: e746537.

Old text:

> E9b settings (proposed by [removed: tool name] 10 Dec 2026, confirmed by the authors)

New text:

> E9b settings (proposed during review 10 Dec 2026, confirmed by the authors)

## 8. Section 3.4 Evaluation (erratum added after the E9b settings)

Date: 12 Dec 2026. Commit: 5b44aaa.

Old text:

> (none: new text added)

New text:

> **[Erratum, 12 Dec 2026: the network exactly as specified in this sentence has 184,001 parameters, counted from the layer list, not about 0.3 million. The figure was wrong; the network, the settings and every rule are unchanged.]**

## 9. Section 3.4 Evaluation (edit note added after the erratum)

Date: 12 Dec 2026. Commit: e746537.

Old text:

> (none: new text added)

New text:

> **[Edit of 12 Dec 2026, made after the v0.4.0 tag: the words saying who proposed an item were changed to "proposed during review" in this sentence, in 3.3 and in 3.11. No value, setting, rule or approval status changed. The v0.4.0 tag is not moved and keeps the earlier wording.]**

## 10. Section 3.11 E9b (per-fold condition)

Date: 12 Dec 2026. Commit: e746537.

Old text:

> **Proposed by [removed: tool name], NOT YET APPROVED and not part of the rule:**

New text:

> **Proposed during review, not approved by the authors and not part of the rule:**

## 11. Section 3.11 E9b (new note after the section)

Date: 12 Dec 2026. Commit: 6957829.

Old text:

> (none: new text added)

New text:

> **Note on the E9b runner (12 Dec 2026, after the v0.4.0 freeze).** The E9b script (`experiments/e9/run_e9b.py`, with `src/dicom_midi_ml/e9b.py` and `tests/test_e9b.py`) was written on 12 Dec 2026, after the v0.4.0 tag. It implements this section and section 3.4 as confirmed and changes no rule, value or threshold; the per-fold condition is not in it. It has not been run on IXI. Implementation details not fixed by the text above, recorded here before any run: (1) the outer folds are built as in `ixi_counts_baseline.py` (a permutation with seed 20261211 cut into five parts), so that the mean-age baseline is computed in the folds the network is scored in; checked from the spreadsheet alone, this gives 488 subjects (Guys 283, HH 138, IOP 67) and a baseline of 14.47 years (fold values 14.05 to 14.76), equal to `results/e9_prerun_facts.json`; with the whole-year ages from the study's label code the baseline is also 14.47, and no subject's date-based age differs from the recorded age by a year or more. (2) The inner 15% split depends on the seed and the fold number only. (3) The 2 mm input is the mean of each 2 x 2 x 2 block of the registered 1 mm volume, centre-padded to 96 x 112 x 96; the head mask is the voxels above 0. (4) The exact-label models are trained first and the sanity check is evaluated; the band and utility models are trained only if it passes. (5) The script refuses to run without `--final`, with uncommitted changes, or if its result file already exists, and writes no weights and no per-subject values. (6) Counted from the layer sizes given in 3.4, the network has 184,001 parameters; the text in 3.4 says about 0.3 million. The layer sizes are the confirmed setting and are used; the text of 3.4 is left unchanged.

## 12. Section 2.7 Data licence and attribution for the synthetic set (new entry after the paragraph of 10 Dec 2026)

Date: 14 Dec 2026. Commit: d11223b.

Old text:

> (none: new text added)

New text:

> **Option A decided (14 Dec 2026, after the v0.4.0 tag; the paragraph above is left as written on 10 Dec 2026).** The founder decided to release the 3,600 synthetic images under CC BY 4.0, with credit to MIDI-B and a statement of what was changed. The TCIA collection page, read on 14 Dec 2026, gives CC BY 4.0 for every MIDI-B file. Before release, every header element of all 3,600 files, private elements included, was compared with its own MIDI-B source image (`tools/check_synthetic_headers.py`): 0 hits on the local list of names that must not appear, private elements identical to the source in all 3,600 files, and no header element changed other than the patient fields of the leaking group and the image-encoding elements. Values in descriptive fields flagged by the pattern search are unchanged from MIDI-B; the founder accepted them on 14 Dec 2026, because MIDI-B was built from de-identified TCIA images with synthetic identifiers inserted. The images are released in a separate data record (restricted Zenodo draft, not yet published), not in this repository. No value, threshold or rule changes.
