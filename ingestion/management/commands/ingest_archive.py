import asyncio
import logging

from django.core.management.base import BaseCommand
from django.utils import timezone

from ingestion.models import ArchivedContent, CurriculumDraft, Source
from ingestion.services.bot_service import TelegramInterfaceService
from ingestion.services.extractor import ExtractionService
from ingestion.services.synthesizer import PedagogicalSynthesizer


logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Discovers RSS/Atom articles, extracts them, and creates review drafts."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=10)
        parser.add_argument("--source-id", type=int, default=None)

    def handle(self, *args, **options):
        limit = max(1, min(options["limit"], 50))
        sources = Source.objects.filter(is_active=True, robots_allowed=True)
        if options["source_id"]:
            sources = sources.filter(id=options["source_id"])

        processed = 0
        synthesizer = PedagogicalSynthesizer()

        for source in sources:
            if processed >= limit:
                break
            if source.last_polled_at:
                elapsed = (timezone.now() - source.last_polled_at).total_seconds() / 60
                if elapsed < source.poll_interval_minutes:
                    continue

            self.stdout.write(f"Checking permitted source: {source.name}")
            items = ExtractionService.collect_unprocessed_feed_items(source)

            for item in items:
                if processed >= limit:
                    break
                processed += 1

                archive = ArchivedContent.objects.filter(
                    url_hash=item["url_hash"]
                ).first()
                body = ExtractionService.extract_main_article_body(item["url"])
                if not body:
                    if archive is None:
                        archive = ArchivedContent.objects.create(
                            source=source,
                            title=item["title"],
                            canonical_url=item["url"],
                            url_hash=item["url_hash"],
                            raw_extracted_text="",
                            extraction_error="Extraction returned no usable article text.",
                        )
                    else:
                        archive.extraction_error = "Extraction returned no usable article text."
                        archive.save(update_fields=["extraction_error"])
                    logger.warning("Skipped unusable article: %s", item["url"])
                    continue

                if archive is None:
                    archive = ArchivedContent.objects.create(
                        source=source,
                        title=item["title"],
                        canonical_url=item["url"],
                        url_hash=item["url_hash"],
                        raw_extracted_text=body,
                        extraction_error="",
                    )
                else:
                    archive.raw_extracted_text = body
                    archive.title = item["title"]
                    archive.extraction_error = ""
                    archive.save(update_fields=[
                        "raw_extracted_text",
                        "title",
                        "extraction_error",
                    ])

                if CurriculumDraft.objects.filter(content=archive).exists():
                    continue

                try:
                    lesson = synthesizer.distill_to_curriculum(
                        archive.title,
                        archive.raw_extracted_text,
                    )
                    draft = CurriculumDraft.objects.create(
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
                    archive.generation_error = ""
                    archive.save(update_fields=["generation_error"])
                    asyncio.run(
                        TelegramInterfaceService.dispatch_draft_for_review(draft)
                    )
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"Draft #{draft.id} created and sent for review."
                        )
                    )
                except Exception as error:
                    archive.generation_error = f"{type(error).__name__}: {error}"
                    archive.save(update_fields=["generation_error"])
                    logger.exception("Lesson generation failed for article: %s", archive.canonical_url)

            source.last_polled_at = timezone.now()
            source.save(update_fields=["last_polled_at"])
