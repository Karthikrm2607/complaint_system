---
description: Shared conventions for the two telecom ETL workflows and their agent/skill instructions.
---

# Agent Instructions

## Project Boundary

This directory documents workflow behavior; it is not the ETL runtime. Runtime implementations live in `../glue_scripts/`, Airflow DAGs in `../orchestration_airflow/`, and AWS resources in `../devops/terraform/`.

## Independent Flows

- Subscriber flow: DAG `telecom_subscriber_details_etl`, skill `subscriber_details`, raw prefix `raw/subscriber_details/`, output name `subscriber_details`.
- Complaint flow: DAG `telecom_complaint_details_etl`, skill `complaint_details`, raw prefix `raw/complaint_details/`, output name `complaint_details`.
- Each DAG has its own extract, transform, and load Glue jobs and is triggered independently.
- Each workflow runs strictly extract, then transform, then load. A stage may start only after the preceding Glue job succeeds and its expected S3 output is verified.
- A stage-specific skill starts only the requested stage after checking prerequisites; it must not trigger the full DAG.
- Before any execution, skills ask `Where do you want to run?` and offer `dev`, `qa`, `main`, then send the selection to the Jenkins trigger job. Skills never retrieve Jenkins credentials.
- Jenkins credentials are build-time only. Airflow uses its configured AWS connection at runtime; Glue uses its execution role and Secrets Manager to connect to MySQL.

## Failure and Reporting

- On failed/errored status, timeout, or absent expected output, ask exactly `The previous job has failed/errored, do you need to continue` and wait for the user's answer.
- A yes allows retry/recovery only. It never bypasses a missing required input/output or permits claiming success without verification.
- Do not claim success from job submission alone. Report observed status, run ID, and output locations.
- Never reveal secrets or include unnecessary customer-level rows.
- If script, DAG, Terraform, or documentation values disagree, stop and report the exact mismatch.

## File Standards

- Each agent Markdown file has YAML frontmatter with `name` and `description`, followed by Purpose, Scope, Procedure, Guardrails, and Completion Criteria.
- Each skill entry point has YAML frontmatter with `name` and `description`, and spells out invocation, stage behavior, prerequisites, failure handling, and completion checks.
- Use explicit flow-prefixed names: `subscriber_details_*` or `complaint_details_*`. Avoid generic stage files that could accidentally launch the wrong pipeline.

## Folder Ownership

- `agents/subscriber_details/` and `agents/complaint_details/`: stage-specific operational roles.
- `skills/subscriber_details/` and `skills/complaint_details/`: workflow entry points plus individually callable stages.
- `src/`: reserved application source; it does not run ETL jobs.
