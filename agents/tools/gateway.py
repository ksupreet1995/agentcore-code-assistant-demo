"""AgentCore Gateway tool — calls backend REST APIs via MCP."""

import json
import boto3
from strands.tools.mcp.mcp_client import MCPClient
from mcp.client.streamable_http import streamablehttp_client
from bedrock_agentcore_starter_toolkit.operations.gateway.client import (
    GatewayClient as GWSetupClient,
)


class GatewayAPIClient:
    """Calls backend REST APIs through AgentCore Gateway (real MCP connection).

    Gateway has the OpenAPI spec loaded — each operationId is a callable tool.
    Gateway handles auth (OAuth/IAM/API key) on egress automatically.

    Usage:
        gateway = GatewayAPIClient("gateway_config.json")
        tools = gateway.connect()
        result = gateway.call("listUsers", {"status": "active"})
        gateway.disconnect()
    """

    def __init__(self, gateway_config_path: str = "gateway_config.json"):
        with open(gateway_config_path) as f:
            self.config = json.load(f)

        self.gateway_url = self.config["gateway_url"]
        self.region = self.config["region"]
        self.client_info = self.config["client_info"]
        self._mcp_client = None
        self._tools = None

    def connect(self) -> list[str]:
        """Establish MCP connection to Gateway. Returns list of tool names."""
        # Get OAuth access token from Cognito
        setup_client = GWSetupClient(region_name=self.region)
        access_token = setup_client.get_access_token_for_cognito(self.client_info)

        # Create MCP client connected to Gateway
        self._mcp_client = MCPClient(
            lambda: streamablehttp_client(
                self.gateway_url,
                headers={"Authorization": f"Bearer {access_token}"},
            )
        )
        self._mcp_client.__enter__()

        # Discover available tools
        self._tools = self._list_all_tools()
        return [t.tool_name for t in self._tools]

    def _list_all_tools(self):
        """Get all tools with pagination support."""
        tools = []
        pagination_token = None
        while True:
            batch = self._mcp_client.list_tools_sync(
                pagination_token=pagination_token
            )
            tools.extend(batch)
            if batch.pagination_token is None:
                break
            pagination_token = batch.pagination_token
        return tools

    def call(self, operation: str, params: dict = None) -> str:
        """Call an API operation through Gateway.

        Args:
            operation: The operationId from the OpenAPI spec
                       (e.g., "listUsers", "getOrder", "loginUser")
            params: Parameters to pass to the operation.

        Returns:
            String representation of the API response.
        """
        if params is None:
            params = {}

        # The tool names from Gateway have prefix "MonolithAPIs___"
        # Try both with and without prefix
        tool_name = operation
        if self._tools:
            # Find the actual tool name (may have prefix)
            for t in self._tools:
                if t.tool_name.endswith(f"___{operation}") or t.tool_name == operation:
                    tool_name = t.tool_name
                    break

        # Use httpx to call Gateway MCP endpoint directly (avoids strands MCPClient bug)
        import httpx
        from bedrock_agentcore_starter_toolkit.operations.gateway.client import GatewayClient as GWSetupClient

        setup_client = GWSetupClient(region_name=self.region)
        access_token = setup_client.get_access_token_for_cognito(self.client_info)

        # MCP tool/call via JSON-RPC
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": params
            }
        }

        try:
            with httpx.Client(timeout=30) as client:
                response = client.post(
                    self.gateway_url,
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json",
                    }
                )
                result = response.json()
                if "result" in result:
                    content = result["result"].get("content", [])
                    texts = [c.get("text", "") for c in content if "text" in c]
                    return "\n".join(texts) if texts else str(result["result"])
                elif "error" in result:
                    return f"API Error: {result['error']}"
                return str(result)
        except Exception as e:
            return f"Gateway call failed: {str(e)}"

    def disconnect(self):
        """Close the MCP connection."""
        if self._mcp_client:
            self._mcp_client.__exit__(None, None, None)
            self._mcp_client = None

    def get_available_operations(self) -> list[str]:
        """Return list of available API operations."""
        if self._tools:
            return [t.tool_name for t in self._tools]
        return []
