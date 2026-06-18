"""Upload a GitHub repo to S3 for Code Interpreter access.

This simulates what a CI/CD pipeline would do:
1. Downloads the repo from GitHub
2. Uploads it to an S3 bucket
3. The Code Interpreter (with execution role) can then pull from S3

Usage:
    python infra/setup_s3_codebase.py
    python infra/setup_s3_codebase.py --repo https://github.com/your/repo --branch main
"""

import boto3
import os
import sys
import time
import argparse
import urllib.request
import zipfile
import shutil
import tempfile

REGION = os.environ.get("AWS_REGION", "us-west-2")
ACCOUNT_ID = boto3.client("sts", region_name=REGION).get_caller_identity()["Account"]
BUCKET_NAME = f"agentcore-codebase-{ACCOUNT_ID}-{REGION}"


def create_bucket():
    """Create the S3 bucket for codebase storage."""
    s3 = boto3.client("s3", region_name=REGION)
    try:
        if REGION == "us-east-1":
            s3.create_bucket(Bucket=BUCKET_NAME)
        else:
            s3.create_bucket(
                Bucket=BUCKET_NAME,
                CreateBucketConfiguration={"LocationConstraint": REGION},
            )
        print(f"   ✓ Created bucket: {BUCKET_NAME}")
    except Exception as e:
        if "BucketAlreadyOwnedByYou" in str(e) or "BucketAlreadyExists" in str(e):
            print(f"   ✓ Bucket exists: {BUCKET_NAME}")
        else:
            raise
    return BUCKET_NAME


def download_repo(repo_url: str, branch: str = "main") -> str:
    """Download repo from GitHub to a temp directory."""
    # Use short path to avoid Windows 260-char path limit
    tmp_dir = os.path.join(os.environ.get("TEMP", "C:\\temp"), "ac_repo")
    if os.path.exists(tmp_dir):
        shutil.rmtree(tmp_dir)
    os.makedirs(tmp_dir, exist_ok=True)

    zip_url = f"{repo_url}/archive/refs/heads/{branch}.zip"
    zip_path = os.path.join(tmp_dir, "r.zip")

    print(f"   Downloading: {zip_url}")
    urllib.request.urlretrieve(zip_url, zip_path)

    extract_dir = os.path.join(tmp_dir, "e")
    with zipfile.ZipFile(zip_path, "r") as z:
        # Skip files with very long paths (Windows limit)
        for member in z.infolist():
            if len(member.filename) < 200:
                z.extract(member, extract_dir)

    # GitHub zips have a top-level dir like "reponame-branch/"
    items = os.listdir(extract_dir)
    code_dir = os.path.join(extract_dir, items[0]) if items else extract_dir
    print(f"   ✓ Downloaded to: {code_dir}")
    return code_dir


def upload_to_s3(local_dir: str, s3_prefix: str = "codebase/"):
    """Upload directory contents to S3."""
    s3 = boto3.client("s3", region_name=REGION)
    file_count = 0

    for root, dirs, files in os.walk(local_dir):
        # Skip hidden directories
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fname in files:
            if fname.startswith("."):
                continue
            local_path = os.path.join(root, fname)
            relative_path = os.path.relpath(local_path, local_dir)
            s3_key = s3_prefix + relative_path.replace("\\", "/")

            try:
                s3.upload_file(local_path, BUCKET_NAME, s3_key)
                file_count += 1
                if file_count % 100 == 0:
                    print(f"   ... uploaded {file_count} files")
            except Exception as e:
                print(f"   ⚠️  Skipped {relative_path}: {e}")

    print(f"   ✓ Uploaded {file_count} files to s3://{BUCKET_NAME}/{s3_prefix}")
    return file_count


def main():
    parser = argparse.ArgumentParser(description="Upload repo to S3 for Code Interpreter")
    parser.add_argument("--repo", default="https://github.com/aws-samples/sagemaker-genai-hosting-examples")
    parser.add_argument("--branch", default="main")
    args = parser.parse_args()

    print(f"🚀 Setting up S3 codebase storage...")
    print(f"   Repo: {args.repo}")
    print(f"   Branch: {args.branch}")
    print(f"   Region: {REGION}\n")

    # Step 1: Create bucket
    print("Step 1: Creating S3 bucket...")
    create_bucket()

    # Step 2: Download repo
    print("\nStep 2: Downloading repo from GitHub...")
    code_dir = download_repo(args.repo, args.branch)

    # Step 3: Upload to S3
    print("\nStep 3: Uploading to S3...")
    upload_to_s3(code_dir, s3_prefix="codebase/")

    # Cleanup temp files
    shutil.rmtree(os.path.dirname(code_dir), ignore_errors=True)

    print(f"\n{'='*60}")
    print(f"✅ Codebase uploaded to S3!")
    print(f"   Bucket: s3://{BUCKET_NAME}/codebase/")
    print(f"\n   Code Interpreter can now access it with:")
    print(f"   aws s3 sync s3://{BUCKET_NAME}/codebase/ /tmp/code/")
    print(f"\n   Or in the demo, run:")
    print(f"   python demo/run_demo_s3.py \"What is the project structure?\"")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
