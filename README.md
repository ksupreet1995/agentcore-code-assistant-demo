# AgentCore Codebase Demo

Demonstrates how to make a large monolithic codebase accessible to an AI agent
using Amazon Bedrock AgentCore. Six AgentCore services working together:

| Service | What It Does |
|---|---|
| **Runtime** | Hosts the agent — serverless, auto-scales, isolated microVMs, full bash/shell |
| **Code Interpreter** | Sandboxed Python execution — downloads repo, runs analysis safely |
| **Gateway** | OpenAPI spec → callable tools — agent calls your REST APIs by name |
| **Memory** | Persists facts and preferences across sessions — agent gets smarter over time |
| **Identity** | Secure credential storage — GitHub PAT, API keys, OAuth (no secrets in code) |
| **Knowledge Base** | Semantic search over codebase — Agentic RAG (search → read full files → reason) |

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                      AgentCore Runtime                                │
│              (Strands / Pydantic AI orchestrator)                     │
│                                                                      │
│  ┌─────────────────┐  ┌──────────────────┐  ┌────────────────────┐  │
│  │ Code Interpreter │  │ Gateway (OpenAPI)│  │ Knowledge Base     │  │
│  │ • Python sandbox │  │ • listUsers      │  │ • Semantic search  │  │
│  │ • Read/write     │  │ • getOrder       │  │ • Agentic RAG      │  │
│  │ • Analysis       │  │ • Auth handled   │  │ • Full file read   │  │
│  └────────┬─────────┘  └────────┬─────────┘  └─────────┬──────────┘ │
│           │                     │                       │            │
│  ┌────────┴─────────────────────┴───────────────────────┴──────────┐ │
│  │  Memory (persists facts)  │  Identity (secure credentials)      │ │
│  └─────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────┘
           │                     │                       │
           ▼                     ▼                       ▼
    Git Repo / S3 / EFS    Backend REST APIs      Vector Index
    (your codebase)        (your services)        (indexed code)
```

## What's Deployed in Your AWS Account

- **Runtime**: `codebaseagent_codebase_agent` — agent with bash + Python tools
- **Gateway**: `monolith-codebase-demo` — 9 REST API tools from OpenAPI spec
- **Code Interpreter**: sandbox for Python execution
- **Memory**: `TestMemoryWithStrategies` — Facts + Preferences extraction
- **Identity**: GitHub PAT stored as outbound auth credential
- **Knowledge Base**: `codebase-knowledge-base` — semantic search over S3 codebase
- **S3 Bucket**: `agentcore-codebase-{account}-{region}` — codebase storage
- **Lambda + API Gateway**: mock backend APIs returning real data

## Quick Start

### Prerequisites
- AWS account with AgentCore access (us-west-2)
- Claude Sonnet enabled in Bedrock console
- Python 3.10+, Node.js 20+
- `uv` installed: `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`
- AgentCore CLI: `npm install -g @aws/agentcore`

### One-Time Setup

```powershell
cd agentcore-codebase-demo
$env:AWS_REGION = "us-west-2"

# 1. Install Python deps
python -m venv .venv
.\.venv\Scripts\activate
pip install boto3 httpx pyyaml pydantic-ai[bedrock] bedrock-agentcore strands-agents strands-agents-tools bedrock-agentcore-starter-toolkit mcp streamlit

# 2. Gateway (OpenAPI → API tools)
python infra/setup_gateway.py

# 3. Backend API (Lambda serving mock data)
python infra/setup_api_backend.py
python infra/update_gateway_target.py

# 4. Code Interpreter (basic)
python infra/setup_code_interpreter.py

# 5. Code Interpreter with S3 access
python infra/setup_s3_codebase.py
python infra/setup_code_interpreter_s3.py

# 6. Knowledge Base (Agentic RAG)
# Create via console: Bedrock → Knowledge Bases → Create
# Then: save KB ID in kb_config.json

