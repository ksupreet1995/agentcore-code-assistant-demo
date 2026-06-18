"""Update the Gateway OpenAPI target to point to the real backend API.

Reads the API URL from api_backend_config.json, updates the OpenAPI spec
server URL, deletes the old target, and creates a new one.

Usage:
    python infra/update_gateway_target.py
"""

import boto3
import json
import os
import time
import yaml

REGION = os.environ.get("AWS_REGION", "us-west-2")
BASE_DIR = os.path.dirname(os.path.dirname(__file__))


def main():
    print("🔄 Updating Gateway target with real backend URL...\n")

    # Load configs
    with open(os.path.join(BASE_DIR, "gateway_config.json")) as f:
        gw_config = json.load(f)

    with open(os.path.join(BASE_DIR, "api_backend_config.json")) as f:
        api_config = json.load(f)

    gateway_id = gw_config["gateway_id"]
    api_url = api_config["api_url"]
    print(f"   Gateway: {gateway_id}")
    print(f"   Backend URL: {api_url}")

    # Read OpenAPI spec and update the server URL
    spec_path = os.path.join(BASE_DIR, "openapi", "monolith_api.yaml")
    with open(spec_path) as f:
        spec_content = f.read()

    # Replace the placeholder server URL with the real one
    spec_content = spec_content.replace(
        "https://api.company-internal.com/v1",
        api_url
    )
    print(f"   ✓ Updated OpenAPI spec server URL to: {api_url}")

    # Also save the updated spec
    with open(spec_path, "w") as f:
        f.write(spec_content)

    # Delete old target
    client = boto3.client("bedrock-agentcore-control", region_name=REGION)
    print(f"\n   Deleting old target...")

    targets = client.list_gateway_targets(gatewayIdentifier=gateway_id)
    for target in targets.get("items", []):
        if target["name"] == "MonolithAPIs":
            client.delete_gateway_target(
                gatewayIdentifier=gateway_id,
                targetId=target["targetId"]
            )
            print(f"   ✓ Deleted target: {target['targetId']}")
            # Wait for deletion
            print("   Waiting for deletion...", end="", flush=True)
            for _ in range(15):
                time.sleep(2)
                print(".", end="", flush=True)
                try:
                    client.get_gateway_target(
                        gatewayIdentifier=gateway_id,
                        targetId=target["targetId"]
                    )
                except:
                    break
            print(" done")
            break

    # Create new target with real backend URL
    print(f"\n   Creating new target with real backend...")
    try:
        response = client.create_gateway_target(
            gatewayIdentifier=gateway_id,
            name="MonolithAPIs",
            targetConfiguration={
                "mcp": {
                    "openApiSchema": {
                        "inlinePayload": spec_content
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
        target_id = response["targetId"]
        print(f"   ✓ Created target: {target_id}")

        # Wait for READY
        print("   Waiting for READY...", end="", flush=True)
        for _ in range(15):
            time.sleep(2)
            print(".", end="", flush=True)
            t = client.get_gateway_target(
                gatewayIdentifier=gateway_id, targetId=target_id
            )
            if t.get("status") == "READY":
                print(" ✓")
                break
        else:
            print(f" (status: {t.get('status')})")

    except Exception as e:
        print(f"   ❌ Error: {e}")
        raise

    # Update gateway_config with new target ID
    gw_config["target_id"] = target_id
    with open(os.path.join(BASE_DIR, "gateway_config.json"), "w") as f:
        json.dump(gw_config, f, indent=2)

    print(f"\n{'='*60}")
    print(f"✅ Gateway target updated!")
    print(f"   Target now points to: {api_url}")
    print(f"   API tools will return real data from the Lambda backend.")
    print(f"\n   Test in the UI or CLI:")
    print(f"   'Get the list of active users from the API'")
    print(f"   'What is the payment status for pay_001?'")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
