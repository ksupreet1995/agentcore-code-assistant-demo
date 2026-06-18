"""Setup AgentCore Identity — securely store GitHub PAT for outbound auth.

This demonstrates how the agent securely accesses private GitHub repos
without hardcoding tokens. AgentCore Identity stores the credential and
the agent retrieves it at runtime.

Usage:
    python infra/setup_identity.py --token ghp_your_github_token
"""

import boto3
import json
import time
import os
import argparse

REGION = os.environ.get("AWS_REGION", "us-west-2")


def main():
    parser = argparse.ArgumentParser(description="Setup AgentCore Identity for GitHub access")
    parser.add_argument("--token", required=True, help="GitHub Personal Access Token (PAT)")
    parser.add_argument("--name", default="GitHubCodeAccess", help="Credential provider name")
    args = parser.parse_args()

    print("🔐 Setting up AgentCore Identity (outbound auth to GitHub)...\n")

    control_client = boto3.client("bedrock-agentcore-control", region_name=REGION)

    # Create API Key credential provider for GitHub PAT
    print("Step 1: Creating API Key credential provider...")
    try:
        response = control_client.create_api_key_credential_provider(
            name=args.name,
            apiKey=args.token,
        )
        provider_arn = response.get("apiKeyCredentialProvider", {}).get("apiKeyCredentialProviderArn", "")
        if not provider_arn:
            provider_arn = response.get("arn", response.get("apiKeyCredentialProviderArn", "unknown"))
        print(f"   ✓ Created credential provider")
        print(f"   ARN: {provider_arn}")
    except Exception as e:
        if "already exists" in str(e).lower() or "conflict" in str(e).lower():
            print(f"   ✓ Credential provider already exists")
            # List to find it
            providers = control_client.list_api_key_credential_providers()
            for p in providers.get("apiKeyCredentialProviders", providers.get("items", [])):
                if p.get("name") == args.name:
                    provider_arn = p.get("apiKeyCredentialProviderArn", p.get("arn", ""))
                    break
            else:
                provider_arn = "unknown"
        else:
            print(f"   Error: {e}")
            print(f"\n   If this API isn't available in your boto3 version,")
            print(f"   you can create it in the console:")
            print(f"   AgentCore → Identity → Create credential provider → API Key")
            print(f"   Name: {args.name}")
            print(f"   Key: (paste your GitHub PAT)")
            return

    # Save config
    config = {
        "credential_provider_arn": provider_arn,
        "credential_name": args.name,
        "region": REGION,
        "usage": "Outbound auth for private GitHub repo access",
    }
    config_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "identity_config.json"
    )
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\n{'='*60}")
    print(f"✅ AgentCore Identity configured!")
    print(f"   Provider: {args.name}")
    print(f"   ARN: {provider_arn}")
    print(f"")
    print(f"   How it works:")
    print(f"   1. GitHub PAT stored securely in AgentCore Identity")
    print(f"   2. Agent retrieves it at runtime (no secrets in code/env vars)")
    print(f"   3. Uses it to clone private repos")
    print(f"")
    print(f"   Visible in console: AgentCore → Identity")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
