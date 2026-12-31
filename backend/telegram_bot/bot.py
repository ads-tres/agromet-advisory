"""Connects the conversations in flows.py to Telegram."""

import logging

from asgiref.sync import sync_to_async
from telegram import (
    Bot,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.error import TelegramError
from telegram.ext import Application, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from telegram.request import BaseRequest

from .flows import Event, Reply, handle

logger = logging.getLogger("agromet.telegram")
answer = sync_to_async(handle)


def build(token: str, request: BaseRequest | None = None) -> Application:
    builder = Application.builder().token(token)
    if request:
        builder = builder.request(request).get_updates_request(request)
    app = builder.build()
    # Only private chats: a group would show farmers' details to others.
    app.add_handler(
        MessageHandler(filters.ChatType.PRIVATE & ~filters.StatusUpdate.ALL, on_message)
    )
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_error_handler(on_error)
    return app


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    if message is None:  # an edited message
        return
    photo = None
    if message.photo:
        largest = await message.photo[-1].get_file()
        photo = bytes(await largest.download_as_bytearray())
    place = message.location
    event = Event(
        text=message.text or message.caption or "",
        photo=photo,
        location=(place.latitude, place.longitude) if place else None,
    )
    for reply in await answer(message.from_user.id, event):
        if reply.delete_theirs:
            try:
                await message.delete()
            except TelegramError:
                logger.warning("Couldn't delete a message with a phone number")
        await send(context.bot, message.chat_id, reply)


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    for reply in await answer(query.from_user.id, Event(button=query.data or "")):
        await send(context.bot, query.from_user.id, reply)


async def send(bot: Bot, chat_id: int, reply: Reply) -> None:
    if reply.voice:
        with reply.voice.open("rb") as file:
            await bot.send_audio(chat_id, file)
        return
    markup = None
    if reply.buttons:
        rows = [[InlineKeyboardButton(label, callback_data=data)] for label, data in reply.buttons]
        markup = InlineKeyboardMarkup(rows)
    elif reply.menu:
        rows = [reply.menu[i : i + 2] for i in range(0, len(reply.menu), 2)]
        markup = ReplyKeyboardMarkup(rows, resize_keyboard=True)
    await bot.send_message(chat_id, reply.text, reply_markup=markup)


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Not the update itself: it can hold a farmer's name.
    logger.error("The bot couldn't answer", exc_info=context.error)
