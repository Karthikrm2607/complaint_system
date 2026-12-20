---
name: subscriber_details
description: Run or coordinate the subscriber details ETL flow, optionally for one stage only.
---

# Subscriber Details Workflow

This skill owns the subscriber-details pipeline only. Its Airflow DAG is `telecom_subscriber_details_etl`; it is independent from the complaint-details DAG.

## Invocation

Before any run, ask exactly **“Where do you want to run?”** and offer `dev`, `qa`, and `main`. Wait for the selection. Then submit `TARGET_ENV=<selection>`, `ETL_FLOW=subscriber_details`, and `ETL_STAGE=full` to the configured Jenkins job `telecom-etl-trigger`. The skill does not read Jenkins credentials. If the agent-to-Jenkins trigger integration is unavailable, do not attempt direct AWS access or claim that the run started; report the integration blocker.

- `/subscriber_details` runs extract, transform, and load in order.
- `/subscriber_details extract` runs extraction only.
- `/subscriber_details transform` runs transformation only after checking prerequisites.
- `/subscriber_details load` runs publication only after checking prerequisites.
- For an unknown stage, ask whether the user means `extract`, `transform`, or `load` before taking action.

## Full Workflow

1. Follow `extract/SKILL.md`. Extract `COUNTRY`, `CITY`, `ADDRESS`, `STAFF`, `POSTPAID_PLAN`, `PREPAID_PLAN`, `COMPLAINT`, and `SUBSCRIBER` from the configured MySQL source to the selected environment's `raw/subscriber_details/` prefix.
2. Wait for Glue success and verify a CSV part file exists under each lower-case table prefix. Do not continue if any table is missing.
3. Follow `transform/SKILL.md`. Combine the historical subscriber/address/lookup data with subscriber and address delta CSVs and write the subscriber snapshot under the selected environment's `transformed/subscriber_details/` prefix.
4. Wait for Glue success and verify the transformed part file.
5. Follow `load/SKILL.md`. Publish the transformed output under the selected environment's `final/subscriber_details/` prefix.
6. Verify the final part file before reporting completion.

## Execution and Failure Rules

- For a full run, trigger only `telecom_subscriber_details_etl` and let its Glue run sensors and S3 sensors gate each stage. Never start duplicate Glue runs alongside that DAG.
- For a stage-only request, run only its corresponding Glue job; do not trigger the full DAG.
- On failed/errored status, timeout, or missing expected output, ask exactly `The previous job has failed/errored, do you need to continue` and wait. A yes allows retry/recovery, not bypassing the output check.
- Report run IDs and verified paths. Never claim success based on submission alone, expose credentials, or include customer rows.

## Completion

Complete means all three Glue stages succeeded and the final subscriber-details output is present. Otherwise state the exact stage and gate that prevented completion.
