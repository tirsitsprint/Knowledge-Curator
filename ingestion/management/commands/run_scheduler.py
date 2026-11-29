
import asyncio
import time

from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone
from telegram import Bot

from ingestion.models import CurriculumDraft


class Command(BaseCommand):
    help = "Automatically publishes approved lessons at scheduled times."

    async def publish_due_lessons(self):
        # Find approved lessons whose publishing time has arrived.
        drafts = await sync_to_async(list)(
            CurriculumDraft.objects.filter(
                status=CurriculumDraft.WorkflowStatus.APPROVED,
                scheduled_at__lte=timezone.now(),
                scheduled_at__isnull=False,
            ).order_by("scheduled_at")[:5]
        )

        if not drafts:
            return

        # Open the Telegram bot connection.
        async with Bot(token=settings.TELEGRAM_BOT_TOKEN) as bot:

            for draft in drafts:
                try:
                    # Publish the lesson to the public Telegram channel.
                    await bot.send_message(
                        chat_id=settings.TELEGRAM_PUBLIC_CHANNEL_ID,
                        text=draft.final_post_text,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )

                    # Mark the lesson as published after successful delivery.
                    draft.status = CurriculumDraft.WorkflowStatus.PUBLISHED
                    await sync_to_async(draft.save)()

                    self.stdout.write(
                        self.style.SUCCESS(
                            f"Published lesson #{draft.id}: "
                            f"{draft.concept_title}"
                        )
                    )

                except Exception as error:
                    self.stderr.write(
                        self.style.ERROR(
                            f"Could not publish lesson #{draft.id}: {error}"
                        )
                    )

    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS("Knowledge Curator Scheduler started.")
        )

        self.stdout.write(
            "Publishing times: 9:00 AM and 3:00 PM (Addis Ababa)"
        )

        while True:
            try:
                asyncio.run(self.publish_due_lessons())

            except KeyboardInterrupt:
                self.stdout.write("Scheduler stopped.")
                break

            except Exception as error:
                self.stderr.write(f"Scheduler error: {error}")

            # Check for due lessons every 30 seconds.
            time.sleep(30)
