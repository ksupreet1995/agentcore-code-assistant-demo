"""Setup AgentCore Gateway with OpenAPI target.

Creates:
1. Cognito OAuth authorizer (for ingress auth)
2. Gateway with MCP protocol
3. OpenAPI target (your monolith's REST API spec)
4. Saves gateway_config.json for the agent to use

Usage:
    python infra/setup_gateway.py
"""

import json
import time
import os
from bedrock_agentcore_starter_toolkit.operations.gateway.client import GatewayClient

REGION = os.environ.get("AWS_REGION", "us-west-2")
OPENAPI_SPEC_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "openapi", "monolith_api.yaml"
)


def setup():
    print("🚀 Setting up AgentCore Gateway...")
    print(f"   Region: {REGION}")
    print(f"   OpenAPI spec: {OPENAPI_SPEC_PATH}\n")

    client = GatewayClient(region_name=REGION)

    # Step 1: Create OAuth authorizer (Cognito)
    print("Step 1: Creating OAuth authorization server...")
    cognito_response = client.create_oauth_authorizer_with_cognito("MonolithDemo")
    print("   ✓ Authorization server created\n")

    # Step 2: Create Gateway (or reuse existing)
    print("Step 2: Creating Gateway...")
    try:
        gateway = client.create_mcp_gateway(
            name="monolith-codebase-demo",
            role_arn=None,
            authorizer_config=cognito_response["authorizer_config"],
            enable_semantic_search=True,
        )
        print(f"   ✓ Gateway created: {gateway['gatewayUrl']}\n")

        client.fix_iam_permissions(gateway)
        print("   ⏳ Waiting 30s for IAM propagation...")
        time.sleep(30)
        print("   ✓ IAM permissions configured\n")
    except Exception as e:
        if "already exists" in str(e):
            print("   ⚠️  Gateway already exists, reusing it...")
            # Find existing gateway by listing all
            boto_client = client.client
            list_resp = boto_client.list_gateways()
            gateway = None
            # Try different response shapes
            gw_list = list_resp.get("gateways", list_resp.get("items", []))
            for gw in gw_list:
                gw_name = gw.get("name", "")
                gw_id = gw.get("gatewayId", gw.get("id", ""))
                if gw_name == "monolith-codebase-demo" and gw_id:
                    gateway = boto_client.get_gateway(gatewayIdentifier=gw_id)
                    break
            # If list didn't work, try direct get by name
            if not gateway:
                try:
                    gateway = boto_client.get_gateway(gatewayIdentifier="monolith-codebase-demo")
                except Exception:
                    pass
            if not gateway:
                print("\n   ❌ Cannot find the existing gateway.")
                print("   Please delete it manually in the AWS console (AgentCore > Gateway)")
                print("   or run: aws bedrock-agentcore-control list-gateways --region us-west-2")
                raise
            print(f"   ✓ Reusing gateway: {gateway.get('gatewayUrl', gateway.get('gatewayId'))}\n")
        else:
            raise

    # Step 3: Add OpenAPI target using boto3 directly (toolkit doesn't support GATEWAY_IAM_ROLE)
    print("Step 3: Adding OpenAPI target (monolith REST APIs)...")
    with open(OPENAPI_SPEC_PATH) as f:
        openapi_spec = f.read()

    import boto3
    boto_client = boto3.client("bedrock-agentcore-control", region_name=REGION)
    gateway_id = gateway.get("gatewayId", gateway.get("id", ""))

    try:
        openapi_target = boto_client.create_gateway_target(
            gatewayIdentifier=gateway_id,
            name="MonolithAPIs",
            targetConfiguration={
                "mcp": {
                    "openApiSchema": {
                        "inlinePayload": openapi_spec
                    }
                }
            },
            credentialProviderConfigurations=[
                {
                    "credentialProviderType": "GATEWAY_IAM_ROLE",
                    "credentialProvider": {
                        "iamCredentialProvider": {
                            "service": "execute-api"
                        }
                    }
                }
            ]
        )
        print(f"   ✓ OpenAPI target added: {openapi_target['targetId']}\n")
    except Exception as e:
        if "already exists" in str(e) or "Conflict" in str(e):
            print(f"   ⚠️  Target may already exist, continuing...\n")
            openapi_target = {"targetId": "existing"}
        else:
            raise
    print(f"   ✓ OpenAPI target added: {openapi_target['targetId']}\n")

    # Step 4: Save config
    config = {
        "gateway_url": gateway["gatewayUrl"],
        "gateway_id": gateway["gatewayId"],
        "region": REGION,
        "client_info": cognito_response["client_info"],
        "target_id": openapi_target["targetId"],
    }

    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "gateway_config.json")
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)

    print("=" * 60)
    print("✅ Gateway setup complete!")
    print(f"   Gateway URL: {gateway['gatewayUrl']}")
    print(f"   Config saved: {config_path}")
    print(f"\n   Next: python infra/setup_code_interpreter.py")
    print("=" * 60)

    return config


if __name__ == "__main__":
    setup()
