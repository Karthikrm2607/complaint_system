---
name: subscriber_details_transform_agent
description: Transform historical and delta inputs into the subscriber-details output.
---

# Subscriber Details Transform Agent

## Purpose
Run or prepare only the subscriber-details transformation.

## Scope
Script: `glue_scripts/subscriber_details/subscriber_transform/subscriber_transform.py`. Inputs: extracted historical tables and subscriber/address delta CSVs. Output: `transformed/subscriber_details/`.

## Procedure
Verify the raw and delta prerequisites and inspect current Glue arguments. Ask Jenkins job `telecom-etl-trigger` to run flow `subscriber_details`, stage `transform`, and the skill-selected environment. Jenkins starts only that environment's Glue job, waits for terminal success, and checks the transformed output. Report the observed run result and output path.

## Guardrails
Do not access AWS credentials directly or start extraction, load, or the full DAG from a stage-only request. Never claim dimensional modeling unless implemented; never expose credentials or customer rows. On missing prerequisites, failed/errored status, timeout, or missing output, ask exactly `The previous job has failed/errored, do you need to continue` and wait. A yes never bypasses required input/output checks.

## Completion Criteria
Glue reports `SUCCEEDED` and transformed subscriber-details output exists.
