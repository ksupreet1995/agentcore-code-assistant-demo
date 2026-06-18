"""Streamlit UI for the AgentCore Codebase Demo.

Run with:
    streamlit run ui/app.py
"""

import streamlit as st
import boto3
import json
import os
import time

st.set_page_config(
    page_title="AgentCore Codebase Analyzer",
    page_icon="🔍",
    layout="wide",
)

# --- Sidebar ---
st.sidebar.title("⚙️ Configuration")

region = st.sidebar.text_input("AWS Region", value="us-west-2")

# Load runtime config if available
runtime_config = {}
config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "runtime_config.json")
if os.path.exists(config_path):
    with open(config_path) as f:
        runtime_config = json.load(f)

runtime_arn = st.sidebar.text_input(
    "Runtime ARN",
    value=runtime_config.get("runtime_arn", ""),
    help="From runtime_config.json (created by deploy_runtime.py)"
)

repo_url = st.sidebar.text_input(
    "GitHub Repo URL",
    value="https://github.com/aws-samples/sagemaker-genai-hosting-examples",
    help="Public repo the agent will analyze"
)

st.sidebar.markdown("---")
st.sidebar.markdown("""
### 🏗️ Architecture
```
User → Runtime (agent)
         ├── Code Interpreter
         │   (downloads repo,
         │    analyzes code)
         └── Gateway
             (REST API calls)
```
""")

st.sidebar.markdown("---")
st.sidebar.markdown("**Services Used:**")
st.sidebar.markdown("- ✅ AgentCore Runtime")
st.sidebar.markdown("- ✅ Code Interpreter")
st.sidebar.markdown("- ✅ Gateway (OpenAPI)")


# --- Main Content ---
st.title("🔍 AgentCore Codebase Analyzer")
st.caption("Powered by Amazon Bedrock AgentCore — Runtime + Code Interpreter + Gateway")

# Tabs
tab1, tab2, tab3, tab4, tab5 = st.tabs(["💬 Chat", "🧠 Agentic RAG", "💾 Memory", "📊 Architecture", "🛠️ Setup Status"])

with tab5:
    st.subheader("Service Status")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("### 🖥️ Runtime")
        if runtime_arn:
            st.success(f"Deployed")
            st.code(runtime_arn.split("/")[-1], language=None)
        else:
            st.warning("Not configured")

    with col2:
        st.markdown("### 🌐 Gateway")
        gw_config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "gateway_config.json")
        if os.path.exists(gw_config_path):
            with open(gw_config_path) as f:
                gw = json.load(f)
            st.success("Connected")
            st.code(gw.get("gateway_url", "").split("/")[-2], language=None)
            st.caption("Tools: listUsers, getOrder, createUser, ...")
        else:
            st.warning("Not configured")

    with col3:
        st.markdown("### 🔧 Code Interpreter")
        ci_config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "code_interpreter_config.json")
        if os.path.exists(ci_config_path):
            with open(ci_config_path) as f:
                ci = json.load(f)
            st.success("Ready")
            st.code(ci.get("code_interpreter_id", ""), language=None)
        else:
            st.warning("Not configured")

