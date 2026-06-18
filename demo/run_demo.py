"""Run the full AgentCore demo.

Uses real AgentCore services:
- Code Interpreter: clones the git repo, executes Python analysis
- Gateway: calls backend REST APIs via MCP (OpenAPI spec loaded)
- Model: Claude via Bedrock

Prerequisites:
    python infra/setup_gateway.py
    python infra/setup_code_interpreter.py

Usage:
    python demo/run_demo.py "Find all auth middleware in the codebase"
    python demo/run_demo.py --branch feature/new-auth "What changed in this PR?"
"""

import os
import sys
import json
import argparse

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from agents.agent import agent, AgentDeps
from agents.tools.code_interpreter import CodebaseInterpreter
from agents.tools.gateway import GatewayAPIClient


def main():
    parser = argparse.ArgumentParser(description="AgentCore Codebase Demo")
    parser.add_argument("prompt", help="Question to ask the agent")
    parser.add_argument("--branch", default="main", help="Git branch to checkout")
    parser.add_argument("--repo", default=None, help="Git repo URL (or set GIT_REPO_URL)")
    args = parser.parse_args()

    repo_url = args.repo or os.environ.get("GIT_REPO_URL")
    if not repo_url:
        print("❌ Set GIT_REPO_URL env var or pass --repo <url>")
        sys.exit(1)

    project_root = os.path.dirname(os.path.dirname(__file__))
    gateway_config = os.path.join(project_root, "gateway_config.json")
    ci_config_path = os.path.join(project_root, "code_interpreter_config.json")

    # Load Code Interpreter ID if available
    ci_id = None
    if os.path.exists(ci_config_path):
        with open(ci_config_path) as f:
            ci_id = json.load(f).get("code_interpreter_id")

    # 1. Connect to AgentCore Gateway
    print("\n🌐 Connecting to AgentCore Gateway...")
    gateway = GatewayAPIClient(gateway_config_path=gateway_config)
    tools = gateway.connect()
    print(f"   Available API tools: {tools}")

    # 2. Start Code Interpreter and clone repo
    region = os.environ.get("AWS_REGION", "us-west-2")
    print(f"\n🔧 Starting Code Interpreter (cloning {args.branch})...")
    interpreter = CodebaseInterpreter(region=region, code_interpreter_id=ci_id)
    interpreter.start_session(
        repo_url=repo_url,
        branch=args.branch,
        token=os.environ.get("GITHUB_TOKEN"),
    )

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

    # 4. Cleanup
    gateway.disconnect()
    interpreter.stop()
    print("\n✓ Done.")


if __name__ == "__main__":
    main()
