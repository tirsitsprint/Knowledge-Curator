
import hashlib
from django.db import models


class Source(models.Model):
    """Stores websites and documentation sources."""
    name = models.CharField(max_length=150, unique=True)
    url = models.URLField(max_length=500, unique=True)
    is_active = models.BooleanField(default=True)
    last_polled_at = models.DateTimeField(null=True, blank=True)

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
    url_hash = models.CharField(max_length=64, unique=True, db_index=True)
    raw_extracted_text = models.TextField()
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
        help_text="Simple explanation of the topic"
    )
    takeaway_points = models.JSONField(
        help_text="Three important learning points"
    )
    practical_exercise = models.TextField(
        help_text="A practical exercise"
    )
    suggested_tags = models.CharField(max_length=255)

    final_post_text = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=WorkflowStatus.choices,
        default=WorkflowStatus.PENDING_REVIEW
    )
    scheduled_at = models.DateTimeField(null=True, blank=True)
    admin_telegram_msg_id = models.BigIntegerField(
        null=True,
        blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def compile_telegram_html(self):
        bullets = "\n".join(
            [f"▫️ <i>{point}</i>" for point in self.takeaway_points]
        )

        return (
            f"📊 <b>Difficulty:</b> {self.difficulty_level}\n\n"
            f"🎓 <b>{self.concept_title}</b>\n\n"
            f"💡 <b>The Core Concept:</b>\n"
            f"{self.core_insight}\n\n"
            f"⚙️ <b>Key Takeaways:</b>\n{bullets}\n\n"
            f"🧪 <b>Practical Exercise:</b>\n"
            f"<code>{self.practical_exercise}</code>\n\n"
            f"🔗 <a href='{self.content.canonical_url}'>"
            f"Learning Source</a>\n\n"
            f"{self.suggested_tags}"
        )

    def save(self, *args, **kwargs):
        if not self.final_post_text:
            self.final_post_text = self.compile_telegram_html()
        super().save(*args, **kwargs)
