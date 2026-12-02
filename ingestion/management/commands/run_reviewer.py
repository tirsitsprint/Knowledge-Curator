
from django.core.management.base import BaseCommand
from django.conf import settings

from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from ingestion.services.bot_service import (
    handle_operator_button_click,
    handle_incoming_text,
)


# Responds when the administrator sends /start.
async def start_command(update, context):
    if not update.message or not update.effective_user:
        return

    sender_id = str(update.effective_user.id)
    admin_id = str(
        getattr(settings, "TELEGRAM_ADMIN_USER_ID", None)
        or settings.TELEGRAM_ADMIN_CHAT_ID
    )

    if sender_id != admin_id:
        await update.message.reply_text(
            "Unauthorized. This is a private curator bot."
        )
        return

    await update.message.reply_text(
        "Knowledge Curator is online!\n\n"
        "Send me a technical article URL to create a lesson."
    )


class Command(BaseCommand):
    help = "Runs the Telegram reviewer bot"

    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS(
                "Starting Telegram Reviewer listener..."
            )
        )

        app = (
            Application.builder()
            .token(settings.TELEGRAM_BOT_TOKEN)
            .build()
        )

        # Handles the /start command.
        app.add_handler(
            CommandHandler("start", start_command)
        )

        # Handles Approve, Schedule, Reject, and Edit buttons.
        app.add_handler(
            CallbackQueryHandler(handle_operator_button_click)
        )

        # Handles URLs and edited lesson messages.
        app.add_handler(
            MessageHandler(
                filters.TEXT & ~filters.COMMAND,
                handle_incoming_text,
            )
        )

        async def application_error_handler(update, context):
            import logging
            logging.getLogger(__name__).exception(
                "Telegram reviewer application error",
                exc_info=context.error,
            )

        app.add_error_handler(application_error_handler)

        # Keeps the bot listening for Telegram updates.
        app.run_polling()
