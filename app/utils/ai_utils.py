import logging
import os
from typing import Awaitable, Callable

from pydantic_ai.agent import AgentRunResult
from pydantic_ai.exceptions import ModelHTTPError

logger = logging.getLogger(__name__)

# Every cog shares one model so a provider retirement is a one-line change here
# rather than a hunt through ten call sites. OpenAI shuts models down on a
# published date and the endpoint starts returning 404 model_not_found that
# morning, which surfaces to users as a generic "something went wrong" reply.
# AI_MODEL overrides it without a code change when that happens again.
DEFAULT_MODEL = os.getenv("AI_MODEL") or "openai:gpt-5.4-nano"


def _http_error_msg(e: ModelHTTPError) -> str:
    if e.status_code == 429:
        return "I'm being rate limited right now.\nTry again later!"
    return f"Something went wrong on my end (HTTP {e.status_code}).\nTry again later!"


async def _noop(_: str) -> None:
    pass


async def run_agent(
    agent_call: Callable[[], Awaitable[AgentRunResult]],
    on_error: Callable[[str], Awaitable[None]] = _noop,
    *,
    model_name: str | None = None,
    cog_name: str | None = None,
) -> AgentRunResult | None:
    """Run a pydantic-ai agent call, invoking on_error with a user-facing message on failure.

    Pass model_name and cog_name to record token usage for the /token-usage command.
    Returns the result on success, or None if an error occurred.
    """
    try:
        result = await agent_call()
    except ModelHTTPError as e:
        logger.error("ModelHTTPError during agent run: %s", e)
        await on_error(_http_error_msg(e))
        return None
    except Exception as e:
        logger.error("Unexpected error during agent run: %s", e)
        await on_error("Something went wrong on my end.\nTry again later!")
        return None

    if model_name or cog_name:
        try:
            from utils.token_tracker import record_usage

            record_usage(model_name or "unknown", cog_name or "unknown", result.usage)
        except Exception:
            logger.debug("Failed to record token usage", exc_info=True)

    return result
