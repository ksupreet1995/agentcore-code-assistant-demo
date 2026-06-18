"""Cleanup all AgentCore resources created by the demo."""

import boto3
import json
import os
from bedrock_agentcore_starter_toolkit.operations.gateway.client import GatewayClient

REGION = os.environ.get("AWS_REGION", "us-west-2")
BASE_DIR = os.path.dirname(os.path.dirname(__file__))


def cleanup():
    print("🧹 Cleaning up AgentCore demo resources...\n")

    # Cleanup Gateway
    gateway_config_path = os.path.join(BASE_DIR, "gateway_config.json")
    if os.path.exists(gateway_config_path):
        with open(gateway_config_path) as f:
            config = json.load(f)
        client = GatewayClient(region_name=config["region"])
        client.cleanup_gateway(config["gateway_id"], config["client_info"])
        os.remove(gateway_config_path)
        print("   ✓ Gateway deleted")
    else:
        print("   - No gateway_config.json found, skipping")

    # Cleanup Code Interpreter
    ci_config_path = os.path.join(BASE_DIR, "code_interpreter_config.json")
    if os.path.exists(ci_config_path):
        with open(ci_config_path) as f:
            ci_config = json.load(f)
        control_client = boto3.client(
            "bedrock-agentcore-control", region_name=ci_config["region"]
        )
        control_client.delete_code_interpreter(
            codeInterpreterId=ci_config["code_interpreter_id"]
        )
        os.remove(ci_config_path)
        print("   ✓ Code Interpreter deleted")
    else:
        print("   - No code_interpreter_config.json found, skipping")

    print("\n✅ Cleanup complete!")


if __name__ == "__main__":
    cleanup()
