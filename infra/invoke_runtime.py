"""Invoke the agent deployed on AgentCore Runtime.

Usage:
    python infra/invoke_runtime.py "What is the project structure?"
    python infra/invoke_runtime.py "Find all auth middleware"
"""

import boto3
import json
import sys
import os

REGION = os.environ.get("AWS_REGION", "us-west-2")


def invoke(prompt: str, branch: str = "main"):
    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "runtime_config.json")
    with open(config_path) as f:
        config = json.load(f)

    client = boto3.client("bedrock-agentcore", region_name=REGION)

    print(f"🤖 Invoking agent on AgentCore Runtime...")
    print(f"   Prompt: {prompt}\n")

    payload = json.dumps({"prompt": prompt, "branch": branch}).encode()

    response = client.invoke_agent_runtime(
        agentRuntimeArn=config["runtime_arn"],
        payload=payload,
    )

    # Read streaming response
    print("📋 Response:\n")
    for chunk in response.get("response", response.get("body", [])):
        if isinstance(chunk, bytes):
            print(chunk.decode(), end="")
        elif isinstance(chunk, dict):
            if "chunk" in chunk:
                print(chunk["chunk"].get("bytes", b"").decode(), end="")
            elif "bytes" in chunk:
                print(chunk["bytes"].decode(), end="")
    print("\n")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python infra/invoke_runtime.py 'your question'")
        sys.exit(1)
    invoke(sys.argv[1])
