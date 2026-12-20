# import sys
# import json
# import boto3

# from pyspark.sql import SparkSession
# from awsglue.utils import getResolvedOptions


# def get_secret(secret_name):

#     try:
#         client = boto3.client("secretsmanager")

#         response = client.get_secret_value(
#             SecretId=secret_name
#         )

#         secret = json.loads(response["SecretString"])

#         return secret

#     except Exception as e:
#         raise Exception(f"Error retrieving secret: {str(e)}")


# def get_spark_session(sql_jar_path):

#     try:

#         spark = SparkSession.builder \
#             .appName("sql_to_raw_s3") \
#             .config("spark.jars", sql_jar_path) \
#             .getOrCreate()

#         return spark

#     except Exception as e:
#         raise Exception(f"Spark session creation failed: {str(e)}")


# def read_raw_table_from_sql(spark, sql_url, sql_user, sql_password, sql_driver, sql_table_name):

#     try:

#         df = spark.read.format("jdbc") \
#             .option("url", sql_url) \
#             .option("user", sql_user) \
#             .option("password", sql_password) \
#             .option("driver", sql_driver) \
#             .option("dbtable", sql_table_name) \
#             .load()

#         return df

#     except Exception as e:
#         raise Exception(f"Error reading table {sql_table_name}: {str(e)}")


# def write_raw_csv(df, path, file_name):

#     try:

#         df.write.format("csv") \
#             .mode("overwrite") \
#             .option("header", "true") \
#             .save(f"{path}/{file_name}")

#         print(f"Raw data written successfully : {file_name}")

#     except Exception as e:
#         raise Exception(f"Error writing table {file_name}: {str(e)}")


# def main():

#     try:

#         args = getResolvedOptions(sys.argv,
#                                   ["SECRET_NAME",
#                                    "TABLES",
#                                    "WRITE_PATH",
#                                    "SQL_JAR_PATH"])

#         secret_name = args["SECRET_NAME"]
#         tables = args["TABLES"].split(",")
#         write_path = args["WRITE_PATH"]
#         sql_jar_path = args["SQL_JAR_PATH"]

#         secret = get_secret(secret_name)

#         host = secret["host"]
#         user = secret["username"]
#         password = secret["password"]
#         database = secret["database"]
#         driver = secret["driver"]

#         jdbc_url = f"{host}/{database}"

#         spark = get_spark_session(sql_jar_path)

#         for table_name in tables:

#             table_name = table_name.lower()

#             print(f"Processing table : {table_name}")

#             df = read_raw_table_from_sql(
#                 spark,
#                 jdbc_url,
#                 user,
#                 password,
#                 driver,
#                 table_name
#             )

#             write_raw_csv(df, write_path, table_name)

#         spark.stop()

#     except Exception as e:

#         print(f"Job Failed : {str(e)}")
#         raise


# if __name__ == "__main__":
#     main()
###############################################
import sys
import json
import boto3
import logging

from pyspark.sql import SparkSession
from awsglue.utils import getResolvedOptions

args = getResolvedOptions(
                        sys.argv,
                            [
                            "SECRET_NAME",
                            "TABLES",
                            "RAW_OUTPUT_PATH",
                            "SQL_JAR_PATH"
                            ]
)

secret_name = args["SECRET_NAME"]
tables = args["TABLES"].split(",")
write_path = args["RAW_OUTPUT_PATH"]
sql_jar_path = args["SQL_JAR_PATH"]

# -----------------------------
# Logger Configuration
# -----------------------------
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
formatter = logging.Formatter(
    "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
handler.setFormatter(formatter)

if not logger.handlers:
    logger.addHandler(handler)


# -----------------------------
# Get Secret from SecretsManager
# -----------------------------
def get_secret(secret_name):
    """Retrieve the environment's MySQL connection values from Secrets Manager."""

    try:
        logger.info(f"Fetching secret: {secret_name}")

        client = boto3.client("secretsmanager")

        response = client.get_secret_value(
            SecretId=secret_name
        )

        secret = json.loads(response["SecretString"])

        logger.info("Secret retrieved successfully")

        return secret

    except Exception as e:
        logger.error(f"Error retrieving secret: {str(e)}", exc_info=True)
        raise


# -----------------------------
# Create Spark Session
# -----------------------------
def get_spark_session():
    """Create and return the Spark session used for JDBC extraction."""

    try:
        logger.info("Creating Spark session")

        spark = (
            SparkSession.builder
            .appName("sql_to_raw_s3")
            .getOrCreate()
        )

        logger.info("Spark session created successfully")

        return spark

    except Exception as e:
        logger.error("Spark session creation failed", exc_info=True)
        raise


# -----------------------------
# Read Table from SQL
# -----------------------------
def read_raw_table_from_sql(
    spark,
    sql_url,
    sql_user,
    sql_password,
    sql_driver,
    sql_table_name
):
    """Read one source table from MySQL through the configured JDBC driver."""

    try:

        logger.info(f"Reading table from SQL: {sql_table_name}")

        df = (
            spark.read.format("jdbc")
            .option("url", sql_url)
            .option("user", sql_user)
            .option("password", sql_password)
            .option("driver", sql_driver)
            .option("dbtable", sql_table_name)
            .load()
        )

        logger.info(f"Successfully read table: {sql_table_name}")

        return df

    except Exception as e:
        logger.error(f"Error reading table {sql_table_name}", exc_info=True)
        raise


# -----------------------------
# Write Data to S3 as CSV
# -----------------------------
def write_raw_csv(df, path, file_name):
    """Write a DataFrame as a headered CSV dataset to the requested S3 path."""

    try:

        logger.info(f"Writing data to S3: {file_name}")

        (
            df.write.format("csv")
            .mode("overwrite")
            .option("header", "true")
            .save(f"{path}/{file_name}")
        )

        logger.info(f"Raw data written successfully: {file_name}")

    except Exception as e:
        logger.error(f"Error writing table {file_name}", exc_info=True)
        raise


# -----------------------------
# Main Job
# -----------------------------
def main():
    """Extract each configured table and always close the Spark session."""
    spark = None

    try:

        logger.info("Starting Glue Job")
        logger.info(f"Tables to process: {tables}")

        # Get DB Credentials
        secret = get_secret(secret_name)
        jdbc_url = secret.get("jdbc_url")
        host = secret.get("host", "").rstrip("/")
        user = secret["username"]
        password = secret["password"]
        database = secret["database"]
        driver = secret.get("driver", "com.mysql.cj.jdbc.Driver")

        jdbc_url = jdbc_url or f"{host}/{database}"

        # Create Spark
        spark = get_spark_session()

        # Process tables
        for table_name in tables:

            table_name = table_name.lower()

            logger.info(f"Processing table: {table_name}")

            df = read_raw_table_from_sql(
                spark,
                jdbc_url,
                user,
                password,
                driver,
                table_name
            )

            write_raw_csv(
                df,
                write_path,
                table_name
            )

            logger.info(f"Completed table: {table_name}")

        logger.info("Glue Job completed successfully")

    except Exception as e:

        logger.error("Glue Job Failed", exc_info=True)
        raise
    finally:
        if spark is not None:
            spark.stop()


# -----------------------------
# Entry Point
# -----------------------------
if __name__ == "__main__":
    main()
