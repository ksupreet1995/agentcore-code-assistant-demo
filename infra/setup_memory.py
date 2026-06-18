"""Setup AgentCore Memory for persistent context across sessions.

Creates a Memory resource with:
- Semantic strategy (extracts facts from conversations)
- User preference strategy (remembers user preferences)
- Summary strategy (summarizes sessions)

Usage:
    python infra/setup_memory.py
"""

import boto3
import json
import time
import os

REGION = os.environ.get("AWS_REGION", "us-west-2")


def main():
    print("🧠 Setting up AgentCore Memory...\n")

    control_client = boto3.client("bedrock-agentcore-control", region_name=REGION)

    # Create memory with long-term strategies
    print("Step 1: Creating Memory resource with extraction strategies...")
    try:
        response = control_client.create_memory(
            name="CodebaseAgentMemory",
            description="Persistent memory for codebase analysis agent - stores facts, preferences, and session summaries",
            eventExpiryDuration=90,
            memoryStrategies=[
                {
                    "semanticMemoryStrategy": {
                        "name": "FactExtractor",
                        "namespaceTemplates": ["/facts/{actorId}/"]
                    }
                },
                {
                    "userPreferenceMemoryStrategy": {
                        "name": "PreferenceLearner",
                        "namespaceTemplates": ["/preferences/{actorId}/"]
                    }
                },
                {
                    "summaryMemoryStrategy": {
                        "name": "SessionSummarizer",
                        "namespaceTemplates": ["/summaries/{actorId}/{sessionId}/"]
                    }
                },
            ],
        )
        memory_id = response["memory"]["id"]
        print(f"   ✓ Created Memory: {memory_id}")
    except Exception as e:
        if "already exists" in str(e).lower() or "conflict" in str(e).lower():
            # Find existing
            memories = control_client.list_memories()
            memory_id = None
            for mem in memories.get("memories", []):
                if mem.get("name") == "CodebaseAgentMemory":
                    memory_id = mem["id"]
                    break
            if memory_id:
                print(f"   ✓ Memory exists: {memory_id}")
            else:
                raise
        else:
            raise

    # Wait for ACTIVE
    print("   Waiting for ACTIVE status...", end="", flush=True)
    for _ in range(30):
        status_resp = control_client.get_memory(memoryId=memory_id)
        status = status_resp.get("memory", {}).get("status", "UNKNOWN")
        if status == "ACTIVE":
            print(" ✓")
            break
        print(".", end="", flush=True)
        time.sleep(5)
    else:
        print(f" (status: {status})")

    # Save config
    config = {
        "memory_id": memory_id,
        "region": REGION,
        "strategies": ["FactExtractor", "PreferenceLearner", "SessionSummarizer"]
    }
    config_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "memory_config.json"
    )
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\n{'='*60}")
    print(f"✅ AgentCore Memory ready!")
    print(f"   Memory ID: {memory_id}")
    print(f"   Strategies: FactExtractor, PreferenceLearner, SessionSummarizer")
    print(f"   Config: {config_path}")
    print(f"\n   The agent will now remember facts across sessions!")
    print(f"   Visible in console: AgentCore → Memory")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
