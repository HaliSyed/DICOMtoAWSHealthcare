# Security and privacy issues

This project removes identifying information from medical images. A way to make
the pipeline let an identifier through, to recover an identity from its output,
or to break the verifier is a security issue, and so is any other vulnerability
in the code.

## How to report

Please report it **privately**, not in a public issue:

- use GitHub's private vulnerability reporting: the **Security** tab of this
  repository, then **Report a vulnerability**.

Include the version or commit, the de-identification profile used, and the
steps to reproduce. Use synthetic files (`dicom-deid synth`) or describe the
DICOM attribute by tag and name. **Never send real patient data**, not even a
single value.

We aim to acknowledge a report within 7 days and to agree on a fix and a
disclosure date with you.

## Supported versions

Fixes are made on `main` and released as a new version. Older releases are not
patched; the versions used in the study are archived on Zenodo and stay as they
were.

## Scope

This software is a research tool. Its output is not a guarantee that data is
anonymous. See the [compliance notes](README.md#compliance-notes) and the
[known limitations](README.md#known-limitations-phase-0) in the README.
