# Synthetic burned-in text sets and Test manifest (data package)

Status: Version 1 of the data package. Licence: Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/; the code in `generator.zip` carries its own licence file (MIT). Companion data to the preprint doi:10.5281/zenodo.25066500.

Authors and affiliations:

- Syed Haider Ali, Aitropolis Technologies Ltd, UK and UAE. ORCID 0000-0002-0271-4811
- Syed Raza Abbas, Aitropolis Technologies Ltd, Cambridge, UK. ORCID 0009-0001-8158-3767
- Dr Syeda Sana Ali, Al Tadawi Specialty Hospital, Dubai, UAE. ORCID 0009-0001-0232-3175
- Dr Syeda Itrat Fatima, Department of Paediatrics (Bone Marrow Transplant), Addenbrooke's Hospital, Cambridge University Hospitals NHS Foundation Trust, Cambridge, UK. ORCID 0000-0002-5905-1174

## What this package is

Two sets of DICOM images with text drawn into the pixels by a script, used to test whether a text detector finds burned-in identifiers, and a manifest of the MIDI-B Synthetic Test images our study read. It holds no Test image, no answer key and no per-file result on Test.

## Credit and source: MIDI-B

**Every image file in this package is a modified copy of an image from the MIDI-B Synthetic Validation collection, published by The Cancer Imaging Archive (TCIA) under CC BY 4.0.** We did not create the underlying images. We share the modified copies under the same licence, with this credit and the list of changes below. Please cite the MIDI-B data set whenever these files are used:

Rutherford, M. W., Nolan, T., Pei, L., Wagner, U., Pan, Q., Farmer, P., Smith, K., Kopchick, B., Opsahl-Ong, L., Sutton, G., Clunie, D. A., Farahani, K., & Prior, F. (2025). Data in Support of the MIDI-B Challenge (MIDI-B-Synthetic-Validation, MIDI-B-Curated-Validation, MIDI-B-Synthetic-Test, MIDI-B-Curated-Test) (Version 1) [Data set]. The Cancer Imaging Archive. https://doi.org/10.7937/cf2p-aw56

The MIDI-B images are themselves synthetic in the sense used by their authors: real, de-identified images into which the MIDI-B authors placed fictitious patient details. The headers of our files keep those fictitious details from MIDI-B. No file in this package comes from a hospital or from any source other than MIDI-B Synthetic Validation.

## Which files derive from MIDI-B Validation images

All of them: 3,600 of 3,600 DICOM files (1,800 in set 1 and 1,800 in set revision 1). They are built from 56 source images, all with no burned-in text according to the MIDI-B Validation answer key, all of modality CR, DX or MG.

- `source_images_midi_b_validation.csv`: the 56 source images, with their path in the MIDI-B collection, size, MD5 and SHA-256.
- `synthetic_set_1_manifest.csv` and `synthetic_set_rev1_manifest.csv`: one row per file, with its archive, group, seed, the text drawn, its SHA-256, and the source image it was made from (column `source_image`, `source_sha256`). The last column says "yes" for every row.

## What we changed

CC BY 4.0 asks us to say what we changed. Each of the 3,600 files was compared, element by element, with its own MIDI-B source image (14 December 2026).

**Pixels.** Only the first frame of the source image is kept.

| Group | Files per set | Files in all | Text drawn into the pixels |
|---|---|---|---|
| leaking | 600 | 1,200 | a made-up identifier at a random place: a name, a patient number, a birth date or an accession number, all invented by the script |
| harmless | 600 | 1,200 | a harmless mark (for example L, R, AP, "5 cm") |
| clean | 600 | 1,200 | none: the pixels are not changed |

The made-up identifiers are drawn from short fixed lists in `generator/src/dicom_midi_ml/synthetic.py` (inside `generator.zip`) and from random digits; they describe no person.

**Header.** These elements differ from the source image:

| Element | Files | Why |
|---|---|---|
| AccessionNumber, PatientName, PatientID, PatientBirthDate | 1,200 each | leaking group only: replaced by the same made-up values drawn into the pixels |
| BitsStored and HighBit | 2,656 each | the image is written out again, single-frame and uncompressed (Explicit VR Little Endian) |
| TransferSyntaxUID and the file-meta group length | 1,302 each | as above |
| NumberOfFrames | removed in 1,302 | as above |
| PhotometricInterpretation | 171 | as above |

