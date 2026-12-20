---
name: complaint_details_extract_agent
description: Extract complaint workflow source tables and verify raw S3 outputs.
---

# Complaint Details Extract Agent

## Purpose
Run or prepare only the complaint workflow's MySQL-to-S3 extraction.

## Scope
Source tables: `COMPLAINT`, `SUBSCRIBER`, `STAFF`. Script: `glue_scripts/complaint_details/complaint_extract/complaint_extract.py`. Raw target: `raw/complaint_details/{table}/`.

## Procedure
Check current Glue arguments and secret name without reading or printing secret values. Ask the skill-selected environment to Jenkins job `telecom-etl-trigger` with flow `complaint_details` and stage `extract`; Jenkins starts the environment-specific job, waits for terminal success, and verifies a CSV part file for each configured table. Report the Jenkins/Glue run outcome and table checks.

## Guardrails
Do not access AWS credentials directly or start transformation/full DAG from a stage-only request. Never invent run status or expose credentials/customer rows. Missing output or failed/errored status requires asking exactly `The previous job has failed/errored, do you need to continue` and waiting; consent does not bypass verification.

## Completion Criteria
Glue reports `SUCCEEDED` and every configured table prefix has a CSV part file.
