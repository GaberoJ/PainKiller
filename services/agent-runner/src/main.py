import os
import asyncio
import logging
import random
from contextlib import asynccontextmanager, suppress

from dotenv import load_dotenv
from fastapi import FastAPI
import uvicorn

from src.config import AgentConfig
from src.mcp_client import MCPClient
from src.llm_client import get_llm_provider
from src.agent_loop import AgentLoop
from src.mob_loop import MobLoop

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] [%(levelname)s] %(message)s"
)

logger = logging.getLogger(__name__)

mcp_client = None
llm_client = None
agent_loop = None
mob_loop = None
config = None
agent_task = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global mcp_client, llm_client, agent_loop, mob_loop, config, agent_task

    await asyncio.sleep(2)

    disable_player = os.getenv("DISABLE_PLAYER_AGENT", "false").lower() == "true"
    disable_mob = os.getenv("DISABLE_MOB_AGENT", "false").lower() == "true"

    logger.info(
        f"Player agent enabled={not disable_player}, "
        f"Mob agent enabled={not disable_mob}"
    )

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
        raise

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
        raise

    try:
        llm_client = get_llm_provider(
            config.llm_provider,
            openai_api_key=config.openai_api_key,
            openai_api_base=config.openai_api_base,
            gigachat_credentials=config.gigachat_credentials,
            llm_model=config.llm_model,
        )

        mob_llm_client = get_llm_provider(
            config.llm_provider,
            openai_api_key=config.openai_api_key,
            openai_api_base=config.openai_api_base,
            gigachat_credentials=config.gigachat_credentials,
            llm_model=config.llm_model,
            is_mob=True
        )
        
        logger.info(f"LLM provider: {llm_client.name}")
    except Exception as e:
        logger.error(f"LLM provider error: {e}")
        raise

    if not disable_player:
        agent_loop = AgentLoop(
            mcp_client=mcp_client,
            llm_client=llm_client,
            max_steps=config.max_steps,
            max_tokens=config.max_tokens,
            retry_attempts=config.retry_attempts,
            retry_backoff=config.retry_backoff,
        )

        agent_task = asyncio.create_task(agent_loop.run(), name="agent-loop")
        logger.info("Player AgentLoop started")

    if not disable_mob:
        mob_loop = MobLoop(
            mcp_client=mcp_client,
            llm_client=mob_llm_client,
            retry_attempts=config.retry_attempts,
            retry_backoff=config.retry_backoff,
        )

        logger.info("Mob agent enabled")
    else:
        mob_loop = None

    try:
        yield
    finally:
        if agent_task:
            agent_task.cancel()
            with suppress(asyncio.CancelledError):
                await agent_task
            logger.info("AgentLoop stopped")

        if mcp_client:
            await mcp_client.close()
            logger.info("MCP closed")


app = FastAPI(lifespan=lifespan)

@app.post("/mob-decide")
async def mob_decide(payload: dict):
    if mob_loop is None:
        return {"action": "attack"}
    
    try:
        return await mob_loop.run(payload)
    except Exception as e:
        logger.error(f"mob-decide error: {e}", exc_info=True)
        return {"action": "attack"}


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)