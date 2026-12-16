"""Small R2 access for the cloud job: S3 keys first, wrangler (CLOUDFLARE_API_TOKEN) if they cannot reach the bucket."""
import os, shutil, subprocess

BUCKET = "label-reader-data"
WRANGLER = [shutil.which("wrangler")] if shutil.which("wrangler") else [shutil.which("npx") or "npx", "--yes", "wrangler@4"]


class R2:
    def __init__(self):
        self.s3 = None
        acct, kid = os.environ.get("R2_ACCOUNT_ID"), os.environ.get("R2_ACCESS_KEY_ID")
        secret = os.environ.get("R2_SECRET_ACCESS_KEY")
        if acct and kid and secret:
            try:
                import boto3
                s3 = boto3.client("s3", endpoint_url=f"https://{acct}.r2.cloudflarestorage.com", aws_access_key_id=kid,
                                  aws_secret_access_key=secret, region_name="auto")
                s3.head_object(Bucket=BUCKET, Key="manifest.json")
                self.s3 = s3
            except Exception as e:  # the message may carry the account address: keep only the type
                print("S3 keys cannot use the bucket (%s); trying wrangler" % type(e).__name__, flush=True)
        self.how = "S3 keys" if self.s3 else "wrangler token"

    def _wrangler(self, *args):
        for _ in range(4):
            p = subprocess.run([*WRANGLER, "r2", "object", *args, "--remote"], capture_output=True, text=True, errors="replace")
            if not p.returncode:
                return
        raise RuntimeError("wrangler r2 %s failed" % args[0])

    def get(self, key, path):
        if self.s3:
            self.s3.download_file(BUCKET, key, str(path))
        else:
            self._wrangler("get", f"{BUCKET}/{key}", "--file", str(path))

    def put(self, path, key, content_type="application/octet-stream"):
        if self.s3:
            self.s3.upload_file(str(path), BUCKET, key, ExtraArgs={"ContentType": content_type})
        else:
            self._wrangler("put", f"{BUCKET}/{key}", "--file", str(path), "--content-type", content_type)

    def delete(self, key):
        if self.s3:
            self.s3.delete_object(Bucket=BUCKET, Key=key)
        else:
            self._wrangler("delete", f"{BUCKET}/{key}")

    def usage(self):
        """(objects, bytes) in the bucket, or None without S3 keys."""
        if not self.s3:
            return None
        n = size = 0
        for page in self.s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET):
            for o in page.get("Contents", []):
                n, size = n + 1, size + o["Size"]
        return n, size
