import os
import asyncio
import logging
import random

from dotenv import load_dotenv

from config import AgentConfig
from mcp_client import MCPClient
from llm_client import get_llm_provider
from agent_loop import AgentLoop

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] [%(levelname)s] %(message)s"
)

logger = logging.getLogger(__name__)


async def main():
    """Main entry point for the agent runner"""
    
    await asyncio.sleep(5)

    try:
        config = AgentConfig()
        config.validate()
        logger.info(
            f"Config loaded: "
            f"provider={config.llm_provider}, "
            f"max_steps={config.max_steps}, "
            f"max_tokens={config.max_tokens}"
        )
    except Exception as e:
        logger.error(f"Config error: {e}")
        return 1

    seed = int(os.getenv("SEED", 42))
    random.seed(seed)
    logger.info(f"Random seed: {seed}")

    try:
        mcp_client = MCPClient(config.mcp_server_url)
        await mcp_client.connect()
        await mcp_client.initialize()
        
        tools = await mcp_client.list_tools()
        logger.info(f"Available {len(tools)} tools from MCP server")
    except Exception as e:
        logger.error(f"MCP connection failed: {e}")
        return 1

    try:
        llm_client = get_llm_provider(
            config.llm_provider,
            openai_api_key=config.openai_api_key,
            llm_model=config.llm_model,
            yandex_api_key=config.yandex_api_key
        )
        logger.info(f"LLM provider: {llm_client.name}")
    except Exception as e:
        logger.error(f"LLM provider error: {e}")
        return 1

    try:
        agent = AgentLoop(
            mcp_client=mcp_client,
            llm_client=llm_client,
            max_steps=config.max_steps,
            max_tokens=config.max_tokens,
            retry_attempts=config.retry_attempts,
            retry_backoff=config.retry_backoff,
        )

        stats = await agent.run()

        logger.info("\n=== Game Statistics ===")
        logger.info(f"Victory: {stats.victory}")
        logger.info(f"Steps: {stats.steps}/{config.max_steps}")
        logger.info(f"Tokens used: {stats.tokens_used}/{config.max_tokens}")
        logger.info(f"Final HP: {stats.final_hp}")
        logger.info(f"Final Sin: {stats.final_sin}")
        logger.info(f"Errors: {stats.errors}")
        logger.info(f"Tool calls: {stats.tool_calls}")

        return 0 if stats.victory else 1

    except Exception as e:
        logger.error(f"Game error: {e}", exc_info=True)
        return 1

    finally:
        await mcp_client.close()
        logger.info("Agent finished work")

        while True:
            await asyncio.sleep(3600)


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)