"""Create a Code Interpreter with S3 access via execution role.

This creates:
1. IAM execution role with S3 read access to the codebase bucket
2. Code Interpreter with PUBLIC network + execution role

Usage:
    python infra/setup_code_interpreter_s3.py
"""

import boto3
import json
import time
import os

REGION = os.environ.get("AWS_REGION", "us-west-2")
ACCOUNT_ID = boto3.client("sts", region_name=REGION).get_caller_identity()["Account"]
BUCKET_NAME = f"agentcore-codebase-{ACCOUNT_ID}-{REGION}"
ROLE_NAME = "AgentCoreCodeInterpreterS3Role"


def create_execution_role():
    """Create IAM role for Code Interpreter with S3 access."""
    iam = boto3.client("iam")

    trust_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"Service": "bedrock-agentcore.amazonaws.com"},
                "Action": "sts:AssumeRole",
                "Condition": {
                    "StringEquals": {"aws:SourceAccount": ACCOUNT_ID}
                },
            }
        ],
    }

    try:
        role = iam.create_role(
            RoleName=ROLE_NAME,
            AssumeRolePolicyDocument=json.dumps(trust_policy),
            Description="Execution role for Code Interpreter with S3 codebase access",
        )
        role_arn = role["Role"]["Arn"]
        print(f"   ✓ Created role: {role_arn}")
    except iam.exceptions.EntityAlreadyExistsException:
        role_arn = f"arn:aws:iam::{ACCOUNT_ID}:role/{ROLE_NAME}"
        print(f"   ✓ Role exists: {role_arn}")

    # Attach S3 read policy for the codebase bucket
    s3_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": [
                    "s3:GetObject",
                    "s3:ListBucket",
                ],
                "Resource": [
                    f"arn:aws:s3:::{BUCKET_NAME}",
                    f"arn:aws:s3:::{BUCKET_NAME}/*",
                ],
            }
        ],
    }
    iam.put_role_policy(
        RoleName=ROLE_NAME,
        PolicyName="S3CodebaseReadAccess",
        PolicyDocument=json.dumps(s3_policy),
    )
    print(f"   ✓ S3 policy attached (bucket: {BUCKET_NAME})")

    return role_arn


def create_code_interpreter(role_arn: str):
    """Create Code Interpreter with execution role."""
    client = boto3.client("bedrock-agentcore-control", region_name=REGION)

    print(f"\n   Creating Code Interpreter with S3 execution role...")
    response = client.create_code_interpreter(
        name=f"codebaseS3Demo{int(time.time())}",
        description="Code Interpreter with S3 access for codebase analysis",
        executionRoleArn=role_arn,
        networkConfiguration={"networkMode": "PUBLIC"},
    )
    ci_id = response["codeInterpreterId"]
    print(f"   Created: {ci_id}")

    # Wait for READY
    print("   Waiting for READY...", end="", flush=True)
    for _ in range(60):
        status = client.get_code_interpreter(codeInterpreterId=ci_id)["status"]
        if status == "READY":
            print(" ✓")
            break
        print(".", end="", flush=True)
        time.sleep(2)
    else:
        print(f" (status: {status})")

    return ci_id


def main():
    print(f"🔧 Setting up Code Interpreter with S3 access...")
    print(f"   Region: {REGION}")
    print(f"   S3 bucket: {BUCKET_NAME}\n")

    # Step 1: Create role
    print("Step 1: Creating execution role with S3 permissions...")
    role_arn = create_execution_role()
    print("   ⏳ Waiting 10s for IAM propagation...")
    time.sleep(10)

    # Step 2: Create Code Interpreter
    print("\nStep 2: Creating Code Interpreter...")
    ci_id = create_code_interpreter(role_arn)

    # Save config
    config = {
        "code_interpreter_id": ci_id,
        "region": REGION,
        "execution_role": role_arn,
        "s3_bucket": BUCKET_NAME,
        "network_mode": "PUBLIC",
    }
    config_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "code_interpreter_config.json"
    )
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\n{'='*60}")
    print(f"✅ Code Interpreter with S3 access ready!")
    print(f"   ID: {ci_id}")
    print(f"   Role: {role_arn}")
    print(f"   Bucket: {BUCKET_NAME}")
    print(f"\n   Test with:")
    print(f"   python demo/run_demo_s3.py \"What is the project structure?\"")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
