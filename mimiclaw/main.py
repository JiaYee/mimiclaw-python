"""Entry point (replaces mimi.c app_main)."""

import asyncio
import logging
import sys

from mimiclaw.agent.loop import init as agent_init, start as agent_start
from mimiclaw.bus import init as bus_init, pop_outbound
from mimiclaw.channels.terminal import start as terminal_start
from mimiclaw.config import CHAN_TERMINAL
from mimiclaw.cron.service import init as cron_init, start as cron_start
from mimiclaw.gateway.ws_server import send_to_client, start as ws_start
from mimiclaw.heartbeat.service import init as heartbeat_init, start as heartbeat_start
from mimiclaw.llm.proxy import init as llm_init
from mimiclaw.memory.session import init as session_init
from mimiclaw.memory.store import init as memory_init
from mimiclaw.skills.loader import init as skills_init
from mimiclaw.tools.registry import init as tools_init

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)


async def outbound_dispatcher() -> None:
    """Route outbound messages to terminal or WebSocket."""
    while True:
        msg = await pop_outbound(timeout=1.0)
        if msg is None:
            continue
        if msg.channel == CHAN_TERMINAL:
            print(msg.content, flush=True)
        else:
            try:
                await send_to_client(msg.chat_id, msg.content)
            except Exception as e:
                logger.warning("Failed to send to %s:%s: %s", msg.channel, msg.chat_id, e)


async def run() -> None:
    """Initialize and start all services."""
    logger.info("========================================")
    logger.info("  Mimiclaw - Python AI Agent")
    logger.info("========================================")

    bus_init()
    memory_init()
    skills_init()
    session_init()
    llm_init()
    tools_init()
    cron_init()
    heartbeat_init()
    agent_init()

    await agent_start()
    asyncio.create_task(outbound_dispatcher())
    await terminal_start()
    await ws_start()
    await cron_start()
    await heartbeat_start()

    logger.info("All services started!")

    # Keep running until interrupted
    try:
        while True:
            await asyncio.sleep(3600)
    except asyncio.CancelledError:
        pass


def main() -> None:
    """Entry point."""
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        logger.info("Interrupted")
    except EOFError:
        logger.info("EOF")


if __name__ == "__main__":
    main()
