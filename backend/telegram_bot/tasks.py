"""Tell development agents when their woreda's messages have been sent."""

import asyncio
import logging

from celery import shared_task
from django.conf import settings
from telegram import Bot
from telegram.error import TelegramError
from telegram.request import BaseRequest

from advisories.models import Batch, Message

from .bot import send
from .flows import Reply, describe
from .models import Agent

logger = logging.getLogger("agromet.telegram")


@shared_task(name="telegram_bot.tell_agents")
def tell_agents(batch_id: int) -> int:
    """Send a batch to the linked agents of its woredas. Does nothing without a token."""
    if not settings.TELEGRAM_BOT_TOKEN:
        return 0
    batch = Batch.objects.filter(pk=batch_id, status=Batch.Status.SENT).first()
    if batch is None:  # taken back by "setup_demo --start-over"
        return 0
    jobs: list[tuple[int, list[Reply]]] = []
    approved = batch.messages.filter(status=Message.Status.APPROVED)
    for message in approved.select_related("batch", "woreda"):
        agents = Agent.objects.filter(
            woreda=message.woreda, is_active=True, telegram_id__isnull=False
        )
        jobs += [(agent.telegram_id, describe(message, agent.language)) for agent in agents]
    return asyncio.run(_send_all(jobs)) if jobs else 0


async def _send_all(jobs: list[tuple[int, list[Reply]]], request: BaseRequest | None = None) -> int:
    done = 0
    async with Bot(settings.TELEGRAM_BOT_TOKEN, request=request or make_request()) as bot:
        for chat_id, replies in jobs:
            try:
                for reply in replies:
                    await send(bot, chat_id, reply)
                done += bool(replies)
            except TelegramError as problem:  # for example, the agent blocked the bot
                logger.warning("Couldn't reach an agent: %s", problem)
    return done


def make_request() -> BaseRequest | None:
    """Telegram's usual connection. Tests put their own here."""
    return None
