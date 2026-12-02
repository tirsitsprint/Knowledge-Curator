
import re
from datetime import datetime, time, timedelta
from urllib.parse import urlparse
from django.conf import settings
from django.utils import timezone
from asgiref.sync import sync_to_async

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.ext import ContextTypes

from ..models import Source, ArchivedContent, CurriculumDraft
from .extractor import ExtractionService
from .synthesizer import PedagogicalSynthesizer


# Daily publishing times in the configured Django timezone.
PUBLISHING_TIMES = [
    time(9, 0),
    time(15, 0),
]


def is_configured_admin(update):
    if not update.effective_user:
        return False
    configured_admin = getattr(settings, "TELEGRAM_ADMIN_USER_ID", None)
    if not configured_admin:
        configured_admin = getattr(settings, "TELEGRAM_ADMIN_CHAT_ID", None)
    return bool(configured_admin) and str(update.effective_user.id) == str(configured_admin)


def get_next_publish_slot():
    """Find the next free 9 AM or 3 PM publishing slot."""
    now = timezone.localtime(timezone.now())
    local_tz = timezone.get_current_timezone()

    # Include slots already assigned to approved or published lessons.
    reserved_slots = set(
        CurriculumDraft.objects.filter(
            status__in=[
                CurriculumDraft.WorkflowStatus.APPROVED,
                CurriculumDraft.WorkflowStatus.PUBLISHING,
                CurriculumDraft.WorkflowStatus.PUBLISHED,
            ],
            scheduled_at__gte=timezone.now(),
        ).values_list("scheduled_at", flat=True)
    )

    # Check the next 30 days for an available slot.
    for day_offset in range(30):
        target_date = now.date() + timedelta(days=day_offset)

        for publish_time in PUBLISHING_TIMES:
            naive_slot = datetime.combine(target_date, publish_time)
            slot = timezone.make_aware(naive_slot, local_tz)

            if slot < now:
                continue

            if slot not in reserved_slots:
                return slot

    raise RuntimeError("No available publishing slot found.")


# ============================================================
# 1. SEND A DRAFT TO THE ADMIN FOR REVIEW
# ============================================================

class TelegramInterfaceService:

    @staticmethod
    async def dispatch_draft_for_review(draft):
        from telegram import Bot

        bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)

        keyboard = [
            [
                InlineKeyboardButton(
                    "✅ Approve & Queue",
                    callback_data=f"act_appr:{draft.id}"
                ),
                InlineKeyboardButton(
                    "🗑️ Reject",
                    callback_data=f"act_rejc:{draft.id}"
                ),
            ],
            [
                InlineKeyboardButton(
                    "✏️ Revise Message",
                    callback_data=f"act_edit:{draft.id}"
                )
            ],
        ]

        full_text = (
            f"📋 <b>[OPERATOR REVIEW: DRAFT #{draft.id}]</b>\n\n"
            f"{draft.final_post_text}"
        )

        message = await bot.send_message(
            chat_id=settings.TELEGRAM_ADMIN_CHAT_ID,
            text=full_text,
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard),
            disable_web_page_preview=True,
        )

        draft.admin_telegram_msg_id = message.message_id
        await sync_to_async(draft.save)()


# ============================================================
# 2. RECEIVE ARTICLE LINKS AND EDITED LESSONS
# ============================================================