# 7. Memory
python infra/setup_memory.py
# Or use AWS CLI (see infra/setup_memory.py for details)

# 8. Identity (outbound auth)
# Console: AgentCore → Identity → Add API key → paste GitHub PAT

# 9. Deploy to Runtime
cd runtime_deploy\codebaseagent
npx @aws/agentcore deploy --yes
```

---

## Testing

### Option 1: Streamlit UI (recommended for demos)

```powershell
.\.venv\Scripts\python.exe -m streamlit run ui/app.py
```

Opens at http://localhost:8501 with tabs:
- **💬 Chat** — Code Interpreter + Gateway (clickable suggestions for code, API, and combined queries)
- **🧠 Agentic RAG** — Semantic search + full file read
- **💾 Memory** — Retrieve facts the agent extracted from conversations
- **📊 Architecture** — Visual diagram of all components
- **🛠️ Setup Status** — Shows which services are connected

### Option 2: Runtime CLI (bash commands + AI agent)

```powershell
cd runtime_deploy\codebaseagent

# Download repo into a session
$session = "demo-" + [guid]::NewGuid().ToString()
echo "python3 -c ""import urllib.request,zipfile,os,shutil;urllib.request.urlretrieve('https://github.com/aws-samples/sagemaker-genai-hosting-examples/archive/refs/heads/main.zip','/tmp/repo.zip');zipfile.ZipFile('/tmp/repo.zip').extractall('/tmp/e');i=os.listdir('/tmp/e');shutil.copytree('/tmp/e/'+i[0],'/tmp/code');print('Done:',len(os.listdir('/tmp/code')))""" | npx @aws/agentcore invoke --exec --session-id $session

# Bash commands
npx @aws/agentcore invoke --exec --prompt "grep -rn 'import torch' /tmp/code --include='*.py' | head -20" --session-id $session
npx @aws/agentcore invoke --exec --prompt "find /tmp/code -name '*.ipynb' | wc -l" --session-id $session
npx @aws/agentcore invoke --exec --prompt "ls -la /tmp/code/02-engines/" --session-id $session

