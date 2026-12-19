# Rehearsal of the E8 Test job script on Validation files (13 December 2026): not a result

**Purpose.** The committed job script for the Test run (commit d8cf046) was run unchanged on 144 MIDI-B Validation files in throwaway folders on the GPU server, to check the path from start to power off. Nothing seen was used to change any value. Test was not touched. **Outcome.** Every condition set beforehand was met: the file was the committed one, the checkout was the expected commit with no uncommitted file, the bytes matched the manifest, the run ended with exit code 0 (17:06:31 to 17:07:40 UTC), all eight counts equalled the dry run of the final runner (see E8-dryrun2.md), a search of the logs for the header values of the sample found none, and nothing was kept afterwards (throwaway folder, tag and bundle deleted; no results folder; Test folder unchanged).

**Two process faults, recorded under the rule of 11 December 2026 that every run is recorded.** Neither is in the job script and neither touched a result.
1. The helper that wrapped the rehearsal did not copy its clean-up log to the bucket before the server powered off (17:08:36 UTC). The server was restarted at 17:19 UTC to read the log from its disk; the log was then copied to the private bucket.
2. After that restart the server ran from 17:19 to 17:25 UTC with no safety stop: the first command sent, which carried the stop, was malformed and was rejected before it reached the server. The stop was set at 17:25:49 UTC. Nothing ran on the server in that time.

**Cost at list price.** USD 0.06. **Source.** `messages/e8_job_script_rehearsal_result_2026-12-13.md`; logs in the private bucket under `bench/e8rehearsal3/`.
