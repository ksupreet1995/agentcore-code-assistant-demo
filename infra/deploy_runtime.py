"""Deploy the agent to AgentCore Runtime using direct code deployment (CodeZip).

This bypasses the AgentCore CLI and CDK — uses boto3 directly to:
1. Create an IAM execution role
2. Package agent code as a zip
3. Upload to S3
4. Create AgentCore Runtime with the code
5. Invoke it

Usage:
    python infra/deploy_runtime.py
"""

import boto3
import json
import time
import os
import zipfile
import io

REGION = os.environ.get("AWS_REGION", "us-west-2")
ACCOUNT_ID = boto3.client("sts", region_name=REGION).get_caller_identity()["Account"]
RUNTIME_NAME = "codebase_analysis_agent"
ROLE_NAME = "AgentCoreRuntimeExecutionRole"


def create_execution_role():
    """Create IAM role for AgentCore Runtime."""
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
            Description="Execution role for AgentCore Runtime demo",
        )
        role_arn = role["Role"]["Arn"]
        print(f"   Created role: {role_arn}")
    except iam.exceptions.EntityAlreadyExistsException:
        role_arn = f"arn:aws:iam::{ACCOUNT_ID}:role/{ROLE_NAME}"
        print(f"   Role exists: {role_arn}")

    # Attach required permissions
    policies = [
        "arn:aws:iam::aws:policy/AmazonBedrockFullAccess",
    ]
    for policy_arn in policies:
        try:
            iam.attach_role_policy(RoleName=ROLE_NAME, PolicyArn=policy_arn)
        except Exception:
            pass

    # Inline policy for Code Interpreter access
    inline_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": ["bedrock-agentcore:*"],
                "Resource": "*",
            },
            {
                "Effect": "Allow",
                "Action": ["logs:*"],
                "Resource": "*",
            },
        ],
    }
    try:
        iam.put_role_policy(
            RoleName=ROLE_NAME,
            PolicyName="AgentCoreAccess",
            PolicyDocument=json.dumps(inline_policy),
        )
    except Exception:
        pass

    return role_arn


def package_agent_code() -> bytes:
    """Package the agent code into a zip file with requirements.txt."""
    zip_buffer = io.BytesIO()

    agent_code = '''
import os
import json
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from strands import Agent, tool
from strands.models import BedrockModel

app = BedrockAgentCoreApp()
log = app.logger

os.environ["BYPASS_TOOL_CONSENT"] = "true"

SYSTEM_PROMPT = """You are a senior developer assistant.
A codebase has been downloaded to /tmp/code. Use tools to explore it.
"""

@tool
def list_dir(path: str = "/tmp/code") -> str:
    """List files in a directory."""
    if not os.path.exists(path):
        return f"Path not found: {path}"
    entries = []
    for e in sorted(os.listdir(path)):
        if e.startswith("."): continue
        full = os.path.join(path, e)
        t = "DIR " if os.path.isdir(full) else "FILE"
        entries.append(f"{t}  {e}")
    return chr(10).join(entries) or "(empty)"

@tool
def read_file(file_path: str) -> str:
    """Read a file from the codebase."""
    if not os.path.exists(file_path):
        return f"Not found: {file_path}"
    with open(file_path) as f:
        content = f.read()
    return content[:8000]

@tool
def search_code(pattern: str, directory: str = "/tmp/code") -> str:
    """Search for text pattern across Python files."""
    results = []
    for root, dirs, files in os.walk(directory):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fname in files:
            if not fname.endswith(".py"): continue
            fpath = os.path.join(root, fname)
            try:
                with open(fpath) as f:
                    for i, line in enumerate(f, 1):
                        if pattern.lower() in line.lower():
                            rel = os.path.relpath(fpath, "/tmp/code")
                            results.append(f"{rel}:{i}: {line.rstrip()}")
                            if len(results) >= 30:
                                return chr(10).join(results)
            except: continue
    return chr(10).join(results) or f"No matches for '{pattern}'"

model = BedrockModel(model_id="us.anthropic.claude-sonnet-4-20250514-v1:0")

@app.entrypoint
async def invoke(payload, context):
    log.info("Agent invoked")

    # Download repo if not present
    if not os.path.exists("/tmp/code"):
        repo_url = os.environ.get("GIT_REPO_URL", "")
        branch = payload.get("branch", "main")
        if repo_url:
            import urllib.request, zipfile, shutil
            zip_url = f"{repo_url}/archive/refs/heads/{branch}.zip"
            log.info(f"Downloading: {zip_url}")
            urllib.request.urlretrieve(zip_url, "/tmp/repo.zip")
            with zipfile.ZipFile("/tmp/repo.zip") as z:
                z.extractall("/tmp/extract")
            items = os.listdir("/tmp/extract")
            if items:
                shutil.copytree(f"/tmp/extract/{items[0]}", "/tmp/code")
            log.info("Repo ready at /tmp/code")

    agent = Agent(model=model, system_prompt=SYSTEM_PROMPT, tools=[list_dir, read_file, search_code])
    stream = agent.stream_async(payload.get("prompt", "List the project structure"))
    async for event in stream:
        if "data" in event and isinstance(event["data"], str):
            yield event["data"]

if __name__ == "__main__":
    app.run()
'''

    requirements = "bedrock-agentcore\nstrands-agents\nboto3\n"

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("main.py", agent_code)
        zf.writestr("requirements.txt", requirements)

    zip_buffer.seek(0)
    return zip_buffer.read()


