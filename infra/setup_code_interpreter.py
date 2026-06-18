"""Setup AgentCore Code Interpreter.

Creates a Code Interpreter with PUBLIC network mode (required for git clone).
Saves the interpreter ID for the agent to use.

Usage:
    python infra/setup_code_interpreter.py
"""

import boto3
import json
import time
import os

REGION = os.environ.get("AWS_REGION", "us-west-2")


def setup():
    print("🔧 Setting up AgentCore Code Interpreter...")
    print(f"   Region: {REGION}\n")

    client = boto3.client("bedrock-agentcore-control", region_name=REGION)

    # Create Code Interpreter with PUBLIC network (for git clone)
    print("Step 1: Creating Code Interpreter (PUBLIC network for git access)...")
    response = client.create_code_interpreter(
        name=f"codebaseDemo{int(time.time())}",
        description="Code Interpreter for monolith codebase analysis. PUBLIC network for git clone.",
        networkConfiguration={"networkMode": "PUBLIC"},
    )
    ci_id = response["codeInterpreterId"]
    print(f"   Created: {ci_id}")

    # Wait for READY status
    print("   Waiting for READY status...", end="", flush=True)
    for _ in range(60):
        status_resp = client.get_code_interpreter(codeInterpreterId=ci_id)
        status = status_resp["status"]
        if status == "READY":
            print(" ✓")
            break
        print(".", end="", flush=True)
        time.sleep(2)
    else:
        print(f"\n   ⚠️  Status is '{status}' — may not be ready yet.")

    # Save config
    config = {
        "code_interpreter_id": ci_id,
        "region": REGION,
        "network_mode": "PUBLIC",
    }

    config_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "code_interpreter_config.json"
    )
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\n{'='*60}")
    print(f"✅ Code Interpreter ready!")
    print(f"   ID: {ci_id}")
    print(f"   Config saved: {config_path}")
    print(f"\n   Next: python demo/run_demo.py 'your question here'")
    print(f"{'='*60}")

    return config


if __name__ == "__main__":
    setup()