with tab2:
    st.subheader("🧠 Agentic RAG — Semantic Search + Full File Access")
    st.markdown("""
    **Traditional RAG** returns lossy snippets. **Agentic RAG** uses search to *find* relevant files, 
    then reads the *complete* files for full context. The agent follows references across files.
    """)

    st.markdown("""
    ```
    User: "How does payment retry handle timeouts?"
    
    Step 1: Semantic search → finds payment_processor.py, webhooks.py
    Step 2: Read full files (not just chunks)
    Step 3: Agent notices import from retry_config.yaml
    Step 4: Search again → finds the config
    Step 5: Reads it → sees timeout values
    Step 6: Synthesizes complete answer with code references
    ```
    """)

    st.markdown("---")

    # Check if KB is configured
    kb_config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "kb_config.json")
    kb_config = None
    if os.path.exists(kb_config_path):
        with open(kb_config_path) as f:
            kb_config = json.load(f)
        st.success(f"✅ Knowledge Base connected: `{kb_config['knowledge_base_id']}`")
    else:
        st.info("ℹ️ Knowledge Base not set up yet. Run: `python infra/setup_knowledge_base.py`")

    # Suggested RAG questions
    rag_prompt = None
    pending_rag = st.session_state.pop("pending_rag_prompt", None)

    st.markdown("### Try asking:")
    rag_suggestions = [
        "How are models deployed in this project?",
        "What inference engines are supported and how do they differ?",
        "Explain the autoscaling patterns used",
        "What benchmarking tools are available?",
        "How does multi-LoRA hosting work?",
    ]
    rag_cols = st.columns(2)
    for i, suggestion in enumerate(rag_suggestions):
        with rag_cols[i % 2]:
            if st.button(f"🔍 {suggestion}", key=f"rag_suggest_{i}"):
                st.session_state.pending_rag_prompt = suggestion
                st.rerun()

    # RAG Chat input
    rag_prompt = st.chat_input("Ask a question (uses semantic search + full file reading)...", key="rag_input") or pending_rag

    if rag_prompt and kb_config:
        st.chat_message("user").markdown(rag_prompt)

        with st.chat_message("assistant"):
            with st.spinner("🔍 Searching knowledge base → reading files → reasoning..."):
                try:
                    import sys
                    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

                    # Step 1: Query Knowledge Base for relevant chunks
                    bedrock_agent_runtime = boto3.client("bedrock-agent-runtime", region_name=region)
                    retrieve_response = bedrock_agent_runtime.retrieve(
                        knowledgeBaseId=kb_config["knowledge_base_id"],
                        retrievalQuery={"text": rag_prompt},
                    )

                    # Extract results
                    results = retrieve_response.get("retrievalResults", [])
                    st.markdown(f"**🔍 Semantic search found {len(results)} relevant chunks:**")

                    context_parts = []
                    for i, result in enumerate(results):
                        content = result.get("content", {}).get("text", "")
                        location = result.get("location", {}).get("s3Location", {}).get("uri", "unknown")
                        score = result.get("score", 0)
                        # Clean up the S3 URI to show relative path
                        rel_path = location.split("/codebase/")[-1] if "/codebase/" in location else location
                        st.markdown(f"  {i+1}. `{rel_path}` (score: {score:.2f})")
                        context_parts.append(f"File: {rel_path}\n{content}")

                    st.markdown("---")
                    st.markdown("**🤖 Agent reasoning over retrieved context + full files:**")

                    # Step 2: Now use the agent with retrieved context as additional info
                    from agents.agent import agent, AgentDeps
                    from agents.tools.code_interpreter import CodebaseInterpreter
                    from agents.tools.gateway import GatewayAPIClient

                    project_root = os.path.dirname(os.path.dirname(__file__))

                    # Reuse or create interpreter
                    if "rag_interpreter" not in st.session_state or st.session_state.rag_interpreter is None:
                        ci_config_path2 = os.path.join(project_root, "code_interpreter_config.json")
                        ci_id2 = None
                        if os.path.exists(ci_config_path2):
                            with open(ci_config_path2) as f:
                                ci_id2 = json.load(f).get("code_interpreter_id")
                        interpreter = CodebaseInterpreter(region=region, code_interpreter_id=ci_id2)
                        interpreter.start_session(repo_url=repo_url, branch="main")
                        st.session_state.rag_interpreter = interpreter
                    else:
                        interpreter = st.session_state.rag_interpreter

                    gw_config_path2 = os.path.join(project_root, "gateway_config.json")
                    gateway = GatewayAPIClient(gateway_config_path=gw_config_path2)
                    gateway.connect()

                    # Enhanced prompt with RAG context
                    enhanced_prompt = f"""Based on semantic search, these are the most relevant code sections:

{chr(10).join(context_parts[:3])}

Now, using the full codebase at /tmp/code, answer this question thoroughly. 
Read the complete files referenced above (not just the snippets) and follow any imports or references to other files.

Question: {rag_prompt}"""

                    deps = AgentDeps(interpreter=interpreter, gateway=gateway)
                    result = agent.run_sync(enhanced_prompt, deps=deps)
                    gateway.disconnect()

                    st.markdown(result.output or "*(No response)*")

                except Exception as e:
                    st.error(f"Error: {str(e)}")
                    if "rag_interpreter" in st.session_state:
                        st.session_state.rag_interpreter = None

    elif rag_prompt and not kb_config:
        st.warning("Please set up the Knowledge Base first: `python infra/setup_knowledge_base.py`")

