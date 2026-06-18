"""AgentCore Code Interpreter tool — clones git repo and executes Python."""

import boto3
import json
import time


class CodebaseInterpreter:
    """Wraps AgentCore Code Interpreter for codebase analysis.

    Usage:
        interpreter = CodebaseInterpreter(region="us-west-2")
        interpreter.start_session(repo_url="https://github.com/...", branch="main")
        result = interpreter.execute("print('hello')")
        interpreter.stop()
    """

    def __init__(self, region: str = "us-west-2", code_interpreter_id: str = None):
        self.region = region
        self.code_interpreter_id = code_interpreter_id
        self._control_client = boto3.client(
            "bedrock-agentcore-control", region_name=region
        )
        self._data_client = boto3.client(
            "bedrock-agentcore", region_name=region
        )
        self._session_id = None

    def _setup_session(self):
        """Start a Code Interpreter session without downloading a repo.
        Use this when you want to pull code from S3 or another source manually.
        """
        if not self.code_interpreter_id:
            self.code_interpreter_id = self._get_or_create_interpreter()

        response = self._data_client.start_code_interpreter_session(
            codeInterpreterIdentifier=self.code_interpreter_id,
            name=f"codebase-session-{int(time.time())}",
            sessionTimeoutSeconds=1800,
        )
        self._session_id = response["sessionId"]
        print(f"  Code Interpreter session started: {self._session_id}")

    def start_session(self, repo_url: str, branch: str = "main", token: str = None):
        """Start a Code Interpreter session and clone the repo into it."""
        # Create Code Interpreter if no ID provided
        if not self.code_interpreter_id:
            self.code_interpreter_id = self._get_or_create_interpreter()

        # Start session
        response = self._data_client.start_code_interpreter_session(
            codeInterpreterIdentifier=self.code_interpreter_id,
            name=f"codebase-session-{int(time.time())}",
            sessionTimeoutSeconds=1800,
        )
        self._session_id = response["sessionId"]
        print(f"  Code Interpreter session started: {self._session_id}")

        # Clone the repo
        auth_url = repo_url
        if token:
            auth_url = repo_url.replace(
                "https://", f"https://x-access-token:{token}@"
            )

        # Download repo as zip (git/shell tools not available in Code Interpreter)
        clone_result = self.execute(f"""
import os
import urllib.request
import zipfile
import shutil

zip_url = "{repo_url}/archive/refs/heads/{branch}.zip"
print(f"Downloading repo from {{zip_url}}...")
urllib.request.urlretrieve(zip_url, "/tmp/repo.zip")

with zipfile.ZipFile("/tmp/repo.zip", "r") as z:
    z.extractall("/tmp/repo_extract")

# GitHub zips have a top-level dir like "reponame-branch/"
extracted_dirs = os.listdir("/tmp/repo_extract")
src_dir = f"/tmp/repo_extract/{{extracted_dirs[0]}}" if extracted_dirs else "/tmp/repo_extract"

# Copy to /tmp/code (a writable location that persists in session)
code_dir = "/tmp/code"
if os.path.exists(code_dir):
    shutil.rmtree(code_dir)
shutil.copytree(src_dir, code_dir)

print(f"✓ Downloaded branch '{branch}' successfully")
print(f"Code at: {{code_dir}}")
print(f"\\nTop-level structure:")
for entry in sorted(os.listdir(code_dir))[:25]:
    if not entry.startswith("."):
        prefix = "📁" if os.path.isdir(f"{{code_dir}}/{{entry}}") else "📄"
        print(f"  {{prefix}} {{entry}}")
""")
        print(f"  {clone_result}")

    def execute(self, python_code: str) -> str:
        """Execute Python code in the Code Interpreter sandbox."""
        response = self._data_client.invoke_code_interpreter(
            codeInterpreterIdentifier=self.code_interpreter_id,
            sessionId=self._session_id,
            name="executeCode",
            arguments={"code": python_code, "language": "python"},
        )

        # Collect streamed output
        output_parts = []
        for event in response.get("stream", []):
            if "result" in event:
                result = event["result"]
                if isinstance(result, dict) and "content" in result:
                    for block in result["content"]:
                        if "text" in block:
                            output_parts.append(block["text"])
                elif isinstance(result, str):
                    output_parts.append(result)

        return "\n".join(output_parts) if output_parts else "(no output)"

    def stop(self):
        """Stop the Code Interpreter session."""
        if self._session_id and self.code_interpreter_id:
            try:
                self._data_client.stop_code_interpreter_session(
                    codeInterpreterIdentifier=self.code_interpreter_id,
                    sessionId=self._session_id,
                )
                print(f"  Code Interpreter session stopped.")
            except Exception as e:
                print(f"  Warning: could not stop session: {e}")

    def _get_or_create_interpreter(self) -> str:
        """Get existing or create a new Code Interpreter."""
        # List existing
        response = self._control_client.list_code_interpreters()
        interpreters = response.get("codeInterpreters", [])

        for ci in interpreters:
            if ci.get("status") == "READY":
                return ci["codeInterpreterId"]

        # Create new one with PUBLIC network (needed for git clone)
        response = self._control_client.create_code_interpreter(
            name=f"codebase-analyzer-{int(time.time())}",
            description="Code Interpreter for codebase analysis demo",
            networkConfiguration={"networkMode": "PUBLIC"},
        )
        ci_id = response["codeInterpreterId"]
        print(f"  Created Code Interpreter: {ci_id}")

        # Wait for it to be ready
        for _ in range(30):
            status = self._control_client.get_code_interpreter(
                codeInterpreterId=ci_id
            )["status"]
            if status == "READY":
                break
            time.sleep(2)

        return ci_id
