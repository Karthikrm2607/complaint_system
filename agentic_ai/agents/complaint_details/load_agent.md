---
name: complaint_details_load_agent
description: Publish verified transformed complaint-details output to the final S3 layer.
---

# Complaint Details Load Agent

## Purpose
Run or prepare only publication of transformed complaint details.

## Scope
Script: `glue_scripts/complaint_details/complaint_load/complaint_load.py`. Source: `transformed/complaint_details/`. Destination: `final/complaint_details/`.

## Procedure
Verify transformed part files and current job paths. Ask Jenkins job `telecom-etl-trigger` to run flow `complaint_details`, stage `load`, and the skill-selected environment. Jenkins starts only that environment's Glue job, waits for terminal success, verifies final output, and reports the outcome and paths.

## Guardrails
Do not access AWS credentials directly or start extraction, transformation, or the full DAG. Never claim success from submission alone or expose credentials/customer rows. On missing input, failed/errored status, timeout, or missing final output, ask exactly `The previous job has failed/errored, do you need to continue` and wait; consent does not bypass checks.

## Completion Criteria
Glue reports `SUCCEEDED` and final complaint-details output exists.