with tab3:
    st.subheader("💾 AgentCore Memory — Persistent Context Across Sessions")
    st.markdown("""
    AgentCore Memory stores facts, preferences, and session summaries so the agent 
    remembers context even after the session ends. Like a developer's notebook that persists.
    """)

    # Load memory config
    memory_config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "memory_config.json")
    memory_config = None
    if os.path.exists(memory_config_path):
        with open(memory_config_path) as f:
            memory_config = json.load(f)
        st.success(f"✅ Memory connected: `{memory_config['memory_id']}`")
        st.markdown(f"**Strategies:** {', '.join(memory_config.get('strategies', []))}")
    else:
        st.info("ℹ️ Memory not set up yet. Run: `python infra/setup_memory.py`")

    st.markdown("---")

    if memory_config:
        st.markdown("### 🔍 Retrieve from Memory")
        st.markdown("The agent automatically stores every conversation from the **💬 Chat** tab. Search what it remembers:")

        col_r1, col_r2 = st.columns(2)
        with col_r1:
            namespace = st.selectbox("Search in:", [
                "/facts/demo-user/",
                "/prefs/demo-user/",
            ], key="mem_ns")
        
        # Dynamic placeholder based on namespace
        if "facts" in namespace:
            default_query = "What does the agent know about this developer?"
        else:
            default_query = "What are this developer's preferences?"

        retrieve_query = st.text_input("Search memory for:", value=default_query, key="mem_query")

        with col_r2:
            st.markdown("")
            st.markdown("")
            retrieve_btn = st.button("🔍 Retrieve", key="retrieve_mem")

        if retrieve_btn:
            with st.spinner("Searching memory..."):
                try:
                    data_client = boto3.client("bedrock-agentcore", region_name=region)
                    response = data_client.retrieve_memory_records(
                        memoryId=memory_config["memory_id"],
                        namespacePath=namespace,
                        searchCriteria={"searchQuery": retrieve_query, "topK": 5}
                    )
                    records = response.get("memoryRecordSummaries", response.get("memoryRecords", []))
                    if records:
                        st.success(f"**Found {len(records)} memory records:**")
                        for i, record in enumerate(records):
                            content = record.get("content", {})
                            # Handle both text format and JSON format
                            if isinstance(content, dict) and "text" in content:
                                text = content["text"]
                                # If it's JSON with context field, extract the English part
                                if text.startswith("{") or text.startswith("["):
                                    try:
                                        import json as _json
                                        parsed = _json.loads(text)
                                        if isinstance(parsed, dict) and "context" in parsed:
                                            text = parsed["context"]
                                        elif isinstance(parsed, dict) and "preference" in parsed:
                                            text = parsed.get("context", parsed.get("preference", text))
                                    except:
                                        pass
                                score = record.get("score", "")
                                score_str = f" (relevance: {score:.2f})" if score else ""
                                st.markdown(f"**{i+1}.{score_str}** {text}")
                            else:
                                score = record.get("score", "")
                                score_str = f" (relevance: {score:.2f})" if score else ""
                                st.markdown(f"**{i+1}.{score_str}** {str(content)[:200]}")
                    else:
                        st.info("No memories extracted yet. Ask a few questions in the Chat tab, wait 1-2 minutes for extraction, then try again.")
                except Exception as e:
                    st.error(f"Error: {e}")

        st.markdown("---")
        st.markdown("""
        ### How It Works
        
        ```
        💬 Chat tab: You ask questions
              │
              ▼ (automatic, every message)
        AgentCore Memory: CreateEvent API
              │
              ▼ (async, ~30-60 seconds)
        Strategies extract:
            ├── Facts: "User asked about auth module"
            ├── Preferences: "Prefers Python, interested in security"  
            └── Summary: "Session about codebase structure and auth"
              │
              ▼
        💾 Memory tab: Retrieve shows what agent remembers
        ```
        
        **Key point:** Close the browser, come back tomorrow — the agent still 
        knows your preferences and what you discussed.
        """)

