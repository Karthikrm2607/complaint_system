---
name: subscriber_details_extract
description: Run only subscriber workflow extraction and verify every configured source-table output.
---

# Subscriber Extract

Before execution, ask exactly **“Where do you want to run?”** with `dev`, `qa`, and `main` options. After selection, submit `TARGET_ENV=<selection>`, `ETL_FLOW=subscriber_details`, and `ETL_STAGE=extract` to Jenkins job `telecom-etl-trigger`. Jenkins resolves credentials; do not access AWS directly.

1. Use `agents/subscriber_details/extract_agent.md` and inspect `glue_scripts/subscriber_details/subscriber_extract/subscriber_extract.py` and Terraform arguments.
2. The environment-specific job is named `<project>-<environment>-subscriber-extract`. Do not reveal secret values.
3. The Jenkins trigger job starts only this Glue job and verifies its terminal state and expected raw outputs. Do not trigger the full Airflow DAG or downstream jobs.
4. Wait for `SUCCEEDED` and verify CSV part files under `raw/subscriber_details/{country,city,address,staff,postpaid_plan,prepaid_plan,complaint,subscriber}/`.
5. Report the run ID, output checks, and failures without customer rows.

If the run fails, times out, or a table output is missing, ask exactly `The previous job has failed/errored, do you need to continue` and wait. A yes permits retry/recovery, not a success claim without all files.
