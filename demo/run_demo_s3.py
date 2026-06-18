"""Run the demo using S3 as the codebase source (instead of GitHub zip download).

Shows the production pattern:
- Codebase lives in S3 (synced by CI/CD)
- Code Interpreter pulls from S3 using execution role
- Agent analyzes the code

Usage:
    python demo/run_demo_s3.py "What is the project structure?"
    python demo/run_demo_s3.py "Find all files that import sagemaker"
"""

import os
import sys
import json
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from agents.agent import agent, AgentDeps
from agents.tools.code_interpreter import CodebaseInterpreter
from agents.tools.gateway import GatewayAPIClient

REGION = os.environ.get("AWS_REGION", "us-west-2")
ACCOUNT_ID = None


def get_account_id():
    global ACCOUNT_ID
    if not ACCOUNT_ID:
        import boto3
        ACCOUNT_ID = boto3.client("sts", region_name=REGION).get_caller_identity()["Account"]
    return ACCOUNT_ID


def main():
    parser = argparse.ArgumentParser(description="AgentCore Demo (S3 codebase source)")
    parser.add_argument("prompt", help="Question to ask the agent")
    parser.add_argument("--bucket", default=None, help="S3 bucket name")
    parser.add_argument("--prefix", default="codebase/", help="S3 prefix where code lives")
    args = parser.parse_args()

    account_id = get_account_id()
    bucket = args.bucket or f"agentcore-codebase-{account_id}-{REGION}"

    project_root = os.path.dirname(os.path.dirname(__file__))
    gateway_config = os.path.join(project_root, "gateway_config.json")
    ci_config_path = os.path.join(project_root, "code_interpreter_config.json")

    # Load Code Interpreter ID
    ci_id = None
    if os.path.exists(ci_config_path):
        with open(ci_config_path) as f:
            ci_id = json.load(f).get("code_interpreter_id")

    # 1. Connect to Gateway
    print("\n🌐 Connecting to AgentCore Gateway...")
    gateway = GatewayAPIClient(gateway_config_path=gateway_config)
    tools = gateway.connect()
    print(f"   Available API tools: {tools}")

    # 2. Start Code Interpreter and pull from S3
    print(f"\n🔧 Starting Code Interpreter (pulling from S3)...")
    print(f"   Source: s3://{bucket}/{args.prefix}")
    interpreter = CodebaseInterpreter(region=REGION, code_interpreter_id=ci_id)

    # Start session manually (bypass the default GitHub download)
    interpreter._setup_session()

    # Pull code from S3
    s3_result = interpreter.execute(f"""
import subprocess
import os

# Sync from S3 (Code Interpreter has AWS credentials via execution role)
os.makedirs("/tmp/code", exist_ok=True)
result = subprocess.run(
    ["aws", "s3", "sync", "s3://{bucket}/{args.prefix}", "/tmp/code/", "--quiet"],
    capture_output=True, text=True
)
if result.returncode != 0:
    print(f"S3 sync error: {{result.stderr}}")
else:
    file_count = sum(len(f) for _, _, f in os.walk("/tmp/code"))
    print(f"✓ Synced from S3. {{file_count}} files at /tmp/code")
    # Show top-level
    for entry in sorted(os.listdir("/tmp/code"))[:20]:
        if not entry.startswith("."):
            prefix = "📁" if os.path.isdir(f"/tmp/code/{{entry}}") else "📄"
            print(f"  {{prefix}} {{entry}}")
""")
    print(f"   {s3_result}")

    # 3. Run the agent
    print(f"\n{'='*60}")
    print(f"🤖 PROMPT: {args.prompt}")
    print(f"{'='*60}\n")

    deps = AgentDeps(interpreter=interpreter, gateway=gateway)
    result = agent.run_sync(args.prompt, deps=deps)

    print(f"\n{'='*60}")
    print(f"📋 RESPONSE:\n")
    print(result.output)
    print(f"\n{'='*60}")

    # Cleanup
    gateway.disconnect()
    interpreter.stop()
    print("\n✓ Done.")


if __name__ == "__main__":
    main()
