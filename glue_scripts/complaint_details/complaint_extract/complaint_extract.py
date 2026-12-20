import json
import logging
import sys

import boto3
from awsglue.utils import getResolvedOptions
from pyspark.sql import SparkSession


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("complaint_details_extract")


def get_secret(secret_name):
    """Read and decode the database connection secret from AWS Secrets Manager."""
    response = boto3.client("secretsmanager").get_secret_value(SecretId=secret_name)
    return json.loads(response["SecretString"])


def build_jdbc_url(secret):
    """Resolve a JDBC URL from either jdbc_url or host/database secret fields."""
    jdbc_url = secret.get("jdbc_url")
    if jdbc_url:
        return jdbc_url
    host = secret["host"].rstrip("/")
    database = secret["database"]
    return f"{host}/{database}"


def extract_table(spark, secret, jdbc_url, table_name, output_path):
    """Read one allow-listed MySQL table over JDBC and write it to S3 as CSV."""
    frame = (
        spark.read.format("jdbc")
        .option("url", jdbc_url)
        .option("user", secret["username"])
        .option("password", secret["password"])
        .option("driver", secret.get("driver", "com.mysql.cj.jdbc.Driver"))
        .option("dbtable", table_name)
        .load()
    )
    target = f"{output_path.rstrip('/')}/{table_name.lower()}"
    frame.write.mode("overwrite").format("csv").option("header", "true").save(target)
    logger.info("Extracted table %s to %s", table_name, target)


def main():
    """Validate job arguments and extract configured complaint workflow tables."""
    args = getResolvedOptions(
        sys.argv,
        ["SECRET_NAME", "TABLES", "RAW_OUTPUT_PATH", "SQL_JAR_PATH"],
    )
    tables = [table.strip().upper() for table in args["TABLES"].split(",") if table.strip()]
    allowed_tables = {"COMPLAINT", "SUBSCRIBER", "STAFF"}
    unexpected = sorted(set(tables) - allowed_tables)
    if unexpected:
        raise ValueError(f"Unsupported complaint extract tables: {unexpected}")

    spark = None
    try:
        secret = get_secret(args["SECRET_NAME"])
        spark = (
            SparkSession.builder
            .appName("telecom_complaint_details_extract")
            .getOrCreate()
        )
        jdbc_url = build_jdbc_url(secret)
        for table_name in tables:
            extract_table(spark, secret, jdbc_url, table_name, args["RAW_OUTPUT_PATH"])
    except Exception:
        logger.exception("Complaint details extraction failed")
        raise
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    main()
