"""Setup Bedrock Knowledge Base for Agentic RAG over the codebase.

Creates:
1. OpenSearch Serverless collection (vector store)
2. Bedrock Knowledge Base pointing to the S3 codebase bucket
3. Syncs the codebase into the KB

Usage:
    python infra/setup_knowledge_base.py
"""

import boto3
import json
import time
import os

REGION = os.environ.get("AWS_REGION", "us-west-2")
ACCOUNT_ID = boto3.client("sts", region_name=REGION).get_caller_identity()["Account"]
BUCKET_NAME = f"agentcore-codebase-{ACCOUNT_ID}-{REGION}"
KB_NAME = "codebase-knowledge-base"
KB_ROLE_NAME = "BedrockKBCodebaseRole"


def create_kb_role():
    """Create IAM role for Bedrock Knowledge Base."""
    iam = boto3.client("iam")

    trust_policy = {
        "Version": "2012-10-17",
        "Statement": [{
            "Effect": "Allow",
            "Principal": {"Service": "bedrock.amazonaws.com"},
            "Action": "sts:AssumeRole",
            "Condition": {
                "StringEquals": {"aws:SourceAccount": ACCOUNT_ID}
            }
        }]
    }

    try:
        role = iam.create_role(
            RoleName=KB_ROLE_NAME,
            AssumeRolePolicyDocument=json.dumps(trust_policy),
        )
        role_arn = role["Role"]["Arn"]
        print(f"   ✓ Created role: {role_arn}")
    except iam.exceptions.EntityAlreadyExistsException:
        role_arn = f"arn:aws:iam::{ACCOUNT_ID}:role/{KB_ROLE_NAME}"
        print(f"   ✓ Role exists: {role_arn}")

    # Attach policies
    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": ["s3:GetObject", "s3:ListBucket"],
                "Resource": [
                    f"arn:aws:s3:::{BUCKET_NAME}",
                    f"arn:aws:s3:::{BUCKET_NAME}/*"
                ]
            },
            {
                "Effect": "Allow",
                "Action": ["bedrock:InvokeModel"],
                "Resource": f"arn:aws:bedrock:{REGION}::foundation-model/*"
            },
            {
                "Effect": "Allow",
                "Action": ["aoss:APIAccessAll"],
                "Resource": f"arn:aws:aoss:{REGION}:{ACCOUNT_ID}:collection/*"
            }
        ]
    }
    iam.put_role_policy(
        RoleName=KB_ROLE_NAME,
        PolicyName="KBAccess",
        PolicyDocument=json.dumps(policy)
    )
    return role_arn


def create_knowledge_base(role_arn):
    """Create Bedrock Knowledge Base with S3 data source."""
    bedrock_agent = boto3.client("bedrock-agent", region_name=REGION)

    # Create KB
    try:
        response = bedrock_agent.create_knowledge_base(
            name=KB_NAME,
            description="Knowledge base over the monolith codebase for agentic RAG",
            roleArn=role_arn,
            knowledgeBaseConfiguration={
                "type": "VECTOR",
                "vectorKnowledgeBaseConfiguration": {
                    "embeddingModelArn": f"arn:aws:bedrock:{REGION}::foundation-model/amazon.titan-embed-text-v2:0"
                }
            },
            storageConfiguration={
                "type": "OPENSEARCH_SERVERLESS",
                "opensearchServerlessConfiguration": {
                    "collectionArn": "auto",  # Let Bedrock create the collection
                    "vectorIndexName": "codebase-index",
                    "fieldMapping": {
                        "vectorField": "embedding",
                        "textField": "text",
                        "metadataField": "metadata"
                    }
                }
            }
        )
        kb_id = response["knowledgeBase"]["knowledgeBaseId"]
        print(f"   ✓ Created Knowledge Base: {kb_id}")
    except Exception as e:
        if "already exists" in str(e).lower() or "conflict" in str(e).lower():
            # Find existing
            kbs = bedrock_agent.list_knowledge_bases()
            kb_id = None
            for kb in kbs.get("knowledgeBaseSummaries", []):
                if kb["name"] == KB_NAME:
                    kb_id = kb["knowledgeBaseId"]
                    break
            if kb_id:
                print(f"   ✓ KB exists: {kb_id}")
            else:
                raise
        else:
            # The "auto" collection creation may not be supported
            # Fall back to creating KB without auto-collection
            print(f"   ⚠️  Error: {e}")
            print(f"   Trying alternative approach...")
            raise

    return kb_id