with tab4:
    st.subheader("How It Works")
    st.markdown("""
    ### AgentCore Components Used
    """)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("""
        **🖥️ Runtime**  
        Hosts the agent. Serverless, auto-scales, isolated microVMs.
        Full bash/shell access (grep, find, git).
        """)
    with col2:
        st.markdown("""
        **🔧 Code Interpreter**  
        Sandboxed Python execution. Downloads repo, runs analysis scripts.
        Safe for untrusted generated code.
        """)
    with col3:
        st.markdown("""
        **🌐 Gateway**  
        OpenAPI spec → MCP tools. Agent calls your REST APIs by name.
        Auth (IAM/OAuth/API key) handled automatically.
        """)

    col4, col5, col6 = st.columns(3)
    with col4:
        st.markdown("""
        **🧠 Knowledge Base**  
        Semantic search over codebase. Finds relevant files by meaning.
        Agentic RAG: search → read full files → reason.
        """)
    with col5:
        st.markdown("""
        **💾 Memory**  
        Persists facts and preferences across sessions.
        Agent gets smarter over time.
        """)
    with col6:
        st.markdown("""
        **🔐 Identity**  
        Secure credential storage. GitHub PAT, API keys, OAuth tokens.
        Agent retrieves at runtime — no secrets in code.
        """)

    st.markdown("---")
    st.markdown("### Architecture Diagram")
    st.markdown("""
    ```
    ┌──────────────────────────────────────────────────────────────────────┐
    │                      AgentCore Runtime                                │
    │              (Strands / Pydantic AI orchestrator)                     │
    │                                                                      │
    │  ┌─────────────────┐  ┌──────────────────┐  ┌────────────────────┐  │
    │  │ Code Interpreter │  │ Gateway (OpenAPI)│  │ Knowledge Base     │  │
    │  │                  │  │                  │  │                    │  │
    │  │ • Python sandbox │  │ • listUsers      │  │ • Semantic search  │  │
    │  │ • Read/write     │  │ • getOrder       │  │ • Find relevant    │  │
    │  │ • Analysis       │  │ • createUser     │  │   files by meaning │  │
    │  └────────┬─────────┘  └────────┬─────────┘  └─────────┬──────────┘  │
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
    """)

    st.markdown("### Data Flow")
    st.markdown("""
    1. **User asks a question** → agent on Runtime receives it
    2. **Agent reasons** → decides which tools to use (LLM chooses)
    3. **Semantic search** (Knowledge Base) → finds relevant files
    4. **Read full files** (Code Interpreter / EFS mount) → gets complete context
    5. **Call APIs** (Gateway) → gets live data if needed
    6. **Store to Memory** → remembers facts for next session
    7. **Respond** → comprehensive answer with code references
    """)

