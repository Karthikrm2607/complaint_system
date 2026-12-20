# Telecom ETL Agent Instructions

This folder contains agent roles and skill instructions. It does not execute AWS jobs by itself. The project has two independent Airflow DAGs, each with its own extract, transform, and load Glue jobs.

## Workflow Entry Points

| Skill | Airflow DAG | Purpose |
| --- | --- | --- |
| `/subscriber_details` | `telecom_subscriber_details_etl` | Build and publish subscriber details |
| `/complaint_details` | `telecom_complaint_details_etl` | Build and publish complaint details |

Append `extract`, `transform`, or `load` to either skill to request that stage only. A stage-only invocation must never trigger the full DAG. Full workflow invocations run the selected DAG only; subscriber and complaint workflows are not run together.

## Repository Layout

```text
agentic_ai/
|-- AGENTS.md
|-- README.md
|-- agents/
|   |-- subscriber_details/
|   |   |-- extract_agent.md
|   |   |-- transform_agent.md
|   |   `-- load_agent.md
|   `-- complaint_details/
|       |-- extract_agent.md
|       |-- transform_agent.md
|       `-- load_agent.md
|-- skills/
|   |-- subscriber_details/
|   |   |-- SKILL.md
|   |   |-- extract/SKILL.md
|   |   |-- transform/SKILL.md
|   |   `-- load/SKILL.md
|   `-- complaint_details/
|       |-- SKILL.md
|       |-- extract/SKILL.md
|       |-- transform/SKILL.md
|       `-- load/SKILL.md
`-- src/                         # Reserved application source
```

## Pipeline Map

| Flow | Extract tables | Transformed output | Final output |
| --- | --- | --- | --- |
| Subscriber details | `COUNTRY`, `CITY`, `ADDRESS`, `STAFF`, `POSTPAID_PLAN`, `PREPAID_PLAN`, `COMPLAINT`, `SUBSCRIBER` | `transformed/subscriber_details/` | `final/subscriber_details/` |
| Complaint details | `COMPLAINT`, `SUBSCRIBER`, `STAFF` | `transformed/complaint_details/` | `final/complaint_details/` |

Both flows use the environment's configured MySQL source and shared `delta/` input prefix. Their raw inputs are isolated at `raw/subscriber_details/` and `raw/complaint_details/`. The deployed `airflow_args.json` is supplied by the selected Jenkins environment config; do not assume dev, qa, or main values from this repository.

## Stage Gates

Each DAG runs extract, transform, and load in series. After each Glue job, Airflow waits for the Glue run to finish and checks for expected S3 CSV part files before allowing the next stage. On failure, timeout, or missing output, stop and ask exactly `The previous job has failed/errored, do you need to continue`. A yes permits retry or recovery; it does not bypass a required output check.

Never claim a run succeeded based on submission alone. Report observed Glue status, run ID, and output checks. Do not expose secrets or customer-level records.

## Environment Selection

Before any skill starts a run, ask **“Where do you want to run?”** and offer `dev`, `qa`, and `main`. Submit the selected environment, flow, and stage to Jenkins job `telecom-etl-trigger`. Skills do not read Jenkins credentials. If the hosting agent has no Jenkins trigger integration, report that limitation and do not claim a run started.

Complaint details is scheduled for 06:00 UTC; subscriber details is scheduled for 08:00 UTC. A full manual request triggers the selected DAG through Jenkins. Stage-only requests trigger only the selected environment's Glue stage through Jenkins.

## Runtime References

- DAG definitions: `../orchestration_airflow/subscriber_details_dag.py` and `../orchestration_airflow/complaint_details_dag.py`
- Glue jobs: `../glue_scripts/subscriber_details/` and `../glue_scripts/complaint_details/`
- AWS resource definitions: `../devops/terraform/`
- Artifact publishing and deployment: `../devops/jenkins/Jenkinsfile`
- Agent-requested ETL trigger: `../devops/jenkins/jenkins_checks/TriggerJenkinsfile`
- Deployment and credential setup: `../devops/DEPLOYMENT.md`

The source code and deployed configuration are authoritative if this guide and runtime files disagree. Report mismatches instead of silently choosing one.
