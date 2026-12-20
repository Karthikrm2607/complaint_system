import logging
import sys

from pyspark.sql import SparkSession
from pyspark.sql.functions import col, desc, lit, row_number, to_timestamp, when
from pyspark.sql.window import Window
from awsglue.utils import getResolvedOptions


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("subscriber_details_transform")

TABLES = ("country", "city", "address", "postpaid_plan", "prepaid_plan", "subscriber")


def read_csv(spark, base_path, table_name):
    """Read a headered CSV dataset whose files begin with the table name."""
    path = f"{base_path.rstrip('/')}/{table_name}*"
    return (
        spark.read.format("csv")
        .option("header", "true")
        .option("inferSchema", "true")
        .load(path)
    )


def lowercase_columns(df):
    """Return a DataFrame with normalized lowercase column names."""
    for name in df.columns:
        df = df.withColumnRenamed(name, name.lower())
    return df


def build_details(subscriber, address, city, country, prepaid, postpaid, delta=False):
    """Join subscriber records to location and plan lookups using source keys."""
    if delta:
        subscriber = subscriber.selectExpr(
            "sid as subscriber_id", "name as subscriber_name", "mob as subscriber_mob",
            "email as subscriber_email", "add_id as subscriber_address_id",
            "sys_cre_date as subscriber_sys_cre_date", "sys_upd_date as subscriber_sys_upd_date",
            "active_flag as subscriber_active_flag",
            "prepaid_plan_id as subscriber_prepaid_plan_id",
            "postpaid_plan_id as subscriber_postpaid_plan_id",
        )

    result = (
        subscriber.alias("sb")
        .join(address.alias("ad"), col("sb.subscriber_address_id") == col("ad.add_id"), "left")
        .join(city.alias("ct"), col("ad.ct_id") == col("ct.city_id"), "left")
        .join(country.alias("cn"), col("ct.country_id") == col("cn.country_id"), "left")
        .join(
            prepaid.alias("pp"),
            col("sb.subscriber_prepaid_plan_id") == col("pp.prepaid_plan_id"),
            "left",
        )
        .join(
            postpaid.alias("po"),
            col("sb.subscriber_postpaid_plan_id") == col("po.postpaid_plan_id"),
            "left",
        )
        .selectExpr(
            "subscriber_id", "subscriber_name", "subscriber_mob as phone_number",
            "subscriber_email", "street as address", "city_name as city", "country_name as country",
            "subscriber_sys_cre_date as created_date",
            "subscriber_sys_upd_date as update_date",
            "subscriber_active_flag as active_flag",
            "prepaid_plan_description",
            "prepaid_plan_amount",
            "postpaid_plan_description", "postpaid_plan_amount",
        )
    )
    return result


def main():
    """Combine history and delta rows, keep the latest subscriber, and write CSV."""
    args = getResolvedOptions(
        sys.argv,
        ["RAW_INPUT_PATH", "DELTA_INPUT_PATH", "TRANSFORMED_OUTPUT_PATH"],
    )
    spark = SparkSession.builder.appName("telecom_subscriber_transform").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")

    try:
        historical = {
            name: lowercase_columns(read_csv(spark, args["RAW_INPUT_PATH"], name))
            for name in TABLES
        }
        delta_subscriber = lowercase_columns(
            read_csv(spark, args["DELTA_INPUT_PATH"], "subscriber")
        )
        delta_address = lowercase_columns(read_csv(spark, args["DELTA_INPUT_PATH"], "address"))

        historical_details = build_details(
            historical["subscriber"], historical["address"], historical["city"],
            historical["country"], historical["prepaid_plan"], historical["postpaid_plan"],
        )
        delta_details = build_details(
            delta_subscriber, delta_address, historical["city"], historical["country"],
            historical["prepaid_plan"], historical["postpaid_plan"], delta=True,
        )

        combined = historical_details.unionByName(delta_details).withColumn(
            "update_date_normalized",
            when(
                col("update_date").isNull(),
                to_timestamp(lit("1970-01-01 00:00:00"), "yyyy-MM-dd HH:mm:ss"),
            ).otherwise(col("update_date")),
        ).drop("update_date").withColumnRenamed("update_date_normalized", "update_date")

        latest = (
            combined.withColumn(
                "row_number",
                row_number().over(Window.partitionBy("subscriber_id").orderBy(desc("update_date"))),
            )
            .filter(col("row_number") == 1)
            .drop("row_number")
        )
        output = f"{args['TRANSFORMED_OUTPUT_PATH'].rstrip('/')}/subscriber_details"
        latest.write.mode("overwrite").format("csv").option("header", "true").save(output)
        logger.info("Wrote latest subscriber details to %s", output)
    except Exception:
        logger.exception("Subscriber transform failed")
        raise
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
