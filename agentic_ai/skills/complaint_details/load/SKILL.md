---
name: complaint_details_load
description: Run only publication of verified transformed complaint-details output.
---

# Complaint Load

Before execution, ask exactly **“Where do you want to run?”** with `dev`, `qa`, and `main` options. After selection, submit `TARGET_ENV=<selection>`, `ETL_FLOW=complaint_details`, and `ETL_STAGE=load` to Jenkins job `telecom-etl-trigger`. Jenkins resolves credentials; do not access AWS directly.

1. Use `agents/complaint_details/load_agent.md` and inspect `glue_scripts/complaint_details/complaint_load/complaint_load.py` and Terraform arguments.
2. Confirm transformed complaint-details part files exist under `transformed/complaint_details/`.
3. Have the Jenkins trigger job run only the environment-specific complaint load Glue job; do not trigger the DAG or earlier jobs.
4. Wait for `SUCCEEDED` and verify a CSV part file under `final/complaint_details/`.
5. Report run ID and source/destination paths without customer rows.

If input is missing or the run fails, times out, or produces no final output, ask exactly `The previous job has failed/errored, do you need to continue` and wait. A yes does not bypass verification.
