"""AgentCore Runtime entrypoint — Codebase Analysis Agent.

This agent clones a git repo into the runtime environment and answers
questions about the code structure, patterns, and potential issues.
"""

from typing import Any
from strands import Agent, tool
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from model.load import load_model

app = BedrockAgentCoreApp()
log = app.logger

DEFAULT_SYSTEM_PROMPT = """
You are a senior developer assistant analyzing a large monolithic codebase.
The codebase has been downloaded to /tmp/code.

Use the available tools to:
- List directory contents
- Read specific files
- Search for patterns across the codebase
- Analyze code structure

Always provide clear, actionable insights with code references.
"""

tools = []


@tool
def list_directory(path: str = "/tmp/code") -> str:
    """List files and directories at the given path."""
    import os
    if not os.path.exists(path):
        return f"Path does not exist: {path}"
    entries = []
    for entry in sorted(os.listdir(path)):
        if entry.startswith("."):
            continue
        full = os.path.join(path, entry)
        prefix = "DIR " if os.path.isdir(full) else "FILE"
        entries.append(f"{prefix}  {entry}")
    return "\n".join(entries) if entries else "(empty directory)"


tools.append(list_directory)


@tool
def read_file(file_path: str) -> str:
    """Read the contents of a file from the codebase."""
    import os
    if not os.path.exists(file_path):
        return f"File not found: {file_path}"
    try:
        with open(file_path) as f:
            content = f.read()
        if len(content) > 8000:
            content = content[:8000] + "\n\n... (truncated, file is large)"
        return content
    except Exception as e:
        return f"Error reading file: {e}"


tools.append(read_file)


@tool
def search_files(pattern: str, directory: str = "/tmp/code", file_ext: str = ".py") -> str:
    """Search for a text pattern across files in the codebase.

    Args:
        pattern: Text to search for (case-insensitive).
        directory: Starting directory.
        file_ext: File extension filter (e.g., '.py', '.js').
    """
    import os
    results = []
    pattern_lower = pattern.lower()
    for root, dirs, files in os.walk(directory):
        # Skip hidden dirs
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fname in files:
            if file_ext and not fname.endswith(file_ext):
                continue
            fpath = os.path.join(root, fname)
            try:
                with open(fpath) as f:
                    for i, line in enumerate(f, 1):
                        if pattern_lower in line.lower():
                            rel_path = os.path.relpath(fpath, "/tmp/code")
                            results.append(f"{rel_path}:{i}: {line.rstrip()}")
                            if len(results) >= 50:
                                results.append("... (showing first 50 matches)")
                                return "\n".join(results)
            except (UnicodeDecodeError, PermissionError):
                continue
    return "\n".join(results) if results else f"No matches for '{pattern}'"


tools.append(search_files)


_agent = None


def get_or_create_agent():
    global _agent
    if _agent is None:
        _agent = Agent(
            model=load_model(),
            system_prompt=DEFAULT_SYSTEM_PROMPT,
            tools=tools,
        )
    return _agent


@app.entrypoint
async def invoke(payload, context):
    log.info("Invoking Codebase Analysis Agent...")

    # Download repo on first invocation if not already present
    import os
    if not os.path.exists("/tmp/code"):
        # Accept repo_url from payload OR environment variable OR use default
        repo_url = payload.get("repo_url", os.environ.get(
            "GIT_REPO_URL",
            "https://github.com/aws-samples/sagemaker-genai-hosting-examples"
        ))
        branch = payload.get("branch", os.environ.get("GIT_BRANCH", "main"))
        if repo_url:
            log.info(f"Downloading repo: {repo_url} (branch: {branch})")
            import urllib.request, zipfile, shutil
            zip_url = f"{repo_url}/archive/refs/heads/{branch}.zip"
            urllib.request.urlretrieve(zip_url, "/tmp/repo.zip")
            with zipfile.ZipFile("/tmp/repo.zip", "r") as z:
                z.extractall("/tmp/repo_extract")
            extracted = os.listdir("/tmp/repo_extract")
            if extracted:
                shutil.copytree(f"/tmp/repo_extract/{extracted[0]}", "/tmp/code")
            log.info("Repo downloaded successfully")
        else:
            log.warn("No GIT_REPO_URL set and no repo_url in payload")

    agent = get_or_create_agent()

    stream = agent.stream_async(payload.get("prompt", "What is in the codebase?"))

    async for event in stream:
        if "data" in event and isinstance(event["data"], str):
            yield event["data"]


if __name__ == "__main__":
    app.run()
