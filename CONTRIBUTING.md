# Contributing

Thank you for your interest. Bug reports, questions, new de-identification rules,
tests and documentation fixes are all welcome.

## Never share patient data

This repository holds **synthetic data only**. Do not attach real DICOM files,
HL7 messages, screenshots of real images, or any value copied from a real
record to an issue, a pull request or a discussion, even if you believe it is
de-identified. To show a problem, reproduce it with `dicom-deid synth` or
describe the attribute by its tag and name, never by its value.

If you find a way the pipeline lets an identifier through, please report it
privately (see [SECURITY.md](SECURITY.md)) rather than in a public issue.

## Set up

```bash
git clone https://github.com/HaliSyed/DICOMtoAWSHealthcare.git
cd DICOMtoAWSHealthcare
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt   # the package (editable) with the test and AWS extras
pytest                            # all tests must pass
```

The end-to-end check that CI also runs:

```bash
dicom-deid synth
dicom-deid ingest
python scripts/leak_scan.py       # must print "Leaks found: 0"
```

## Making a change

1. Open an issue first for anything larger than a small fix, so we can agree on
   the approach.
2. Work on a branch and open a pull request into `main`. `main` is protected:
   every pull request needs one approving review and a green test run.
3. Keep each pull request to one change, with a short description of what it
   does and why.

### De-identification rules

Changes to `dicom_deid.py`, `verify.py`, `pseudonym.py` or `text_deid.py` need:

- a test that fails without the change and passes with it;
- a clean `pytest` run and a clean `scripts/leak_scan.py` run.

Changing how tokens, UIDs or date shifts are derived breaks linkage with data
that was de-identified earlier. Say so clearly in the pull request.

### Style

- Type hints, and short docstrings that explain *why*, not only *what*.
- Error and audit messages name the attribute, never its value.
- Keep the database code portable: SQLAlchemy types only.
- A new dependency goes into `pyproject.toml` and into the library table in
  [TESTING.md](TESTING.md), with the reason it is needed.
- Update [TESTING.md](TESTING.md) when tests or results change, and
  [README.md](README.md) when features or commands change.

## The study

The evaluation protocol in [docs/protocol.md](docs/protocol.md) is frozen.
A change to it is a dated deviation entry in that file, agreed by the study
team; please open an issue rather than editing it directly.

## Licence

By contributing you agree that your contribution is released under the
[MIT License](LICENSE) of this repository.
