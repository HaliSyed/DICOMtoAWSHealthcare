# What runs on AWS

Most of the study runs on a laptop. AWS is used for one job only: scoring the pipeline on the public MIDI-B
data (E1, with E2(a) and E4 run from the same output). The official MIDI-B scorer loads the whole answer key
into memory: 6.2 million rows for Validation, more for Test. That needs more memory than the laptop has. This page
records what is on AWS, when data was uploaded and every session the machine ran.

## What is on AWS

| Item | Details |
|---|---|
| Region | Ireland (eu-west-1) |
| Storage | One private S3 bucket: all public access blocked, AES-256 encryption, plain-HTTP requests refused, ACLs off |
| Machine | One `r6i.2xlarge` (8 vCPU, 64 GB), Ubuntu 22.04, 200 GB encrypted disk |
| Access | No inbound traffic. Reached through Session Manager only. Its role can read and write that one bucket and nothing else. IMDSv2 required |
| Cost controls | Stopped when not in use. Each job shuts the machine down when it finishes, with a safety shutdown after 3 h (6 h for the first run). An alarm stops it after 2 h below 2% CPU. Total compute cap for the study: 6 h |

## Resources, by name

Everything below was created for this study only, in one AWS account, in eu-west-1. Nothing else in the account is
used by it.

| Resource | Name | Purpose |
|---|---|---|
| EC2 instance | `midi-research` (`r6i.2xlarge`) | Runs the MIDI-B scorer for E1, then E2(a) and E4 |
| EBS volume | 200 GB `gp3`, encrypted, attached to `midi-research` | Working copy of the data, the Python environment and outputs |
| IAM role and instance profile | `midi-research-ec2-role` | Lets the machine use Session Manager and the one bucket |
| Role policies | `AmazonSSMManagedInstanceCore` (AWS managed); inline `bucket-access-midi-b-only` | Session Manager access; read and write on the study bucket only |
| Security group | no inbound rules | No ports open; the machine is reached only through Session Manager |
| CloudWatch alarm | `midi-research-idle-stop` | Stops the machine if it sits idle (see below) |
| S3 bucket | `midi-b-research-523e8f04` | Public MIDI-B data and the job outputs (see below) |

## How the machine is stopped after every job

The machine is started only to run a job and is stopped when the job ends. Three independent layers make sure it
does not keep running:

