import asyncio
import time

from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from telegram import Bot

from ingestion.models import CurriculumDraft


class Command(BaseCommand):
    help = "Automatically publishes approved lessons at scheduled times."

    def claim_due_draft(self, draft_id):
        with transaction.atomic():
            draft = (
                CurriculumDraft.objects.select_for_update()
                .get(id=draft_id)
            )
            if draft.status != CurriculumDraft.WorkflowStatus.APPROVED:
                return None
            draft.status = CurriculumDraft.WorkflowStatus.PUBLISHING
            draft.publication_error = ""
            draft.save(update_fields=["status", "publication_error"])
            return draft

    def restore_draft(self, draft_id, error_message):
        with transaction.atomic():
            draft = (
                CurriculumDraft.objects.select_for_update()
                .get(id=draft_id)
            )
            if draft.status == CurriculumDraft.WorkflowStatus.PUBLISHING:
                draft.status = CurriculumDraft.WorkflowStatus.APPROVED
                draft.publication_error = error_message[:4000]
                draft.save(update_fields=["status", "publication_error"])

    async def publish_due_lessons(self):
        due_ids = await sync_to_async(list)(
            CurriculumDraft.objects.filter(
                status=CurriculumDraft.WorkflowStatus.APPROVED,
                scheduled_at__lte=timezone.now(),
                scheduled_at__isnull=False,
            )
            .order_by("scheduled_at")
            .values_list("id", flat=True)[:5]
        )

        if not due_ids:
            return

        async with Bot(token=settings.TELEGRAM_BOT_TOKEN) as bot:
            for draft_id in due_ids:
                draft = await sync_to_async(self.claim_due_draft)(draft_id)
                if draft is None:
                    continue

                try:
                    message = await bot.send_message(
                        chat_id=settings.TELEGRAM_PUBLIC_CHANNEL_ID,
                        text=draft.final_post_text,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )

                    def mark_published():
                        with transaction.atomic():
                            current = (
                                CurriculumDraft.objects.select_for_update()
                                .get(id=draft.id)
                            )
                            if current.status == CurriculumDraft.WorkflowStatus.PUBLISHED:
                                return
                            current.status = CurriculumDraft.WorkflowStatus.PUBLISHED
                            current.published_at = timezone.now()
                            current.telegram_message_id = message.message_id
                            current.publication_error = ""
                            current.save(update_fields=[
                                "status",
                                "published_at",
                                "telegram_message_id",
                                "publication_error",
                            ])

                    await sync_to_async(mark_published)()
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"Published lesson #{draft.id}: {draft.concept_title}"
                        )
                    )
                except Exception as error:
                    await sync_to_async(self.restore_draft)(
                        draft.id,
                        f"{type(error).__name__}: {error}",
                    )
                    self.stderr.write(
                        self.style.ERROR(
                            f"Could not publish lesson #{draft.id}: "
                            f"{type(error).__name__}"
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
                self.stderr.write(
                    f"Scheduler error: {type(error).__name__}: {error}"
                )
            time.sleep(30)
