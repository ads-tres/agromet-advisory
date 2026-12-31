"""A stand-in for Telegram: made-up updates go in, and what the bot sends is remembered."""

import json
from itertools import count

from asgiref.sync import async_to_sync
from telegram import Update
from telegram.request import BaseRequest

from telegram_bot.bot import build

PHOTO = b"\xff\xd8\xff not really a photo"
TOKEN = "1:made-up"
numbers = count(1)


class FakeServer(BaseRequest):
    def __init__(self, blocked: set[int] | None = None):
        self.calls: list[tuple[str, dict]] = []
        self.blocked = blocked or set()  # chats that can't be reached

    @property
    def read_timeout(self):
        return 1

    async def initialize(self):
        pass

    async def shutdown(self):
        pass

    async def do_request(self, url, method, request_data=None, *args, **kwargs):
        name = url.rsplit("/", 1)[-1]
        if name == "photo.jpg":
            return 200, PHOTO
        sent = dict(request_data.parameters) if request_data else {}
        self.calls.append((name, sent))
        if sent.get("chat_id") in self.blocked:
            problem = {"ok": False, "error_code": 403, "description": "Forbidden: bot was blocked"}
            return 403, json.dumps(problem).encode()
        result = True
        if name == "getMe":
            result = {"id": 1, "is_bot": True, "first_name": "Bot", "username": "agromet_bot"}
        elif name == "getFile":
            result = {"file_id": "f", "file_unique_id": "u", "file_path": "photo.jpg"}
        elif name.startswith("send"):
            chat = {"id": sent["chat_id"], "type": "private"}
            result = {"message_id": next(numbers), "date": 1, "chat": chat}
        return 200, json.dumps({"ok": True, "result": result}).encode()


class Phone:
    """A person with Telegram. Every step gives back the bot's answers as texts."""

    def __init__(self, user_id: int = 555):
        self.user_id = user_id
        self.server = FakeServer()
        self.buttons: dict[str, str] = {}

    def write(self, text: str, chat: str = "private") -> list[str]:
        return self._message({"text": text}, chat)

    def send_photo(self) -> list[str]:
        size = {"file_id": "f", "file_unique_id": "u", "width": 90, "height": 90}
        return self._message({"photo": [size]})

    def share_place(self, latitude: float, longitude: float) -> list[str]:
        return self._message({"location": {"latitude": latitude, "longitude": longitude}})

    def press(self, label: str, data: str | None = None) -> list[str]:
        """Press a button by its words. With data, a button from an older question."""
        data = data or self.buttons[label]
        query = {"id": "q", "from": self._person(), "chat_instance": "c", "data": data}
        return self._run({"callback_query": query})

    def _person(self) -> dict:
        return {"id": self.user_id, "is_bot": False, "first_name": "A"}

    def _message(self, content: dict, chat: str = "private") -> list[str]:
        message = {"message_id": next(numbers), "date": 1, "from": self._person()}
        message["chat"] = {"id": self.user_id if chat == "private" else -5, "type": chat}
        return self._run({"message": message | content})

    def _run(self, content: dict) -> list[str]:
        """Each step gets a new bot, as if the server had just been restarted."""
        self.server.calls.clear()

        async def process():
            async with build(TOKEN, self.server) as app:
                await app.process_update(
                    Update.de_json({"update_id": next(numbers)} | content, app.bot)
                )

        async_to_sync(process)()
        sent = [data for name, data in self.server.calls if name == "sendMessage"]
        for data in sent:
            markup = data.get("reply_markup") or {}
            if rows := markup.get("inline_keyboard"):
                self.buttons = {b["text"]: b["callback_data"] for row in rows for b in row}
        return [data["text"] for data in sent]

    def names(self) -> list[str]:
        """What the bot asked Telegram to do in the last step."""
        return [name for name, _ in self.server.calls if name != "getMe"]
