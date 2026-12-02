
import hashlib
from html import escape

from django.db import models


class Source(models.Model):
    """Stores websites and documentation sources."""

    name = models.CharField(max_length=150, unique=True)
    url = models.URLField(max_length=500, unique=True)
    is_active = models.BooleanField(default=True)
    last_polled_at = models.DateTimeField(null=True, blank=True)
    poll_interval_minutes = models.PositiveIntegerField(default=60)
    robots_allowed = models.BooleanField(
        default=True,
        help_text="Set false to prevent the system from fetching this source.",
    )

    def __str__(self):
        return self.name


class ArchivedContent(models.Model):
    """Stores extracted articles."""

    source = models.ForeignKey(
        Source,
        on_delete=models.CASCADE,
        related_name="archives"
    )
    title = models.CharField(max_length=500)
    canonical_url = models.URLField(max_length=1000, unique=True)
    url_hash = models.CharField(
        max_length=64,
        unique=True,
        db_index=True
    )
    raw_extracted_text = models.TextField(blank=True, default="")
    extraction_error = models.TextField(blank=True, default="")
    generation_error = models.TextField(blank=True, default="")
    discovery_date = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.url_hash:
            self.url_hash = hashlib.sha256(
                self.canonical_url.strip().encode("utf-8")
            ).hexdigest()

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title[:60]}... ({self.url_hash[:8]})"


class CurriculumDraft(models.Model):
    """Stores AI-generated lessons and their publishing status."""

    class WorkflowStatus(models.TextChoices):
        PENDING_REVIEW = "PENDING", "Pending Review"
        IN_EDITING = "EDITING", "In Editing"
        APPROVED = "APPROVED", "Approved"
        PUBLISHING = "PUBLISHING", "Publishing"
        PUBLISHED = "PUBLISHED", "Published"
        REJECTED = "REJECTED", "Rejected"

    difficulty_level = models.CharField(
        max_length=20,
        choices=[
            ("Beginner", "Beginner"),
            ("Intermediate", "Intermediate"),
            ("Advanced", "Advanced"),
        ],
        default="Beginner"
    )

    content = models.OneToOneField(
        ArchivedContent,
        on_delete=models.CASCADE,
        related_name="curriculum_draft"
    )

    concept_title = models.CharField(max_length=255)

    core_insight = models.TextField(
        help_text="Clear definition and explanation of the concept"
    )

    takeaway_points = models.JSONField(
        help_text="Approximately seven important learning points"
    )

    # NEW: Stores a practical, real-world example.
    practical_example = models.TextField(
        blank=True,
        default="",
        help_text="A practical example explaining the concept"
    )

    practical_exercise = models.TextField(
        help_text="An exercise matching the learner's level"
    )

    # NEW: Stores the short conclusion of the lesson.
    key_takeaway = models.TextField(
        blank=True,
        default="",
        help_text="A short concluding lesson summary"
    )

    suggested_tags = models.CharField(max_length=255)

    final_post_text = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=WorkflowStatus.choices,
        default=WorkflowStatus.PENDING_REVIEW
    )

    scheduled_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    telegram_message_id = models.BigIntegerField(null=True, blank=True)
    publication_error = models.TextField(blank=True, default="")
    generation_error = models.TextField(blank=True, default="")

    admin_telegram_msg_id = models.BigIntegerField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def compile_telegram_html(self):
        """Formats the complete lesson as a Telegram HTML message."""

        # Escape dynamic text so special characters don't break HTML.
        title = escape(self.concept_title)
        difficulty = escape(self.difficulty_level)
        definition = escape(self.core_insight)
        exercise = escape(self.practical_exercise)
        example = escape(self.practical_example)
        conclusion = escape(self.key_takeaway)
        tags = escape(self.suggested_tags)
        source_url = escape(self.content.canonical_url, quote=True)

        # Turn the learning points into a numbered list.
        points = "\n".join(
            f"<b>{index}.</b> {escape(str(point))}"
            for index, point in enumerate(self.takeaway_points, start=1)
        )

        message = (
            f"📚 <b>{title}</b>\n"
            f"🎯 <b>Difficulty:</b> {difficulty}\n\n"

            f"📖 <b>Definition</b>\n"
            f"{definition}\n\n"

            f"⚙️ <b>7 Key Points</b>\n"
            f"{points}\n\n"
        )

        if example:
            message += (
                f"💡 <b>Practical Example</b>\n"
                f"{example}\n\n"
            )

        message += (
            f"🧪 <b>Practical Exercise</b>\n"
            f"{exercise}\n\n"
        )

        if conclusion:
            message += (
                f"🔑 <b>Key Takeaway</b>\n"
                f"{conclusion}\n\n"
            )

        message += (
            f"🔗 <a href='{source_url}'>Learning Source</a>\n\n"
            f"{tags}"
        )

        return message

    def save(self, *args, **kwargs):
        if not self.final_post_text:
            self.final_post_text = self.compile_telegram_html()

        super().save(*args, **kwargs)
