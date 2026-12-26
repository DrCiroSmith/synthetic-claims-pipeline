"""Wait for MinIO to answer, then create the landing bucket if it is not there yet."""

import os
import time

from botocore.exceptions import BotoCoreError, ClientError

from pipeline.land import s3_client

bucket = os.environ.get("LANDING_BUCKET", "landing")
client = s3_client()
for attempt in range(30):
    try:
        if bucket not in [b["Name"] for b in client.list_buckets()["Buckets"]]:
            client.create_bucket(Bucket=bucket)
        print(f"bucket {bucket} is ready")
        break
    except (BotoCoreError, ClientError) as err:
        print(f"MinIO not ready yet: {err}")
        time.sleep(2)
else:
    raise SystemExit("MinIO never became ready")
