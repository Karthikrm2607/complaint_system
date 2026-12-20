---
name: subscriber_details_load
description: Run only publication of verified transformed subscriber-details output.
---

# Subscriber Load

Before execution, ask exactly **“Where do you want to run?”** with `dev`, `qa`, and `main` options. After selection, submit `TARGET_ENV=<selection>`, `ETL_FLOW=subscriber_details`, and `ETL_STAGE=load` to Jenkins job `telecom-etl-trigger`. Jenkins resolves credentials; do not access AWS directly.

1. Use `agents/subscriber_details/load_agent.md` and inspect `glue_scripts/subscriber_details/subscriber_load/subscriber_load.py` and Terraform arguments.
2. Confirm transformed subscriber-details part files exist under `transformed/subscriber_details/`.
3. Have the Jenkins trigger job run only the environment-specific subscriber load Glue job; do not trigger the DAG or earlier jobs.
4. Wait for `SUCCEEDED` and verify a CSV part file under `final/subscriber_details/`.
5. Report run ID and source/destination paths without customer rows.

If input is missing or the run fails, times out, or produces no final output, ask exactly `The previous job has failed/errored, do you need to continue` and wait. A yes does not bypass verification.