# AI agent
npx @aws/agentcore invoke --prompt "List the project structure at /tmp/code" --session-id $session --stream
```

### Option 3: Local agent (run_demo.py)

```powershell
$env:GIT_REPO_URL = "https://github.com/aws-samples/sagemaker-genai-hosting-examples"
.\.venv\Scripts\python.exe demo/run_demo.py "What is the project structure?"
.\.venv\Scripts\python.exe demo/run_demo.py "Get the list of active users from the API"
```

### Option 4: AWS Console

- **Runtime** → Test tab → `{"prompt": "Hello, what can you do?"}`
- **Gateway** → Shows MonolithAPIs target with 9 tools
- **Memory** → Shows strategies (Facts, Prefs) with extracted records
- **Knowledge Base** → Shows indexed codebase, test queries

---

## Demo Scenarios

### Code Interpreter (codebase analysis)
| Prompt | Shows |
|---|---|
| "What is the project structure? List the main modules." | Agent navigates repo |
| "Find all Python files that import torch" | File search |
| "Read the README.md and summarize it" | File reading |

### Gateway (REST API calls)
| Prompt | Shows |
|---|---|
| "Get the list of all active users from the API" | API tool call |
| "What is the payment status for pay_001?" | Specific resource lookup |
| "Get all pending orders" | Filtered query |

### Both Together
| Prompt | Shows |
|---|---|
| "Get active users from the API, then search the codebase for auth middleware" | API + Code combined |
| "Check payment pay_002 status, then find the payment processing code" | Cross-reference |

### Agentic RAG
| Prompt | Shows |
|---|---|
| "How are models deployed in this project?" | Semantic search → full file read |
| "What inference engines are supported?" | Multi-file reasoning |

### Runtime (bash)
| Command | Shows |
|---|---|
| `grep -rn 'import torch' /tmp/code` | Shell grep |
| `find /tmp/code -name '*.ipynb' \| wc -l` | File counting |
| `head -30 /tmp/code/README.md` | File reading via bash |

---

## Codebase Access Methods (Production)

| Codebase Size | Recommended Approach |
|---|---|
| < 5 GB | S3 pull to Code Interpreter (execution role) |
| 5-50 GB | EFS mount on Runtime |
| 50 GB+ | EFS mount + semantic search (Knowledge Base) |
| Petabytes | EFS mount + Knowledge Base + on-demand file read (agent never loads all files) |

### CI/CD Integration
```bash
# Add to pipeline (GitHub Actions, CodePipeline, Jenkins):
aws s3 sync ./your-monolith s3://agentcore-codebase-{account}-{region}/codebase/ --delete
```

---

## Project Structure

```
agentcore-codebase-demo/
├── ui/app.py                       # Streamlit UI (5 tabs)
├── agents/                         # Pydantic AI agent (local)
│   ├── agent.py                    # Agent with execute_code + call_api tools
│   └── tools/
│       ├── code_interpreter.py     # AgentCore Code Interpreter wrapper
│       └── gateway.py              # AgentCore Gateway MCP client
├── runtime_deploy/codebaseagent/   # Strands agent deployed to Runtime
│   ├── app/codebase_agent/main.py  # Runtime entrypoint
│   └── agentcore/                  # CLI config + CDK
├── sample_monolith/                # Example Python codebase
├── openapi/monolith_api.yaml       # OpenAPI spec for Gateway
├── infra/
│   ├── setup_gateway.py            # Creates Gateway + OpenAPI target
│   ├── setup_api_backend.py        # Lambda + API Gateway (mock backend)
│   ├── update_gateway_target.py    # Points Gateway at real backend
│   ├── setup_code_interpreter.py   # Creates Code Interpreter (basic)
│   ├── setup_code_interpreter_s3.py # Creates CI with S3 role
│   ├── setup_s3_codebase.py        # Uploads repo to S3
│   ├── setup_knowledge_base.py     # Bedrock Knowledge Base
│   ├── setup_memory.py             # AgentCore Memory
│   ├── setup_identity.py           # AgentCore Identity (outbound auth)
│   ├── deploy_runtime.py           # Direct code deploy to Runtime
│   ├── invoke_runtime.py           # Invoke Runtime agent
│   └── cleanup.py                  # Delete resources
├── demo/
│   ├── run_demo.py                 # Local demo: GitHub + CI + Gateway
│   ├── run_demo_s3.py              # Local demo: S3 + CI + Gateway
│   └── scenarios.py                # Pre-built prompts
├── DEMO_SCRIPT.md                  # Full presentation script with talking points
└── *.json                          # Config files (generated by setup scripts)
```

---

## Cleanup

```powershell
# Gateway + Cognito + Code Interpreter
python infra/cleanup.py

# Runtime
cd runtime_deploy\codebaseagent
npx @aws/agentcore destroy --yes

# Lambda + API Gateway (manual via console or CLI)
# Knowledge Base (manual via console)
# Memory (manual via console)
```

---

## Key Points for Customer

1. **Codebase access**: Download from GitHub, pull from S3, or mount EFS — scales to petabytes
2. **OpenAPI → tools**: Upload your spec, each endpoint becomes a callable tool
3. **Agentic RAG**: Semantic search finds files, agent reads complete files (not lossy chunks)
4. **Memory**: Agent remembers facts across sessions — gets smarter over time
5. **Identity**: Credentials stored securely, retrieved at runtime — no secrets in code
6. **Framework agnostic**: Pydantic AI, Strands, LangGraph — your choice
7. **Tenant isolation**: Each session = isolated microVM
8. **Full shell access**: Runtime has bash, grep, git, pip — everything your devs use
9. **Production scaling**: Serverless, pay per use, auto-scales to 1000 sessions
