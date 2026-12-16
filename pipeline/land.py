"""Upload a generated batch folder to the MinIO (S3 compatible) landing bucket."""

import argparse
import os
from pathlib import Path


def s3_client():
    import boto3  # imported here so local runs without MinIO do not need boto3

    return boto3.client(
        "s3",
        endpoint_url=os.environ.get("S3_ENDPOINT_URL", "http://localhost:9000"),
        aws_access_key_id=os.environ.get("S3_ACCESS_KEY", "minioadmin"),
        aws_secret_access_key=os.environ.get("S3_SECRET_KEY", "minioadmin"),
    )


def upload_batch(local_dir, bucket, batch_id, client=None):
    client = client or s3_client()
    keys = []
    for path in sorted(Path(local_dir, batch_id).glob("*.csv")):
        key = f"claims/{batch_id}/{path.name}"
        client.upload_file(str(path), bucket, key)
        keys.append(key)
    if not keys:
        raise FileNotFoundError(f"no CSV files in {Path(local_dir, batch_id)}")
    return keys


def download_batch(bucket, batch_id, local_dir, client=None):
    client = client or s3_client()
    target = Path(local_dir, batch_id)
    target.mkdir(parents=True, exist_ok=True)
    resp = client.list_objects_v2(Bucket=bucket, Prefix=f"claims/{batch_id}/")
    keys = [obj["Key"] for obj in resp.get("Contents", [])]
    for key in keys:
        client.download_file(bucket, key, str(target / Path(key).name))
    if not keys:
        raise FileNotFoundError(f"nothing under s3://{bucket}/claims/{batch_id}/")
    return target


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--src", default="data/landing")
    p.add_argument("--bucket", default=os.environ.get("LANDING_BUCKET", "landing"))
    p.add_argument("--batch-id", required=True)
    args = p.parse_args(argv)
    for key in upload_batch(args.src, args.bucket, args.batch_id):
        print(f"uploaded s3://{args.bucket}/{key}")


if __name__ == "__main__":
    main()