1. **The job stops the machine itself.** Each job script starts with a safety timer and stops the machine on exit,
   whether the job succeeded, failed or was interrupted. The pattern used by every job (the Test run's script):

   ```bash
   shutdown -h +180 "safety stop after 3 hours"     # hard limit for this job
   finish() {
     aws s3 cp /tmp/run.log s3://$BUCKET/results/ops/<job>.log   # keep the log
     aws s3 sync /srv/midi/results/<outputs> s3://$BUCKET/results/<outputs>
     shutdown -h now                                 # stop the machine
   }
   trap finish EXIT                                  # runs on success, failure or interruption
   ```

   Stopping from inside the machine stops it; it is not terminated, so the disk is kept.
2. **The laptop launcher stops it too.** A launcher that waits for its job calls `aws ec2 stop-instances` when the
   job ends, whatever its outcome. A launcher that starts a long job and detaches (as for the Test run) stops the
   machine itself if anything fails before the job has started; after that, layers 1 and 3 apply.
3. **The idle alarm.** `midi-research-idle-stop` stops the machine when average CPU stays below 2% for 2 hours
   (24 periods of 5 minutes).

Every session is listed below with its start time and hours, from the study's compute log.

## The S3 bucket

| Property | Setting |
|---|---|
| Name and region | `midi-b-research-523e8f04`, eu-west-1 |
| Access | Private. All public access blocked, ACLs off. The bucket policy refuses any request not made over HTTPS |
| Encryption | AES-256 (SSE-S3) on every object |
| Versioning | Off |
| Lifecycle | Incomplete multipart uploads are deleted after 3 days |

What it holds (4 Dec 2026):

| Prefix | Contents | Size |
|---|---|---|
| `midi-b/images/`, `midi-b/keys/`, `midi-b/manifests/` | Public MIDI-B Validation and Test: images, answer keys, mapping files and manifests, as downloaded from TCIA | 55,005 objects, 19.1 GB |
| `results/E1-dev/`, `results/E2a-dev/` | Development runs on Validation (never reported as results) | |
| `results/official_v030/` | The one official Test run: E1, E2(a) and E4 outputs with their `run.json` | |
| `results/ops/` | Job logs and the git bundle of the code each job ran | |
| `results/` in total | | 26 objects, 5.0 GB |

## What data goes there

Only **public** data from The Cancer Imaging Archive: the synthetic MIDI-B images, answer keys, mapping files and
manifests. **No hospital data, and nothing from Al-Kareem, is ever uploaded to AWS.** Al-Kareem runs happen on site.

Data is uploaded once per dataset, not on a schedule:

| Date | Upload | Why then |
|---|---|---|
| 29 Nov 2026 | MIDI-B Validation: images, answer key, mapping files | Development of E1 and E2(a) |
| 3 Dec 2026 | MIDI-B Test: images, answer key, mapping files, manifest | Only after release v0.3.0 was tagged ("development complete"), as the protocol requires |

The code is not cloned from GitHub on the machine. Each job receives a git bundle of the exact commit or tag it
runs, installs the pinned environment from `requirements-lock.txt`, and records the commit in its `run.json`.

## Every session the machine ran

| Date (UTC) | Hours | Approx. cost (USD) | Code | Job | Status |
|---|---|---|---|---|---|
| 30 Nov, 05:46 | 0.41 | 0.23 | development branch | E1 on Validation | Development only, not a result |
| 30 Nov, 06:12 | 0.08 | 0.04 | development branch | Diagnostics of that run | Development only |
| 30 Nov, 06:57 | 0.43 | 0.24 | development branch | E1 rerun with failure reasons, and E2(a) on Validation | Development only |
| 30 Nov, 11:07 | 1.89 | 1.07 | none | The launcher on the laptop stopped after starting the machine; no job was sent and the machine sat idle until it shut down | No output |
| 1 Dec, 06:08 | 0.41 | 0.23 | 974787d (rules identical to v0.3.0) | E1 and E2(a) on Validation after the PS3.15 Table E.1-1 rules (deviation 6) | Development only |
| 3 Dec, 16:01 | 0.55 | 0.31 | tag v0.3.0 (be9b27e) | **The one official MIDI-B Test run: E1, E2(a), E4** | Done; finished cleanly, machine stopped itself. These are the reported results |

Validation runs are development only and are never reported as results (deviation 5). The Test set was run
once, on 3 Dec 2026. Total machine time for the study: 3.77 h of the 6 h cap, about 2.12 USD. A second Test run would need a dated deviation in [protocol.md](protocol.md). The E1 script refuses to
run on Test without the v0.3.0 tag and an explicit confirmation flag, and it refuses a repeat run without a
deviation number.

## How often the tests run

The unit tests (`pytest`, about 245 tests, small made-up files only) do not run on AWS. They run:

- before every push, through `tools/sync_to_main.py` (which also scans for secrets);
- on GitHub Actions for every pull request and every push to `main`, on Linux, macOS and Windows with Python 3.11
  and 3.12;
- before each official run. An experiment script is merged with its tests before its official run starts.

On the machine, the Test job checks out the bundled tag v0.3.0, prints which installed package it imports, and
runs the PS3.15 Table E.1-1 check (`python -m dicom_deid.ps315_check`) before scoring.

## Where the results go

Each job writes its outputs and `run.json` to the bucket under `results/`, and they are copied back to the laptop.
Result files stay outside the tracked tree, and the paper's numbers are built from them by
`paper/figures/make_figures.py`.

## Current state and clean-up

On 4 Dec 2026 all planned AWS work is done. The machine is **stopped**, so it costs nothing for computing time. Two
things are still billed: the 200 GB disk (about 17 to 18 USD a month) and the bucket (about 0.6 USD a month).

The machine is kept, stopped, until the authors decide whether the E1 comparison with another de-identification tool
is run (it would run on this machine). After that, it is terminated, which deletes its disk. The bucket is kept
because it holds the official Test run outputs. If the study's AWS resources are removed later, they are removed in
this order: the instance (terminate), the alarm, the security group, the instance profile and role, then the bucket.
Each step will be added to this page with its date.

**6 Dec 2026.** The reviewer decided that the E1 comparison with another de-identification tool is not run (Deviation 7). The
machine was therefore terminated, which deleted its 200 GB disk. The official Test run outputs were already in the
bucket and copied to the study laptop. The bucket is kept. Remaining resources: the alarm, the security group, the
instance profile and role, and the bucket.
