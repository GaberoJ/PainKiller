import ast
import json
import uuid
import asyncio
import httpx
import logging
import os
from urllib.parse import urlparse, urlunparse

logger = logging.getLogger(__name__)

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://mcp-server:5001")

class MCPClient:
    def __init__(self, base_url: str = MCP_SERVER_URL):
        """
        base_url can be either:
        - http://mcp-server:5001
        - http://mcp-server:5001?client_type=mob&mob_id=123

        Query params are preserved for /sse, but not for /messages.
        """
        parsed = urlparse(base_url)

        self.base_url = urlunparse(
            (
                parsed.scheme,
                parsed.netloc,
                parsed.path.rstrip("/"),
                parsed.params,
                "",
                parsed.fragment,
            )
        ).rstrip("/")

        self.query = parsed.query

        self.sse_url = f"{self.base_url}/sse"
        if self.query:
            self.sse_url = f"{self.sse_url}?{self.query}"

        self.messages_url = f"{self.base_url}/messages"
        self.client = httpx.AsyncClient(timeout=30.0)
        
        self.session_id = None
        self.sse_response = None
        self.sse_task = None
        
        self.pending_requests: dict[str, asyncio.Future] = {}

    async def connect(self):
        logger.info(f"Connecting to MCP SSE: {self.sse_url}")
        self.sse_response = self.client.stream("GET", self.sse_url)
        response = await self.sse_response.__aenter__()
        logger.info("Connected to MCP server SSE stream")

        self.sse_task = asyncio.create_task(self._listen_sse(response))

        while self.session_id is None:
            await asyncio.sleep(0.1)

    async def _listen_sse(self, response):
        async for line in response.aiter_lines():
            if not line.startswith("data:"):
                continue

            data = line.replace("data:", "").strip()

            if "sessionId=" in data:
                self.session_id = data.split("sessionId=")[1]
                logger.info(f"Received session_id: {self.session_id}")
                continue

            try:
                payload = None
                
                try:
                    payload = json.loads(data)
                except json.JSONDecodeError:
                    payload = ast.literal_eval(data)
                
                if isinstance(payload, dict):
                    request_id = payload.get("id")
                    if request_id and request_id in self.pending_requests:
                        future = self.pending_requests.pop(request_id)
                        if not future.done():
                            future.set_result(payload.get("result", payload))
                    else:
                        logger.warning(f"Received unexpected or orphaned message: {payload}")
                else:
                    logger.error(f"Parsed payload is not a dictionary: {payload}")

            except Exception as e:
                logger.error(f"Failed to parse SSE data: {e}. Data: {data}")

    async def _send_request(self, payload):
        request_id = payload["id"]

        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self.pending_requests[request_id] = future

        try:
            response = await self.client.post(
                f"{self.messages_url}?sessionId={self.session_id}",
                json=payload
            )
            response.raise_for_status()
        except Exception as e:
            self.pending_requests.pop(request_id, None)
            raise e

        try:
            result = await asyncio.wait_for(future, timeout=10.0)
            return result
        except asyncio.TimeoutError:
            self.pending_requests.pop(request_id, None)
            logger.error(f"Timeout waiting for response to request {request_id}")
            return None

    async def initialize(self):
        payload = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "initialize",
            "params": {}
        }
        return await self._send_request(payload)

    async def list_tools(self):
        payload = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "tools/list",
            "params": {}
        }
        return await self._send_request(payload)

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
        return await self._send_request(payload)

    async def close(self):
        if self.sse_task:
            self.sse_task.cancel()
        if self.sse_response:
            await self.sse_response.__aexit__(None, None, None)
        await self.client.aclose()