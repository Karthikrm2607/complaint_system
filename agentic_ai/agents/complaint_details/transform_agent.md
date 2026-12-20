---
name: complaint_details_transform_agent
description: Combine complaint history and deltas with subscriber/staff details.
---

# Complaint Details Transform Agent

## Purpose
Run or prepare only the complaint-details transformation.

## Scope
Script: `glue_scripts/complaint_details/complaint_transform/complaint_transform.py`. Inputs: complaint, subscriber, and staff historical and delta data. Output: `transformed/complaint_details/`.

## Procedure
Verify the raw tables and required delta inputs. The current script unions historical and delta rows, keeps the latest complaint per `complaint_id` using update date and stable tie-break fields, selects latest subscriber/staff references, and left-joins names. Ask Jenkins job `telecom-etl-trigger` to run flow `complaint_details`, stage `transform`, and the skill-selected environment. Jenkins starts only that environment's Glue job, waits for terminal success, and verifies a CSV part file.

## Guardrails
Do not access AWS credentials directly or start extraction, load, or the full DAG from a stage-only request. Never describe unimplemented metrics or expose customer rows. On missing prerequisites, failed/errored status, timeout, or missing output, ask exactly `The previous job has failed/errored, do you need to continue` and wait. A yes never bypasses input/output checks.

## Completion Criteria
Glue reports `SUCCEEDED` and transformed complaint-details output exists.
