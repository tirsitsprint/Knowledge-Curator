from django.contrib import admin

from .models import ArchivedContent, CurriculumDraft, Source


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "url",
        "is_active",
        "robots_allowed",
        "poll_interval_minutes",
        "last_polled_at",
    )
    list_filter = ("is_active", "robots_allowed")
    search_fields = ("name", "url")
    ordering = ("name",)


@admin.register(ArchivedContent)
class ArchivedContentAdmin(admin.ModelAdmin):
    list_display = ("title", "source", "canonical_url", "discovery_date")
    list_filter = ("source", "discovery_date")
    search_fields = ("title", "canonical_url", "url_hash")
    readonly_fields = ("url_hash", "discovery_date", "created_at")
    ordering = ("-discovery_date",)


@admin.register(CurriculumDraft)
class CurriculumDraftAdmin(admin.ModelAdmin):
    list_display = (
        "concept_title",
        "difficulty_level",
        "status",
        "scheduled_at",
        "published_at",
        "created_at",
    )
    list_filter = ("status", "difficulty_level", "scheduled_at", "published_at")
    search_fields = (
        "concept_title",
        "core_insight",
        "suggested_tags",
        "content__title",
        "content__canonical_url",
    )
    readonly_fields = (
        "created_at",
        "published_at",
        "telegram_message_id",
        "publication_error",
        "generation_error",
        "admin_telegram_msg_id",
    )
    ordering = ("-created_at",)
