---
name: complaint_details_transform
description: Run only complaint-details transformation after validating raw and delta inputs.
---

# Complaint Transform

Before execution, ask exactly **“Where do you want to run?”** with `dev`, `qa`, and `main` options. After selection, submit `TARGET_ENV=<selection>`, `ETL_FLOW=complaint_details`, and `ETL_STAGE=transform` to Jenkins job `telecom-etl-trigger`. Jenkins resolves credentials; do not access AWS directly.

1. Use `agents/complaint_details/transform_agent.md` and inspect `glue_scripts/complaint_details/complaint_transform/complaint_transform.py` and Terraform arguments.
2. Confirm complaint, subscriber, and staff raw outputs plus complaint, subscriber, and staff delta inputs exist.
3. Have the Jenkins trigger job run only the environment-specific complaint transform Glue job; do not trigger the DAG or load job.
4. Wait for `SUCCEEDED` and verify `transformed/complaint_details/` contains a CSV part file.
5. Report run ID and verified output path without customer rows.

If a prerequisite is missing or the run fails, times out, or produces no output, ask exactly `The previous job has failed/errored, do you need to continue` and wait. A yes does not bypass input/output checks.
