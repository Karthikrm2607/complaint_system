import logging
import sys

from awsglue.utils import getResolvedOptions
from pyspark.sql import SparkSession
from pyspark.sql.functions import col, desc, lit, row_number, to_timestamp, when
from pyspark.sql.window import Window


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("complaint_details_transform")


def read_csv(spark, base_path, name):
    """Read a headered CSV dataset whose files begin with the requested name."""
    path = f"{base_path.rstrip('/')}/{name}*"
    return (
        spark.read.format("csv")
        .option("header", "true")
        .option("inferSchema", "true")
        .load(path)
    )


def lowercase_columns(frame):
    """Return a DataFrame with normalized lowercase column names."""
    for column_name in frame.columns:
        frame = frame.withColumnRenamed(column_name, column_name.lower())
    return frame


def latest_by_id(frame, id_column, update_column, tie_columns=()):
    """Keep one deterministic latest row for each business identifier."""
    frame = frame.withColumn(
        "_normalized_update_date",
        when(
            col(update_column).isNull(),
            to_timestamp(lit("1970-01-01 00:00:00"), "yyyy-MM-dd HH:mm:ss"),
        ).otherwise(col(update_column)),
    )
    ordering = [desc("_normalized_update_date")] + [
        col(name).asc_nulls_last() for name in tie_columns
    ]
    return (
        frame.withColumn(
            "_row_number",
            row_number().over(Window.partitionBy(id_column).orderBy(*ordering)),
        )
        .filter(col("_row_number") == 1)
        .drop("_row_number", "_normalized_update_date")
    )


def historical_subscribers(spark, raw_path):
    """Select subscriber lookup attributes from the historical raw extract."""
    return lowercase_columns(read_csv(spark, raw_path, "subscriber")).selectExpr(
        "subscriber_id", "subscriber_name", "subscriber_sys_upd_date as reference_update_date"
    )


def delta_subscribers(spark, delta_path):
    """Map delta subscriber columns to the normalized lookup schema."""
    return lowercase_columns(read_csv(spark, delta_path, "subscriber")).selectExpr(
        "sid as subscriber_id", "name as subscriber_name", "sys_upd_date as reference_update_date"
    )


def historical_staff(spark, raw_path):
    """Select staff lookup attributes from the historical raw extract."""
    return lowercase_columns(read_csv(spark, raw_path, "staff")).selectExpr(
        "staff_id", "staff_name", "staff_sys_upd_date as reference_update_date"
    )


def delta_staff(spark, delta_path):
    """Map delta staff columns to the normalized lookup schema."""
    return lowercase_columns(read_csv(spark, delta_path, "staff")).selectExpr(
        "staff_id", "name as staff_name", "sys_upd_date as reference_update_date"
    )


def historical_complaints(spark, raw_path):
    """Select complaint attributes from the historical raw extract."""
    return lowercase_columns(read_csv(spark, raw_path, "complaint")).selectExpr(
        "complaint_id", "subscriber_id", "complaint_regarding", "complaint_description",
        "complaint_status", "staff_id", "complaint_sys_cre_date", "complaint_sys_upd_date",
    )


def delta_complaints(spark, delta_path):
    """Map delta complaint columns to the normalized complaint schema."""
    return lowercase_columns(read_csv(spark, delta_path, "complaint")).selectExpr(
        "cmp_id as complaint_id", "sid as subscriber_id", "regarding as complaint_regarding",
        "descr as complaint_description", "status as complaint_status", "staff_id",
        "sys_cre_date as complaint_sys_cre_date", "sys_upd_date as complaint_sys_upd_date",
    )


def latest_reference(historical, delta, id_column, update_column="reference_update_date"):
    """Union historical and delta reference rows and retain the latest per ID."""
    combined = historical.unionByName(delta)
    return latest_by_id(combined, id_column, update_column)


def main():
    """Build the latest complaint dataset and write it to the transformed S3 path."""
    args = getResolvedOptions(
        sys.argv,
        ["RAW_INPUT_PATH", "DELTA_INPUT_PATH", "TRANSFORMED_OUTPUT_PATH"],
    )
    spark = SparkSession.builder.appName("telecom_complaint_details_transform").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")

    try:
        complaints = historical_complaints(spark, args["RAW_INPUT_PATH"]).unionByName(
            delta_complaints(spark, args["DELTA_INPUT_PATH"])
        )
        complaint_count = complaints.count()
        unique_complaints = latest_by_id(
            complaints,
            "complaint_id",
            "complaint_sys_upd_date",
            tie_columns=(
                "complaint_sys_cre_date", "complaint_status", "complaint_regarding",
                "complaint_description", "subscriber_id", "staff_id",
            ),
        )
        unique_count = unique_complaints.count()
        if complaint_count != unique_count:
            logger.warning(
                "Resolved %s duplicate complaint rows by latest update date and "
                "stable tie-break fields",
                complaint_count - unique_count,
            )

        subscribers = latest_reference(
            historical_subscribers(spark, args["RAW_INPUT_PATH"]),
            delta_subscribers(spark, args["DELTA_INPUT_PATH"]),
            "subscriber_id",
        )
        staff = latest_reference(
            historical_staff(spark, args["RAW_INPUT_PATH"]),
            delta_staff(spark, args["DELTA_INPUT_PATH"]),
            "staff_id",
        )

        details = (
            unique_complaints.alias("c")
            .join(
                subscribers.alias("s"),
                col("c.subscriber_id") == col("s.subscriber_id"),
                "left",
            )
            .join(
                staff.alias("st"), col("c.staff_id") == col("st.staff_id"), "left"
            )
            .selectExpr(
                "c.complaint_id", "c.subscriber_id", "s.subscriber_name", "c.complaint_regarding",
                "c.complaint_description", "c.complaint_status", "c.staff_id", "st.staff_name",
                "c.complaint_sys_cre_date as created_date",
                "c.complaint_sys_upd_date as update_date",
            )
        )

        output = f"{args['TRANSFORMED_OUTPUT_PATH'].rstrip('/')}/complaint_details"
        details.write.mode("overwrite").format("csv").option("header", "true").save(output)
        logger.info("Wrote %s unique complaint details to %s", unique_count, output)
    except Exception:
        logger.exception("Complaint details transformation failed")
        raise
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
