"""Pydantic AI agent with Code Interpreter + Gateway tools."""

from pydantic_ai import Agent, RunContext
from pydantic_ai.models.bedrock import BedrockConverseModel
from dataclasses import dataclass
from agents.tools.code_interpreter import CodebaseInterpreter
from agents.tools.gateway import GatewayAPIClient


@dataclass
class AgentDeps:
    """Dependencies injected into the agent at runtime."""

    interpreter: CodebaseInterpreter  # Code Interpreter (Python sandbox + cloned repo)
    gateway: GatewayAPIClient         # Gateway (REST API calls via MCP)


# The main agent — uses both tools
agent = Agent(
    BedrockConverseModel("us.anthropic.claude-sonnet-4-20250514-v1:0"),
    deps_type=AgentDeps,
    instructions="""\
You are a senior developer assistant with access to a large monolithic codebase
and the application's live backend REST APIs.

You have TWO tools:

1. **execute_code** — Execute Python code in a sandbox where the full codebase is
   cloned at /tmp/code. Use for:
   - Searching files: use os.walk + string matching (grep not available)
   - Reading files: open("/tmp/code/path/to/file.py").read()
   - AST analysis: import ast; ast.parse(code)
   - Listing dirs: os.listdir("/tmp/code/subdir")
   - Generating reports, counting lines, finding patterns

2. **call_api** — Call backend REST APIs through AgentCore Gateway. Use for:
   - Getting live data: call_api("listUsers", {"status": "active"})
   - Testing endpoints: call_api("loginUser", {"email": "...", "password": "..."})
   - Creating resources: call_api("createOrder", {"user_id": "...", "items": [...]})
   Available operations: listUsers, getUser, createUser, listOrders, getOrder,
   createOrder, loginUser, validateToken, getPaymentStatus

**COMBINE BOTH** when you need to verify that code matches runtime behavior.
Example: Read the auth middleware code → then call the API to confirm it enforces access.

Always explain what you find clearly and concisely.
""",
)


@agent.tool
async def execute_code(ctx: RunContext[AgentDeps], python_code: str) -> str:
    """Execute Python in the Code Interpreter sandbox.

    The full repo is available at /tmp/code.
    You can use: os, ast, json, re, collections, pathlib, etc.
    Use os.walk() for searching files. Use open() to read files.
    Note: subprocess/shell commands are NOT available. Use pure Python only.
    """
    return ctx.deps.interpreter.execute(python_code)


@agent.tool
async def call_api(ctx: RunContext[AgentDeps], operation: str, params: dict = None) -> str:
    """Call a backend REST API through AgentCore Gateway.

    Args:
        operation: API operation name from the OpenAPI spec.
            Available: listUsers, getUser, createUser, listOrders,
            getOrder, createOrder, loginUser, validateToken, getPaymentStatus
        params: Parameters for the API call (query params, path params, or body fields).
    """
    if params is None:
        params = {}
    return ctx.deps.gateway.call(operation, params)
