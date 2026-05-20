import os
import asyncio
import logging
import random

from dotenv import load_dotenv

from mcp_client import MCPClient
from llm_client import create_llm_client
from agent_loop import AgentLoop

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

logger = logging.getLogger(__name__)


async def main():
    await asyncio.sleep(5)

    provider = os.getenv("LLM_PROVIDER", "dummy")

    max_steps = int(os.getenv("MAX_STEPS", 20))
    max_tokens = int(os.getenv("MAX_TOKENS", 5000))

    retry_attempts = int(
        os.getenv("RETRY_ATTEMPTS", 2)
    )

    retry_backoff = float(
        os.getenv("RETRY_BACKOFF", 1.0)
    )

    seed = int(os.getenv("SEED", 42))

    random.seed(seed)

    mcp_server_url = os.getenv(
        "MCP_SERVER_URL",
        "http://mcp-server:5001"
    )

    logger.info(
        f"Starting agent-runner with provider={provider}"
    )

    mcp_client = MCPClient(mcp_server_url)

    await mcp_client.connect()

    await mcp_client.initialize()

    tools = await mcp_client.list_tools()

    logger.info(f"Available tools: {tools}")

    llm_client = create_llm_client(provider)

    agent = AgentLoop(
        mcp_client=mcp_client,
        llm_client=llm_client,
        max_steps=max_steps,
        max_tokens=max_tokens,
        retry_attempts=retry_attempts,
        retry_backoff=retry_backoff,
    )

    await agent.run()

    await mcp_client.close()

    logger.info("Agent finished work")

    while True:
        await asyncio.sleep(3600)


if __name__ == "__main__":
    asyncio.run(main())