def deploy():
    print(f"🚀 Deploying agent to AgentCore Runtime...")
    print(f"   Region: {REGION}")
    print(f"   Account: {ACCOUNT_ID}\n")

    # Step 1: IAM Role
    print("Step 1: Creating execution role...")
    role_arn = create_execution_role()
    print("   ⏳ Waiting 10s for IAM propagation...")
    time.sleep(10)

    # Step 2: Upload code to S3
    print("\nStep 2: Uploading agent code to S3...")
    code_zip = package_agent_code()
    print(f"   Agent code packaged: {len(code_zip)} bytes")

    s3 = boto3.client("s3", region_name=REGION)
    bucket_name = f"agentcore-deploy-{ACCOUNT_ID}-{REGION}"

    # Create bucket if needed
    try:
        if REGION == "us-east-1":
            s3.create_bucket(Bucket=bucket_name)
        else:
            s3.create_bucket(
                Bucket=bucket_name,
                CreateBucketConfiguration={"LocationConstraint": REGION},
            )
        print(f"   Created S3 bucket: {bucket_name}")
    except s3.exceptions.BucketAlreadyOwnedByYou:
        print(f"   Bucket exists: {bucket_name}")
    except Exception as e:
        if "BucketAlreadyOwnedByYou" in str(e) or "BucketAlreadyExists" in str(e):
            print(f"   Bucket exists: {bucket_name}")
        else:
            raise

    s3_key = "agent-code/codebase-agent.zip"
    s3.put_object(Bucket=bucket_name, Key=s3_key, Body=code_zip)
    s3_uri = f"s3://{bucket_name}/{s3_key}"
    print(f"   ✓ Uploaded to: {s3_uri}")

    # Step 3: Create Runtime
    print("\nStep 3: Creating AgentCore Runtime...")
    client = boto3.client("bedrock-agentcore-control", region_name=REGION)

    try:
        response = client.create_agent_runtime(
            agentRuntimeName=RUNTIME_NAME,
            description="Codebase analysis agent - clones repo and answers code questions",
            roleArn=role_arn,
            agentRuntimeArtifact={
                "codeConfiguration": {
                    "code": {"s3": {"bucket": bucket_name, "prefix": s3_key}},
                    "entryPoint": ["main.py"],
                    "runtime": "PYTHON_3_13",
                }
            },
            networkConfiguration={"networkMode": "PUBLIC"},
            environmentVariables={
                "GIT_REPO_URL": os.environ.get("GIT_REPO_URL", ""),
                "BYPASS_TOOL_CONSENT": "true",
            },
        )
        runtime_arn = response["agentRuntimeArn"]
        print(f"   ✓ Runtime created: {runtime_arn}")
    except Exception as e:
        if "already exists" in str(e) or "Conflict" in str(e):
            print(f"   ⚠️  Runtime already exists, updating...")
            # Find existing runtime
            runtimes = client.list_agent_runtimes()
            runtime_arn = None
            for rt in runtimes.get("items", []):
                if rt.get("agentRuntimeName") == RUNTIME_NAME:
                    runtime_arn = rt["agentRuntimeArn"]
                    break
            if runtime_arn:
                runtime_id = runtime_arn.split("/")[-1]
                client.update_agent_runtime(
                    agentRuntimeId=runtime_id,
                    agentRuntimeArtifact={
                        "codeConfiguration": {
                            "code": {"s3": {"bucket": bucket_name, "prefix": s3_key}},
                            "entryPoint": ["main.py"],
                            "runtime": "PYTHON_3_13",
                        }
                    },
                    environmentVariables={
                        "GIT_REPO_URL": os.environ.get("GIT_REPO_URL", ""),
                        "BYPASS_TOOL_CONSENT": "true",
                    },
                )
                print(f"   ✓ Runtime updated: {runtime_arn}")
            else:
                raise
        else:
            raise

    # Wait for READY
    print("   Waiting for READY status...", end="", flush=True)
    for _ in range(60):
        rt = client.get_agent_runtime(agentRuntimeId=runtime_arn.split("/")[-1])
        status = rt.get("status", "UNKNOWN")
        if status == "READY":
            print(" ✓")
            break
        print(".", end="", flush=True)
        time.sleep(5)
    else:
        print(f"\n   Status: {status}")

    # Save config
    config = {
        "runtime_arn": runtime_arn,
        "runtime_name": RUNTIME_NAME,
        "region": REGION,
    }
    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "runtime_config.json")
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\n{'='*60}")
    print(f"✅ Agent deployed to AgentCore Runtime!")
    print(f"   ARN: {runtime_arn}")
    print(f"   Config: {config_path}")
    print(f"\n   Invoke with:")
    print(f"   python infra/invoke_runtime.py \"What is the project structure?\"")
    print(f"{'='*60}")


if __name__ == "__main__":
    deploy()