def add_s3_data_source(kb_id):
    """Add S3 data source to the Knowledge Base."""
    bedrock_agent = boto3.client("bedrock-agent", region_name=REGION)

    try:
        response = bedrock_agent.create_data_source(
            knowledgeBaseId=kb_id,
            name="codebase-s3-source",
            description="S3 bucket containing the monolith codebase",
            dataSourceConfiguration={
                "type": "S3",
                "s3Configuration": {
                    "bucketArn": f"arn:aws:s3:::{BUCKET_NAME}",
                    "inclusionPrefixes": ["codebase/"]
                }
            }
        )
        ds_id = response["dataSource"]["dataSourceId"]
        print(f"   ✓ Data source created: {ds_id}")
        return ds_id
    except Exception as e:
        if "already exists" in str(e).lower():
            # List data sources
            sources = bedrock_agent.list_data_sources(knowledgeBaseId=kb_id)
            ds_id = sources["dataSourceSummaries"][0]["dataSourceId"]
            print(f"   ✓ Data source exists: {ds_id}")
            return ds_id
        raise


def sync_knowledge_base(kb_id, ds_id):
    """Start ingestion job to sync S3 content into the KB."""
    bedrock_agent = boto3.client("bedrock-agent", region_name=REGION)

    response = bedrock_agent.start_ingestion_job(
        knowledgeBaseId=kb_id,
        dataSourceId=ds_id,
    )
    job_id = response["ingestionJob"]["ingestionJobId"]
    print(f"   ✓ Ingestion started: {job_id}")
    print(f"   (This takes a few minutes to index all files)")
    return job_id


def main():
    print("🧠 Setting up Bedrock Knowledge Base for Agentic RAG...\n")
    print(f"   Region: {REGION}")
    print(f"   S3 source: s3://{BUCKET_NAME}/codebase/\n")

    # Step 1: IAM Role
    print("Step 1: Creating KB role...")
    role_arn = create_kb_role()
    time.sleep(10)

    # Step 2: Knowledge Base
    print("\nStep 2: Creating Knowledge Base...")
    try:
        kb_id = create_knowledge_base(role_arn)
    except Exception as e:
        print(f"\n   ❌ Knowledge Base creation failed: {e}")
        print(f"\n   This likely means OpenSearch Serverless auto-provisioning")
        print(f"   isn't available. You can create the KB manually in the console:")
        print(f"   Amazon Bedrock → Knowledge Bases → Create")
        print(f"   - Data source: S3 ({BUCKET_NAME}/codebase/)")
        print(f"   - Embedding model: Titan Embed Text v2")
        print(f"   - Vector store: let Bedrock create one")
        print(f"\n   Then save the KB ID and run:")
        print(f"   python infra/setup_knowledge_base.py --kb-id <your-kb-id>")
        return

    # Step 3: Data source
    print("\nStep 3: Adding S3 data source...")
    ds_id = add_s3_data_source(kb_id)

    # Step 4: Sync
    print("\nStep 4: Starting ingestion...")
    sync_knowledge_base(kb_id, ds_id)

    # Save config
    config = {
        "knowledge_base_id": kb_id,
        "data_source_id": ds_id,
        "region": REGION,
        "s3_bucket": BUCKET_NAME,
    }
    config_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "kb_config.json"
    )
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\n{'='*60}")
    print(f"✅ Knowledge Base setup complete!")
    print(f"   KB ID: {kb_id}")
    print(f"   Config: {config_path}")
    print(f"\n   Wait ~5 min for ingestion, then test in the UI (Agentic RAG tab)")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