Every other header value, including names and numbers in descriptive fields, is unchanged from MIDI-B.

**Device and vendor elements.** These are among the unchanged values. DeviceSerialNumber is filled in 1,302 of the 3,600 files, and private vendor elements are present in all 3,600; in every file they are identical to the source image's. A search of every value for e-mail and web addresses, file paths, long account-like numbers, postcodes and a list of names that must not appear found nothing in any value we wrote.

## The two sets

| Set | Seed | How generated | Archives |
|---|---|---|---|
| set 1 | 20261210 | one run, 600 files per group | `synthetic_set_1_leaking.zip`, `synthetic_set_1_harmless.zip`, `synthetic_set_1_clean.zip` |
| set revision 1 | 20261215 to 20261220 | six runs (p0 to p5), one seed each, 100 files per group per run | `synthetic_set_rev1_p0.zip` to `synthetic_set_rev1_p5.zip` |

In our study the detection threshold was chosen on these sets after seeing the data, and set revision 1 was also used for one comparison of two methods: the 600 leaking files of set revision 1 (100 in each of the six archives) are the files of the 20-point comparison. The sets are not an independent test of the threshold. Method and results are in the paper and its repository, not in this package.

## How the files in this package were produced and checked

The archives were rebuilt on 13 December 2026 from the 56 MIDI-B source images with the code in `generator.zip` and the seeds above. Each rebuilt file was compared with the SHA-256 recorded when the set was first generated for the study; the outcome is in `PACKAGE_CHECK.txt`. The leaking and harmless files were rebuilt by running the generator with its seed. The clean files do not depend on the seed (a clean file is the source image written out again), so each was written once per source image with the generator's own write function and checked against the recorded SHA-256 like every other file. To rebuild a set yourself: download MIDI-B-Synthetic-Validation from TCIA, copy the 56 source images into one folder under the names in the first column of the source list, and unpack `generator.zip`. The archive holds one folder, `generator/`, with the script, its two modules, `requirements.txt` and a licence file. Install the packages named in `generator/requirements.txt`, then run from the folder that holds `generator/`, for example

    python generator/experiments/e8/make_synthetic_set.py <folder of the 56 images> <output folder> 100 20261215

with `generator/src` on the Python path (for example `PYTHONPATH=generator/src`). The arguments are the source folder, the output folder, the number of files per group and the seed. Then compare SHA-256 values with the manifest. Identical output was obtained on Linux and on Windows.

## Test manifest

`MIDI-B-Synthetic-Test_manifest.csv` lists the 29,660 image files of MIDI-B-Synthetic-Test in the copy we used (downloaded 28 November 2026): path in the collection, size, the MD5 published by TCIA in the per-series `md5hashes.csv` files, and the MD5 and SHA-256 of our copy. Every MD5 of our copy equals the TCIA value. The images themselves are not here; obtain them from TCIA: https://doi.org/10.7937/cf2p-aw56

## Not in this package

MIDI-B Test images, any answer key, per-file results or predictions, any hospital data, model weights.

## Files

The record holds 18 files, all at the top level, with no folders:

| File | Content |
|---|---|
| `README.md` | this file |
| `LICENCE_NOTE.md` | the licence, the credit to MIDI-B and the list of changes |
| `SHA256SUMS.txt` | SHA-256 of every other file in the record, then of each file inside `generator.zip` |
| `PACKAGE_CHECK.txt` | outcome of the rebuild check |
| `source_images_midi_b_validation.csv` | the 56 MIDI-B Validation source images |
| `synthetic_set_1_manifest.csv` | one row per file of set 1 |
| `synthetic_set_rev1_manifest.csv` | one row per file of set revision 1 |
| `MIDI-B-Synthetic-Test_manifest.csv` | list of the 29,660 MIDI-B Synthetic Test image files with checksums; no image |
| `generator.zip` | the `generator/` folder: the code that builds the sets |
| `synthetic_set_1_leaking.zip`, `synthetic_set_1_harmless.zip`, `synthetic_set_1_clean.zip` | set 1, 600 DICOM files each |
| `synthetic_set_rev1_p0.zip` to `synthetic_set_rev1_p5.zip` | set revision 1, six archives of 300 DICOM files each (100 per group) |
