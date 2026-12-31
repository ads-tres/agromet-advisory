from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from telegram_bot.bot import build


class Command(BaseCommand):
    help = "Run the Telegram bot for development agents, until you stop it."

    def handle(self, *args, **options):
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError(
                "TELEGRAM_BOT_TOKEN isn't set. Create a bot with @BotFather on Telegram, "
                "put its token in .env, and start this again."
            )
        self.stdout.write("The bot is running. Press Ctrl+C to stop it.")
        build(settings.TELEGRAM_BOT_TOKEN).run_polling(
            allowed_updates=["message", "callback_query"]
        )
