import asyncio
import logging

logger = logging.getLogger(__name__)


class AgentLoop:
    def __init__(
        self,
        mcp_client,
        llm_client,
        max_steps,
        max_tokens,
        retry_attempts,
        retry_backoff,
    ):
        self.mcp_client = mcp_client
        self.llm_client = llm_client

        self.max_steps = max_steps
        self.max_tokens = max_tokens

        self.retry_attempts = retry_attempts
        self.retry_backoff = retry_backoff

        self.steps = 0
        self.tokens = 0

    async def safe_call_tool(self, name, arguments):
        for attempt in range(1, self.retry_attempts + 1):
            try:
                return await self.mcp_client.call_tool(
                    name,
                    arguments
                )

            except Exception as e:
                logger.error(
                    f"Tool call failed "
                    f"(attempt {attempt}/{self.retry_attempts}): {e}"
                )

                if attempt < self.retry_attempts:
                    await asyncio.sleep(self.retry_backoff)

        logger.error(
            f"All retry attempts failed for tool '{name}'. "
            f"Skipping turn."
        )

        return None

    async def run(self):
        while (
            self.steps < self.max_steps
            and self.tokens < self.max_tokens
        ):
            state = await self.safe_call_tool(
                "get_player_state",
                {}
            )

            if state is None:
                self.steps += 1
                continue

            game_map = await self.safe_call_tool(
                "get_map",
                {}
            )

            if game_map is None:
                self.steps += 1
                continue

            action = self.llm_client.choose_action(
                state,
                game_map
            )

            tool_name = action["tool"]
            arguments = action["arguments"]

            result = await self.safe_call_tool(
                tool_name,
                arguments
            )

            logger.info(
                f"[STEP {self.steps + 1}] "
                f"tool_call={tool_name} "
                f"arguments={arguments} "
                f"tool_result={result}"
            )

            self.steps += 1

        logger.info("Budget exceeded")