from __future__ import annotations

import json
from pathlib import Path

import pendulum
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.providers.amazon.aws.operators.glue import GlueJobOperator
from airflow.providers.amazon.aws.sensors.glue import GlueJobSensor
from airflow.providers.amazon.aws.sensors.s3 import S3KeySensor


# Load environment-specific values deployed by Jenkins; credentials remain in AWS services.
CONFIG = json.loads(Path(__file__).with_name("airflow_args.json").read_text(encoding="utf-8"))
WORKFLOW = CONFIG["WORKFLOWS"]["subscriber_details"]
AWS_REGION = CONFIG["AWS_REGION"]
DATA_BUCKET = CONFIG["DATA_BUCKET"]
ARTIFACT_BUCKET = CONFIG["ARTIFACT_BUCKET"]
JOB_PREFIX = f"{CONFIG['PROJECT_NAME']}-{CONFIG['ENVIRONMENT']}-{WORKFLOW['JOB_SUFFIX']}"
AWS_CONN_ID = CONFIG["AIRFLOW_AWS_CONN_ID"]
SECRET_NAME = CONFIG["SECRET_NAME"]
JDBC_JAR_KEY = CONFIG["JDBC_JAR_KEY"]
DELTA_PREFIX = CONFIG["DELTA_PREFIX"]
TRANSFORMED_PREFIX = CONFIG["TRANSFORMED_PREFIX"]
FINAL_PREFIX = CONFIG["FINAL_PREFIX"]
RAW_PREFIX = WORKFLOW["RAW_PREFIX"]
OUTPUT_NAME = WORKFLOW["OUTPUT_NAME"]
TABLES = tuple(WORKFLOW["TABLES"])
# Define the subscriber schedule and its workflow-specific tags.
with DAG(
    dag_id="telecom_subscriber_details_etl",
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    schedule="0 8 * * *",
    catchup=False,
    tags=["telecom", "subscriber", "glue", "etl"],
) as dag:
    # Start marker makes the first visible task explicit in the Airflow graph.
    start = BashOperator(
        task_id="start_subscriber_details_etl",
        bash_command="echo 'Subscriber details ETL started'",
    )

    # Extract source tables; wait for both Glue success and raw S3 files.
    extract = GlueJobOperator(
        task_id="extract_subscriber_source_tables",
        job_name=f"{JOB_PREFIX}-extract",
        region_name=AWS_REGION,
        aws_conn_id=AWS_CONN_ID,
        wait_for_completion=False,
        script_args={
            "--SECRET_NAME": SECRET_NAME,
            "--TABLES": ",".join(TABLES),
            "--RAW_OUTPUT_PATH": f"s3://{DATA_BUCKET}/{RAW_PREFIX}",
            "--SQL_JAR_PATH": f"s3://{ARTIFACT_BUCKET}/{JDBC_JAR_KEY}",
        },
    )
    wait_for_extract = GlueJobSensor(
        task_id="wait_for_subscriber_extract",
        job_name=f"{JOB_PREFIX}-extract",
        aws_conn_id=AWS_CONN_ID,
        run_id=extract.output,
        poke_interval=60,
        timeout=3600,
    )
    verify_raw = S3KeySensor(
        task_id="verify_subscriber_raw_tables",
        bucket_key=[
            f"s3://{DATA_BUCKET}/{RAW_PREFIX}/{table.lower()}/part-*.csv"
            for table in TABLES
        ],
        wildcard_match=True,
        poke_interval=30,
        timeout=1800,
    )

    # Transform history/delta subscriber data and wait for the flattened output.
    transform = GlueJobOperator(
        task_id="transform_subscriber_details",
        job_name=f"{JOB_PREFIX}-transform",
        region_name=AWS_REGION,
        aws_conn_id=AWS_CONN_ID,
        wait_for_completion=False,
        script_args={
            "--RAW_INPUT_PATH": f"s3://{DATA_BUCKET}/{RAW_PREFIX}",
            "--DELTA_INPUT_PATH": f"s3://{DATA_BUCKET}/{DELTA_PREFIX}",
            "--TRANSFORMED_OUTPUT_PATH": f"s3://{DATA_BUCKET}/{TRANSFORMED_PREFIX}",
        },
    )
    wait_for_transform = GlueJobSensor(
        task_id="wait_for_subscriber_transform",
        job_name=f"{JOB_PREFIX}-transform",
        aws_conn_id=AWS_CONN_ID,
        run_id=transform.output,
        poke_interval=60,
        timeout=3600,
    )
    verify_transformed = S3KeySensor(
        task_id="verify_subscriber_details_output",
        bucket_key=f"s3://{DATA_BUCKET}/{TRANSFORMED_PREFIX}/{OUTPUT_NAME}/part-*.csv",
        wildcard_match=True,
        poke_interval=30,
        timeout=1800,
    )

    # Publish verified transformed objects and check that final files exist.
    load = GlueJobOperator(
        task_id="publish_subscriber_details",
        job_name=f"{JOB_PREFIX}-load",
        region_name=AWS_REGION,
        aws_conn_id=AWS_CONN_ID,
        wait_for_completion=False,
        script_args={
            "--TRANSFORMED_INPUT_PATH": f"s3://{DATA_BUCKET}/{TRANSFORMED_PREFIX}",
            "--FINAL_OUTPUT_PATH": f"s3://{DATA_BUCKET}/{FINAL_PREFIX}",
        },
    )
    wait_for_load = GlueJobSensor(
        task_id="wait_for_subscriber_load",
        job_name=f"{JOB_PREFIX}-load",
        aws_conn_id=AWS_CONN_ID,
        run_id=load.output,
        poke_interval=60,
        timeout=3600,
    )
    verify_final = S3KeySensor(
        task_id="verify_final_subscriber_details",
        bucket_key=f"s3://{DATA_BUCKET}/{FINAL_PREFIX}/{OUTPUT_NAME}/part-*.csv",
        wildcard_match=True,
        poke_interval=30,
        timeout=1800,
    )
    # Completion marker is reached only after all Glue and S3 checks pass.
    finish = BashOperator(
        task_id="finish_subscriber_details_etl",
        bash_command="echo 'Subscriber details ETL completed successfully'",
    )

    (
        start
        >> extract
        >> wait_for_extract
        >> verify_raw
        >> transform
        >> wait_for_transform
        >> verify_transformed
        >> load
        >> wait_for_load
        >> verify_final
        >> finish
    )
