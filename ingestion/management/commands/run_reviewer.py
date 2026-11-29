
from django.core.management.base import BaseCommand
from django.conf import settings
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    MessageHandler,
    filters,
)

from ingestion.services.bot_service import (
    handle_operator_button_click,
    handle_incoming_text,
)


class Command(BaseCommand):
    help = "Runs the Telegram reviewer bot"

    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS("Starting Telegram Reviewer listener...")
        )

        app = Application.builder().token(
            settings.TELEGRAM_BOT_TOKEN
        ).build()

        # Handles Approve, Schedule, Reject, and Edit buttons.
        app.add_handler(
            CallbackQueryHandler(handle_operator_button_click)
        )

        # Handles admin text messages, including URLs and draft edits.
        app.add_handler(
            MessageHandler(
                filters.TEXT & ~filters.COMMAND,
                handle_incoming_text
            )
        )

        # Keeps the bot listening for Telegram updates.
        app.run_polling()
