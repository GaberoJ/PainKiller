import json
import uuid
import asyncio
import httpx
import logging
import os

logger = logging.getLogger(__name__)


MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://mcp-server:5001")

class MCPClient:
    def __init__(self, base_url: str = MCP_SERVER_URL):
        self.base_url = base_url.rstrip("/")

        self.sse_url = f"{self.base_url}/sse"
        self.messages_url = f"{self.base_url}/messages"

        self.client = httpx.AsyncClient(timeout=30.0)

        self.session_id = None

        self.sse_response = None
        self.sse_task = None

        self.pending_responses = asyncio.Queue()

    async def connect(self):
        logger.info(f"Connecting to MCP SSE: {self.sse_url}")

        self.sse_response = self.client.stream(
            "GET",
            self.sse_url
        )

        response = await self.sse_response.__aenter__()

        logger.info("Connected to MCP server SSE stream")

        self.sse_task = asyncio.create_task(
            self._listen_sse(response)
        )

        while self.session_id is None:
            await asyncio.sleep(0.1)

    async def _listen_sse(self, response):
        async for line in response.aiter_lines():

            if not line.startswith("data:"):
                continue

            data = line.replace("data:", "").strip()

            # первое сообщение:
            # /messages?sessionId=...
            if "sessionId=" in data:
                self.session_id = data.split("sessionId=")[1]

                logger.info(
                    f"Received session_id: {self.session_id}"
                )

                continue

            # остальные сообщения = JSON-RPC responses
            try:
                payload = eval(data)

                await self.pending_responses.put(payload)

            except Exception as e:
                logger.error(f"Failed to parse SSE data: {e}")

    async def _send_request(self, payload):
        response = await self.client.post(
            f"{self.messages_url}?sessionId={self.session_id}",
            json=payload
        )

        response.raise_for_status()

        result = await self.pending_responses.get()

        return result

    async def initialize(self):
        payload = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "initialize",
            "params": {}
        }

        result = await self._send_request(payload)

        logger.info(f"Initialize result: {result}")

        return result

    async def list_tools(self):
        payload = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "tools/list",
            "params": {}
        }

        result = await self._send_request(payload)

        logger.info(f"Tools list: {result}")

        return result

    async def call_tool(self, name: str, arguments: dict):
        payload = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "tools/call",
            "params": {
                "name": name,
                "arguments": arguments
            }
        }

        result = await self._send_request(payload)

        return result

    async def close(self):
        if self.sse_task:
            self.sse_task.cancel()

        if self.sse_response:
            await self.sse_response.__aexit__(None, None, None)

        await self.client.aclose()