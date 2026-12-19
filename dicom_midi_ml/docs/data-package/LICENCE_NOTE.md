# Licence note

Status: Version 1 of the data package. Nothing below is legal advice.

## Licence of this package

**The synthetic images and the two set manifests in this package are released under the Creative Commons Attribution 4.0 International licence (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/.** The code in `generator.zip` carries its own licence file, `generator/LICENSE` (MIT).

Copyright in the generator code: Syed Haider Ali (see generator/LICENSE, MIT licence). Copyright in the drawn text and the manifests: the authors.

## Source and credit: MIDI-B

Every image file in this package is a modified copy of an image from the MIDI-B Synthetic Validation collection, published by The Cancer Imaging Archive (TCIA) under CC BY 4.0. The TCIA collection page, read on 14 December 2026, gives CC BY 4.0 for every MIDI-B file. CC BY 4.0 allows modified copies to be shared on three conditions: the source is credited, a link to the licence is given, and the changes are stated. Please cite the MIDI-B data set whenever these files are used:

Rutherford, M. W., Nolan, T., Pei, L., Wagner, U., Pan, Q., Farmer, P., Smith, K., Kopchick, B., Opsahl-Ong, L., Sutton, G., Clunie, D. A., Farahani, K., & Prior, F. (2025). Data in Support of the MIDI-B Challenge (MIDI-B-Synthetic-Validation, MIDI-B-Curated-Validation, MIDI-B-Synthetic-Test, MIDI-B-Curated-Test) (Version 1) [Data set]. The Cancer Imaging Archive. https://doi.org/10.7937/cf2p-aw56

## What we changed

CC BY 4.0 asks us to say what we changed. Each of the 3,600 files is a modified copy of one of 56 MIDI-B Synthetic Validation images (CR, DX or MG; no burned-in text according to the MIDI-B answer key); the two set manifests name the source image of every file. Compared element by element with its source image (14 December 2026), a file differs only as follows.

Pixels: only the first frame is kept. Text drawn into it:

- leaking group (1,200 files): a made-up identifier (a name, a patient number, a birth date or an accession number, all invented by our script);
- harmless group (1,200 files): a harmless mark (for example L, R, AP, "5 cm");
- clean group (1,200 files): none; the pixels are not changed.

The text is drawn in Aileron Regular, the font Pillow bundles, released under CC0 1.0 (https://dotcolon.net/fonts/aileron/).

Header elements that differ from the source:

- AccessionNumber, PatientName, PatientID and PatientBirthDate: 1,200 files each (leaking group; replaced by the made-up values drawn into the pixels);
- BitsStored and HighBit: 2,656 files each;
- TransferSyntaxUID and the file-meta group length: 1,302 files each;
- NumberOfFrames: removed in 1,302 files;
- PhotometricInterpretation: 171 files.

The last four come from writing each image out again as a single uncompressed frame (Explicit VR Little Endian).

Every other header value, including names and numbers in descriptive fields, is unchanged from MIDI-B. The device and private (vendor) elements are among them, identical to the source in all 3,600 files. The made-up identifiers our script writes describe no person.

## Terms that pass to users

- Do not try to identify any person from these files, alone or combined with other data.
- Cite the MIDI-B collection (doi:10.7937/cf2p-aw56) and the TCIA publication: Clark K, Vendt B, Smith K, et al. The Cancer Imaging Archive (TCIA): maintaining and operating a public information repository. J Digit Imaging. 2013;26(6):1045-1057. doi:10.1007/s10278-013-9622-7.

This package is derived data in its own record, not a mirror of TCIA.

## Not covered by this package's licence

- The MIDI-B images themselves: obtain them from TCIA under its terms.
- `MIDI-B-Synthetic-Test_manifest.csv` holds file paths and checksums from the MIDI-B Synthetic Test collection, and no image. The paths and the published MD5 values are TCIA's; they are listed only to identify the files our study read.
