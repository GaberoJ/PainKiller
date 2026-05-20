# services/mcp-server/src/main.py

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager
import uvicorn

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sse_starlette.sse import EventSourceResponse
from src.mcp_handler import MCPHandler
from src.game_client import GameClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Глобальное состояние
game_client = None
mcp_handler = None
sessions = {}  # session_id -> queue (для SSE)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global game_client, mcp_handler
    logger.info("Starting MCP server...")
    game_client = GameClient()
    mcp_handler = MCPHandler(game_client)
    yield
    logger.info("Shutting down MCP server...")
    await game_client.close()


app = FastAPI(lifespan=lifespan)


@app.get("/sse")
async def sse_endpoint(request: Request):
    session_id = str(uuid.uuid4())
    queue = asyncio.Queue()
    sessions[session_id] = queue

    logger.info(f"SSE session created: {session_id}")

    async def event_generator():
        try:
            # Отправляем endpoint для POST /messages
            yield {
                "event": "endpoint",
                "data": f"/messages?sessionId={session_id}"
            }

            while True:
                if await request.is_disconnected():
                    break
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=1.0)
                    yield message
                except asyncio.TimeoutError:
                    continue
        finally:
            sessions.pop(session_id, None)
            logger.info(f"SSE session closed: {session_id}")

    return EventSourceResponse(event_generator())


@app.post("/messages")
async def messages_endpoint(request: Request):
    body = await request.json()
    session_id = request.query_params.get("sessionId")

    if not session_id or session_id not in sessions:
        return JSONResponse(
            status_code=400,
            content={"error": "Invalid or missing sessionId"}
        )

    logger.info(f"Received message for session {session_id}: {body.get('method')}")

    # Обрабатываем запрос через MCPHandler
    response = await mcp_handler.handle_request(body)

    # Отправляем ответ через SSE
    if session_id in sessions:
        await sessions[session_id].put({
            "event": "message",
            "data": response
        })

    return {"status": "ok"}


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=5001)