import asyncio
from django.core.management.base import BaseCommand
from django.utils import timezone
from ingestion.models import Source, ArchivedContent, CurriculumDraft
from ingestion.services.extractor import ExtractionService
from ingestion.services.synthesizer import PedagogicalSynthesizer
from ingestion.services.bot_service import TelegramInterfaceService

class Command(BaseCommand):
    help = "Crawl sources, distill lessons, and dispatch review drafts to Telegram"

    def handle(self, *args, **options):
        synthesizer = PedagogicalSynthesizer()
        sources = Source.objects.filter(is_active=True)

        for source in sources:
            self.stdout.write(f"Checking: {source.name}")
            items = ExtractionService.collect_unprocessed_feed_items(source)

            for item in items:
                body = ExtractionService.extract_main_article_body(item['url'])
                if not body or len(body.strip()) < 300:
                    continue

                # Save raw article to database (guarantees deduplication)
                archive = ArchivedContent.objects.create(
                    source=source,
                    title=item['title'],
                    canonical_url=item['url'],
                    url_hash=item['url_hash'],
                    raw_extracted_text=body
                )

                try:
                    # AI transforms raw text into a curriculum lesson:
                    lesson = synthesizer.distill_to_curriculum(archive.title, archive.raw_extracted_text)
                    draft = CurriculumDraft.objects.create(
                        content=archive,
                        concept_title=lesson.concept_title,
                        core_insight=lesson.core_insight,
                        takeaway_points=lesson.takeaway_points,
                        practical_exercise=lesson.practical_exercise,
                        suggested_tags=lesson.suggested_tags
                    )
                    # Send review card to your Telegram DM:
                    asyncio.run(TelegramInterfaceService.dispatch_draft_for_review(draft))
                    self.stdout.write(self.style.SUCCESS(f"Draft #{draft.id} sent to Telegram!"))
                except Exception as err:
                    self.stdout.write(self.style.ERROR(f"Failed to process: {err}"))

            source.last_polled_at = timezone.now()
            source.save()
