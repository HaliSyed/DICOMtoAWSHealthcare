# Table S1 (version 2 Table S1, with version 2 Table I)

Copied unchanged by `tools/extract_v2_tables.py` from the published paper version 2, `DICOM-deid-preprint-v2-2026-12-06.pdf`, Zenodo record 24899378, MD5 efcdd1d114dde48268474d0e4418c4e6. Page footers of the PDF are left in place where a table runs over a page.

## Version 2, Table S1 (pages 27 to 30), words in reading order: the PDF does not give the column borders, so each row reads item, basic profile, research-utility profile, with line breaks as printed

```text
Table S1. The 63 items rated in E5, and what each profile does to them (rules at commit
6921c55, as shown to the raters).
# Item (DICOM attribute) Basic profile Research-utility
profile
1 PatientName Replaced by a
pseudonymous token;
the same patient
always gets the same
token
Same
2 PatientID Replaced by the same
patient token
Same
3 AccessionNumber Replaced by a
pseudonymous
accession token
Same
4 PatientBirthDate Emptied; age kept
only as a 10-year band
Emptied, after the
exact age at the
study is written to
PatientAge
5 PatientBirthTime Emptied Same
6 PatientAge Removed; only the 10-
year band is kept
Kept exactly in the
finest unit; 90 and
over written as
090Y
7 PatientSize Removed Kept
8 PatientWeight Removed Kept
Page 27 of 31

# Item (DICOM attribute) Basic profile Research-utility
profile
9 All dates and date-times Shifted by the
patient's whole-week
offset (-26 to +26
weeks); intervals kept
Same
10 All other person names Emptied Same
11 Study, series and image UIDs Replaced by new
UIDs; links between
images kept
Same
12 Private (vendor-specific) tags Removed Same
13 Overlays (60xx) Removed Same
14 Curves (50xx) Removed Same
15 StudyDescription Names and dates
removed from the
text
Same
16 SeriesDescription Names and dates
removed from the
text
Same
17 ProtocolName Names and dates
removed from the
text
Same
18 ReferringPhysicianName Emptied Same
19 StudyID Emptied Same
20 Images that often carry burned-in text Quarantined for
human review unless
marked as having
none
Same
21 OtherPatientIDs Removed Same
22 OtherPatientIDsSequence Removed Same
23 OtherPatientNames Removed Same
24 PatientBirthName Removed Same
25 PatientMotherBirthName Removed Same
Page 28 of 31

# Item (DICOM attribute) Basic profile Research-utility
profile
26 PatientAddress Removed Same
27 PatientTelephoneNumbers Removed Same
28 MedicalRecordLocator Removed Same
29 EthnicGroup Removed Same
30 Occupation Removed Same
31 MilitaryRank Removed Same
32 BranchOfService Removed Same
33 CountryOfResidence Removed Same
34 RegionOfResidence Removed Same
35 PatientReligiousPreference Removed Same
36 PatientComments Removed Same
37 AdditionalPatientHistory Removed Same
38 AdmittingDiagnosesDescription Removed Same
39 IssuerOfPatientID Removed Same
40 PatientInsurancePlanCodeSequence Removed Same
41 ResponsiblePerson Removed Same
42 ResponsibleOrganization Removed Same
43 ReferencedPatientSequence Removed Same
44 InstitutionName Removed Same
45 InstitutionAddress Removed Same
46 InstitutionalDepartmentName Removed Same
47 InstitutionCodeSequence Removed Same
48 StationName Removed Same
49 DeviceSerialNumber Removed Same
50 PhysiciansOfRecord Removed Same
51 PerformingPhysicianName Removed Same
Page 29 of 31

# Item (DICOM attribute) Basic profile Research-utility
profile
52 NameOfPhysiciansReadingStudy Removed Same
53 OperatorsName Removed Same
54 RequestingPhysician Removed Same
55 ReferringPhysicianAddress Removed Same
56 ReferringPhysicianTelephoneNumbers Removed Same
57 RequestedProcedureID Removed Same
58 ScheduledProcedureStepID Removed Same
59 PerformedProcedureStepID Removed Same
60 StudyComments Removed Same
61 ImageComments Removed Same
62 RequestedContrastAgent Removed Same
63 TextComments Removed Same
```

## Version 2, Table I (page 6)

```text
Table I. De-identification rules (release v0.2.0)

Target                                                Action
Private tags; overlays (60xx); curves (50xx)          Removed
Listed patient, staff, institution, device and free-  Removed, including inside sequences
text attributes
PatientBirthDate, PatientBirthTime,                   Emptied (kept as Type 2)
ReferringPhysicianName, StudyID
Every PN element                                      Emptied
Every DA / DT element                                 Shifted by the patient's offset
Every non-standard UI (except SOP class UIDs)         Remapped to a deterministic 2.25 UID
PatientName, PatientID                                Replaced by the patient token
AccessionNumber                                       Replaced by an accession token
```
