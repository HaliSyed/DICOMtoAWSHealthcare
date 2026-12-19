# Cost summary

List-price estimates in USD, from the public price list and our own hours or call counts. Items not itemised in the ledger (storage, data transfer) are not included.

| Item | Basis | List price (USD) |
|---|---|---|
| CPU development | about 8 h at 0.192 per h | 1.50 |
| GPU development | about 2.3 h at 0.9776 per h | 2.20 |
| AWS pipeline arm (development) | 199 images, 108 units | 0.35 |
| E8 freeze CPU run | 3.17 h at 0.34 per h | 1.08 |
| Missed-file diagnostic | under 0.05 h at 0.34 per h | 0.01 |
| E8 revision 1 GPU run | 1.62 h at 0.9776 per h | 1.58 |
| E8 Validation dry run | about 0.3 h at 0.34 per h | 0.10 |
| Lock-file install check | about 0.08 h at 0.34 per h | 0.03 |
| Validation dry run of the changed runner | about 0.24 h at 0.34 per h | 0.08 |
| Validation dry run of the final runner | about 0.23 h at 0.34 per h | 0.08 |
| Synthetic primary run with the check of the Test copy | about 0.30 h at 0.9776 per h | 0.29 |
| Final-path rehearsal on Validation files (not a result) | about 0.18 h at 0.9776 per h; rehearsal on Validation files, not a result | 0.18 |
| Rehearsal of the Test job script on Validation files (not a result) | 0.06 h at 0.9776 per h (started 17:04:57, powered off 17:08:36 UTC, 13 Dec 2026); rehearsal of the committed job script on Validation files, not a result | 0.06 |
| E8 final run on MIDI-B Test | 0.79 h at 0.9776 per h (server started 17:19:29, powered off about 18:06:36 UTC, 13 Dec 2026; scoring 17:28:54 to 18:06:13; includes reading the rehearsal log after the restart) | 0.77 |
| E9b stage 1: registration of the IXI volumes (CPU) | 7.04 h at 0.34 per h (CPU server started 16:26:40, script ended 23:28:55 and powered the server off about 23:29 UTC, 13 Dec 2026; 488 of 488 volumes, 0 failures) | 2.39 |
| E9b stage 2: the one training run (GPU) | about 1.19 h at 0.9776 per h in three starts on 14 Dec 2026, all g6.2xlarge copies of the GPU disk: 23:59:12 to about 00:05:35 UTC (us-east-1c, stopped before training, library install), 00:17:21 to about 00:18:35 (us-east-1c, stopped before training, missing library), 00:28:46 to about 01:32:30 (us-east-1d, GPU check and the one training run, 00:36:44 to 01:32:01) | 1.16 |
| E9b clean-up: logs copied from the two GPU copies before deletion (GPU) | 0.25 h at 0.9776 per h (14 Dec 2026: the two GPU copies started once more to copy the logs left on their disks to the bucket before deletion; 02:37:14 to 02:44:45 and 02:44:55 to 02:52:22 UTC) | 0.24 |
| **Total at list price** | | **12.10** |

**Source.** `results/costs.json`.
