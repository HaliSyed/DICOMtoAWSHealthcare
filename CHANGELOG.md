# Changelog

Releases are archived on Zenodo; the concept DOI
[10.5281/zenodo.24508517](https://doi.org/10.5281/zenodo.24508517) always
resolves to the latest one.

## Unreleased

- `dicom_midi_ml/`: the E8 and E9b extension, release v0.6.0
  ([10.5281/zenodo.25188992](https://doi.org/10.5281/zenodo.25188992)), and DOI
  badges for the paper, software and data in the README (#33).
- Protocol deviations 9 to 11 for the E8 and E9 extension; the earlier E8 plan
  is renamed F1 (#32).
- Version 2 title in CITATION.cff and a department in the author list (#31).
- Preprint version 2 DOI added to the README, the wiki and CITATION.cff (#30).
- Deviations 7 and 8: the comparison of de-identification tools is dropped, and
  the Retain Patient Characteristics Option (113108) is declared only by the
  utility profile (#29).
- Tests and experiments overview page, and a longer glossary (#28).
- Record of what runs on AWS, each data upload and each session (#27).
- Citation for release v0.3.0 and the version 1 preprint (#26).

## v0.3.0, 3 December 2026

Development complete; the release used for the MIDI-B Test run.
DOI [10.5281/zenodo.24782506](https://doi.org/10.5281/zenodo.24782506).

- Experiment scripts E1 to E7 with their tests: MIDI-B scoring (E1), leak
  capture (E2a), planted identifiers (E2b), linkage (E3), quarantine (E4),
  rater agreement (E5), performance (E6) and age fidelity (E7).
- The pipeline checked against every row of PS3.15 Table E.1-1, with every gap
  fixed (#23).
- Figures and tables for the paper, rebuilt from the saved result files (#22),
  and a project wiki page (#24).

## v0.2.0, 29 November 2026

Protocol frozen. DOI
[10.5281/zenodo.24649900](https://doi.org/10.5281/zenodo.24649900).

- The evaluation protocol `docs/protocol.md` for E1 to E7, merged before any
  experiment was run (#8, #11, #12).
- The `utility` profile, which keeps exact age capped at 090Y (#8, #9), and the
  synthetic cohort generator (#8).
- Pinned dependencies and CI on Linux, macOS and Windows (#7); the pipeline
  tested against PostgreSQL 18 (#11).

## v0.1.0, 24 November 2026

First release (Phase 0). DOI
[10.5281/zenodo.24508518](https://doi.org/10.5281/zenodo.24508518).

- Read DICOM, including compressed and multi-frame files; extract metadata;
  de-identify with the `basic` profile; verify independently;
  quarantine files that cannot be released; store in a local database.
