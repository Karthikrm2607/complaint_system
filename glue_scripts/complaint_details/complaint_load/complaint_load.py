import logging
import sys

import boto3
from awsglue.utils import getResolvedOptions


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("complaint_details_load")


def split_s3_uri(uri):
    """Validate an S3 URI and return its bucket and normalized object prefix."""
    if not uri.startswith("s3://"):
        raise ValueError(f"Expected an s3:// URI, received {uri}")
    bucket, _, prefix = uri[5:].partition("/")
    return bucket, prefix.strip("/")


def copy_prefix(source_uri, target_uri):
    """Copy every object below a source prefix to its matching target prefix."""
    source_bucket, source_prefix = split_s3_uri(source_uri)
    target_bucket, target_prefix = split_s3_uri(target_uri)
    source_prefix = source_prefix.rstrip("/") + "/"
    s3 = boto3.client("s3")
    paginator = s3.get_paginator("list_objects_v2")
    copied = 0

    for page in paginator.paginate(Bucket=source_bucket, Prefix=source_prefix):
        for item in page.get("Contents", []):
            source_key = item["Key"]
            relative_key = source_key[len(source_prefix):]
            if not relative_key:
                continue
            target_key = f"{target_prefix}/{relative_key}" if target_prefix else relative_key
            s3.copy_object(
                Bucket=target_bucket,
                Key=target_key,
                CopySource={"Bucket": source_bucket, "Key": source_key},
            )
            copied += 1

    if copied == 0:
        raise RuntimeError(f"No complaint details objects found under {source_uri}")
    logger.info("Copied %s complaint detail objects from %s to %s", copied, source_uri, target_uri)


def main():
    """Publish complaint transform objects under the final S3 prefix."""
    try:
        args = getResolvedOptions(sys.argv, ["TRANSFORMED_INPUT_PATH", "FINAL_OUTPUT_PATH"])
        copy_prefix(
            f"{args['TRANSFORMED_INPUT_PATH'].rstrip('/')}/complaint_details",
            f"{args['FINAL_OUTPUT_PATH'].rstrip('/')}/complaint_details",
        )
    except Exception:
        logger.exception("Complaint details load failed")
        raise


if __name__ == "__main__":
    main()