async def handle_incoming_text(update, context):
    if not update.message or not update.effective_user:
        return

    if not is_configured_admin(update):
        await update.message.reply_text(
            "⛔ Unauthorized. This is a private curator bot."
        )
        return

    # Handle an administrator editing an existing lesson.
    editing_id = context.user_data.get("target_editing_draft_id")

    if editing_id:
        draft = await sync_to_async(
            CurriculumDraft.objects.get
        )(id=editing_id)

        draft.final_post_text = update.message.text_html
        draft.status = CurriculumDraft.WorkflowStatus.PENDING_REVIEW
        draft.scheduled_at = None

        await sync_to_async(draft.save)()

        del context.user_data["target_editing_draft_id"]

        await update.message.reply_text(
            "✅ Draft updated. Sending it for review again..."
        )

        await TelegramInterfaceService.dispatch_draft_for_review(draft)
        return

    # Find an article URL in the administrator's message.
    text = update.message.text or ""
    matched_urls = re.findall(r"https?://[^\s]+", text)

    if not matched_urls:
        await update.message.reply_text(
            "💡 Send me a technical article URL to create a lesson."
        )
        return

    target_url = ExtractionService.canonicalize_url(
        matched_urls[0].rstrip(".,)")
    )
    target_hash = ExtractionService.generate_sha256(target_url)

    await update.message.reply_text(
        f"⏳ Extracting and creating a lesson from:\n"
        f"<code>{target_url}</code>",
        parse_mode="HTML",
    )

    # Extract the article text.
    body = await sync_to_async(
        ExtractionService.extract_main_article_body
    )(target_url)

    if not body or len(body.strip()) < 200:
        await update.message.reply_text(
            "⚠️ I could not extract enough readable article text."
        )
        return

    # Find or create the website record.
    parsed_url = urlparse(target_url)
    domain = parsed_url.netloc
    website_url = f"{parsed_url.scheme}://{domain}/"

    source, _ = await sync_to_async(
        Source.objects.get_or_create
    )(
        name=domain,
        defaults={"url": website_url},
    )

    # Reuse the article if it was previously archived.
    archive, archive_created = await sync_to_async(
        ArchivedContent.objects.get_or_create
    )(
        url_hash=target_hash,
        defaults={
            "source": source,
            "title": target_url.rstrip("/").split("/")[-1] or "Curated Note",
            "canonical_url": target_url,
            "raw_extracted_text": body,
        },
    )

    if not archive_created and not archive.raw_extracted_text:
        archive.raw_extracted_text = body
        archive.extraction_error = ""
        await sync_to_async(archive.save)()

    existing_draft = await sync_to_async(
        lambda: CurriculumDraft.objects.filter(
            content=archive
        ).first()
    )()

    if existing_draft:
        await update.message.reply_text(
            f"ℹ️ This article already has lesson draft "
            f"#{existing_draft.id}."
        )
        return

    # Generate the structured lesson using AI.
    await update.message.reply_text(
        "🧠 Creating your educational lesson..."
    )

    synthesizer = PedagogicalSynthesizer()

    try:
        lesson = await sync_to_async(
            synthesizer.distill_to_curriculum
        )(archive.title, archive.raw_extracted_text)
    except Exception as error:
        archive.generation_error = str(error)
        await update.message.reply_text(
            "⚠️ Lesson generation failed. The original article was preserved and can be retried."
        )
        archive.extraction_error = ""
        await sync_to_async(archive.save)()
        return

    draft = await sync_to_async(
        CurriculumDraft.objects.create
    )(
        content=archive,
        concept_title=lesson.concept_title,
        difficulty_level=lesson.difficulty_level,
        core_insight=lesson.core_insight,
        takeaway_points=lesson.takeaway_points,
        practical_example=lesson.practical_example,
        practical_exercise=lesson.practical_exercise,
        key_takeaway=lesson.key_takeaway,
        suggested_tags=lesson.suggested_tags,
    )
    # Send the lesson to the administrator for approval.
    await TelegramInterfaceService.dispatch_draft_for_review(draft)


# ============================================================
# 3. HANDLE ADMIN APPROVAL, REJECTION, AND EDITING
# ============================================================

async def handle_operator_button_click(update, context):
    query = update.callback_query
    await query.answer()

    if not is_configured_admin(update):
        await query.answer("Unauthorized.", show_alert=True)
        return

    if not query.data or ":" not in query.data:
        return

    action, draft_id = query.data.split(":", 1)
    draft = await sync_to_async(
        CurriculumDraft.objects.get
    )(id=int(draft_id))

    if action == "act_appr":
        if draft.status in (
            CurriculumDraft.WorkflowStatus.APPROVED,
            CurriculumDraft.WorkflowStatus.PUBLISHED,
        ):
            await query.answer("This lesson has already been processed.", show_alert=True)
            return
        # Assign the next available publishing time.
        slot = await sync_to_async(get_next_publish_slot)()

        draft.status = CurriculumDraft.WorkflowStatus.APPROVED
        draft.scheduled_at = slot

        await sync_to_async(draft.save)()

        local_slot = timezone.localtime(slot)
        formatted_slot = local_slot.strftime("%A, %d %B at %I:%M %p")

        await query.edit_message_text(
            f"✅ <b>LESSON APPROVED AND QUEUED</b>\n\n"
            f"📚 {draft.concept_title}\n\n"
            f"🗓 Scheduled for: <b>{formatted_slot}</b>\n"
            f"🌍 Timezone: Addis Ababa (EAT)\n\n"
            f"Your lesson will be published automatically.",
            parse_mode="HTML",
        )

    elif action == "act_rejc":
        if draft.status == CurriculumDraft.WorkflowStatus.PUBLISHED:
            await query.answer("Published lessons cannot be rejected.", show_alert=True)
            return
        draft.status = CurriculumDraft.WorkflowStatus.REJECTED
        draft.scheduled_at = None

        await sync_to_async(draft.save)()

        await query.edit_message_text(
            f"🗑️ Draft #{draft.id} rejected."
        )

    elif action == "act_edit":
        draft.status = CurriculumDraft.WorkflowStatus.IN_EDITING
        await sync_to_async(draft.save)()

        context.user_data["target_editing_draft_id"] = draft.id

        await query.message.reply_text(
            f"✏️ Send the replacement lesson text for "
            f"Draft #{draft.id}."
        )

    elif action == "act_sch4":
        # Compatibility with old review messages.
        slot = await sync_to_async(get_next_publish_slot)()
        draft.status = CurriculumDraft.WorkflowStatus.APPROVED
        draft.scheduled_at = slot
        await sync_to_async(draft.save)()

        await query.edit_message_text(
            "✅ Lesson added to the next available publishing slot."
        )