with tab1:
    # Chat interface
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "session_id" not in st.session_state:
        st.session_state.session_id = None
    if "memory_session_id" not in st.session_state:
        st.session_state.memory_session_id = f"chat_{int(time.time())}"

    # Display chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Suggested prompts
    if not st.session_state.messages:
        st.markdown("### Try asking:")
        st.markdown("**📁 Code Interpreter (codebase analysis):**")
        suggestions = [
            "What is the project structure? List the main modules.",
            "Find all Python files that import torch",
            "What inference engines are in the 02-engines directory?",
            "Read the README.md and summarize it",
        ]
        cols = st.columns(2)
        for i, suggestion in enumerate(suggestions):
            with cols[i % 2]:
                if st.button(f"🔍 {suggestion[:50]}...", key=f"suggest_{i}"):
                    st.session_state.pending_prompt = suggestion
                    st.rerun()

        st.markdown("**🌐 Gateway (REST API calls):**")
        api_suggestions = [
            "Get the list of all active users from the API",
            "What is the payment status for pay_001?",
            "Get all pending orders from the API",
            "Login as admin@company.com and validate the token",
        ]
        api_cols = st.columns(2)
        for i, suggestion in enumerate(api_suggestions):
            with api_cols[i % 2]:
                if st.button(f"🌐 {suggestion[:50]}...", key=f"api_suggest_{i}"):
                    st.session_state.pending_prompt = suggestion
                    st.rerun()

        st.markdown("**🔗 Both (Code + API together):**")
        both_suggestions = [
            "Get active users from the API, then search the codebase for auth middleware",
            "Check payment pay_002 status, then find the payment processing code",
        ]
        both_cols = st.columns(2)
        for i, suggestion in enumerate(both_suggestions):
            with both_cols[i % 2]:
                if st.button(f"⚡ {suggestion[:50]}...", key=f"both_suggest_{i}"):
                    st.session_state.pending_prompt = suggestion
                    st.rerun()

    # Handle pending prompt from suggestions
    pending = st.session_state.pop("pending_prompt", None)

    # Chat input
    prompt = st.chat_input("Ask about the codebase...") or pending

    if prompt:
        # Add user message
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # Call agent using Code Interpreter + Gateway (avoids Runtime cold start)
        with st.chat_message("assistant"):
            with st.spinner("🤔 Analyzing codebase..."):
                try:
                    import sys
                    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
                    from agents.agent import agent, AgentDeps
                    from agents.tools.code_interpreter import CodebaseInterpreter
                    from agents.tools.gateway import GatewayAPIClient

                    project_root = os.path.dirname(os.path.dirname(__file__))

                    # Setup Code Interpreter (reuse session if possible)
                    if "interpreter" not in st.session_state or st.session_state.interpreter is None:
                        ci_config_path = os.path.join(project_root, "code_interpreter_config.json")
                        ci_id = None
                        if os.path.exists(ci_config_path):
                            with open(ci_config_path) as f:
                                ci_id = json.load(f).get("code_interpreter_id")

                        interpreter = CodebaseInterpreter(region=region, code_interpreter_id=ci_id)
                        interpreter.start_session(repo_url=repo_url, branch="main")
                        st.session_state.interpreter = interpreter
                    else:
                        interpreter = st.session_state.interpreter

                    # Setup Gateway
                    gw_config_path = os.path.join(project_root, "gateway_config.json")
                    gateway = GatewayAPIClient(gateway_config_path=gw_config_path)
                    gateway.connect()

                    # Run agent
                    deps = AgentDeps(interpreter=interpreter, gateway=gateway)
                    result = agent.run_sync(prompt, deps=deps)

                    full_response = result.output or "*(No response)*"
                    gateway.disconnect()

                    st.markdown(full_response)
                    st.session_state.messages.append({"role": "assistant", "content": full_response})

                    # Store conversation in AgentCore Memory (if configured)
                    mem_config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "memory_config.json")
                    if os.path.exists(mem_config_path):
                        try:
                            from datetime import datetime
                            with open(mem_config_path) as f:
                                mem_cfg = json.load(f)
                            mem_client = boto3.client("bedrock-agentcore", region_name=region)
                            mem_client.create_event(
                                memoryId=mem_cfg["memory_id"],
                                actorId="demo-user",
                                sessionId=st.session_state.get("memory_session_id", f"session_{int(time.time())}"),
                                eventTimestamp=datetime.now(),
                                payload=[
                                    {"conversational": {"content": {"text": prompt}, "role": "USER"}},
                                    {"conversational": {"content": {"text": full_response[:5000]}, "role": "ASSISTANT"}},
                                ]
                            )
                        except Exception:
                            pass  # Don't break chat if memory fails

                except Exception as e:
                    st.error(f"Error: {str(e)}")
                    st.session_state.interpreter = None

    # Reset button
    if st.session_state.messages:
        if st.button("🗑️ Clear Chat"):
            st.session_state.messages = []
            st.session_state.session_id = None
            st.rerun()
