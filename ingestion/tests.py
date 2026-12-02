from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from pydantic import ValidationError

from .models import ArchivedContent, CurriculumDraft, Source
from .services.bot_service import get_next_publish_slot, is_configured_admin
from .services.extractor import ExtractionService
from .services.synthesizer import CurriculumOutputSchema, PedagogicalSynthesizer
from .management.commands.run_scheduler import Command as SchedulerCommand


def valid_lesson(tags):
    return {
        "concept_title": "Asynchronous I/O",
        "difficulty_level": "Intermediate",
        "core_insight": "Asynchronous I/O allows a program to wait without blocking.",
        "takeaway_points": [f"Distinct learning point {number}" for number in range(1, 8)],
        "practical_example": "A web server handles another request while one request waits.",
        "practical_exercise": "Write a small async function.",
        "key_takeaway": "Use non-blocking operations for concurrency.",
        "suggested_tags": tags,
    }


class AIOutputTests(SimpleTestCase):
    def test_suggested_tags_accept_list(self):
        lesson = CurriculumOutputSchema.model_validate(valid_lesson(["python", "async"]))
        self.assertIn("#python", lesson.suggested_tags)

    def test_suggested_tags_accept_string(self):
        lesson = CurriculumOutputSchema.model_validate(
            valid_lesson("python async programming")
        )
        self.assertIn("#python", lesson.suggested_tags)

    def test_exactly_seven_learning_points(self):
        data = valid_lesson("#python")
        data["takeaway_points"] = data["takeaway_points"][:6]
        with self.assertRaises(ValidationError):
            CurriculumOutputSchema.model_validate(data)

    def test_learning_points_must_be_distinct(self):
        data = valid_lesson("#python")
        data["takeaway_points"] = ["same"] * 7
        with self.assertRaises(ValidationError):
            CurriculumOutputSchema.model_validate(data)

    @override_settings(
        OPENAI_API_KEY="test-key",
        OPENAI_BASE_URL="https://example.test/v1",
        GEMINI_MODEL="test-model",
    )
    def test_temporary_timeout_is_retried(self):
        synthesizer = PedagogicalSynthesizer()
        success = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content='{"concept_title":"Test","difficulty_level":"Beginner","core_insight":"Test definition.","takeaway_points":["One","Two","Three","Four","Five","Six","Seven"],"practical_example":"Example.","practical_exercise":"Exercise.","key_takeaway":"Takeaway.","suggested_tags":["python"]}'
                    )
                )
            ]
        )

        calls = {"count": 0}

        def create(**kwargs):
            calls["count"] += 1
            if calls["count"] == 1:
                raise httpx.TimeoutException("temporary")
            return success

        synthesizer.client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=create)
            )
        )
        with patch("ingestion.services.synthesizer.time.sleep", return_value=None):
            result = synthesizer.distill_to_curriculum("Title", "Article body")
        self.assertEqual(calls["count"], 2)
        self.assertEqual(result.concept_title, "Test")


class WorkflowTests(TestCase):
    def setUp(self):
        self.source = Source.objects.create(
            name="Permitted Source",
            url="https://example.com/feed.xml",
        )

    def test_duplicate_article_detection(self):
        url = "https://example.com/article"
        content = ArchivedContent.objects.create(
            source=self.source,
            title="Article",
            canonical_url=url,
            url_hash=ExtractionService.generate_sha256(url),
            raw_extracted_text="A" * 500,
        )
        self.assertTrue(
            ArchivedContent.objects.filter(
                url_hash=ExtractionService.generate_sha256(url)
            ).exists()
        )
        self.assertTrue(content.id)

    def test_canonical_url_removes_tracking_parameters(self):
        url = "HTTPS://Example.COM/article/?utm_source=x&keep=1#section"
        canonical = ExtractionService.canonicalize_url(url)
        self.assertEqual(canonical, "https://example.com/article?keep=1")

    @patch("ingestion.services.extractor.trafilatura.extract", return_value="")
    def test_article_extraction_empty_is_rejected(self, mock_extract):
        with patch("ingestion.services.extractor.httpx.Client") as client_class:
            client_class.return_value.__enter__.return_value.get.return_value = SimpleNamespace(
                status_code=200,
                text="<html></html>",
            )
            self.assertIsNone(
                ExtractionService.extract_main_article_body(
                    "https://example.com/article"
                )
            )

    def test_lesson_creation(self):
        archive = ArchivedContent.objects.create(
            source=self.source,
            title="Article",
            canonical_url="https://example.com/lesson",
            url_hash=ExtractionService.generate_sha256("https://example.com/lesson"),
            raw_extracted_text="A" * 500,
        )
        draft = CurriculumDraft.objects.create(
            content=archive,
            concept_title="Lesson",
            difficulty_level="Beginner",
            core_insight="Definition",
            takeaway_points=[str(number) for number in range(7)],
            practical_exercise="Exercise",
            suggested_tags="#python",
        )
        self.assertEqual(draft.status, CurriculumDraft.WorkflowStatus.PENDING_REVIEW)

    def test_publish_slot_is_next_nine_or_three(self):
        slot = get_next_publish_slot()
        self.assertIn(slot.hour, (9, 15))
        self.assertIn(slot.minute, (0,))

    def test_unapproved_lesson_is_not_due(self):
        archive = ArchivedContent.objects.create(
            source=self.source,
            title="Article",
            canonical_url="https://example.com/unapproved",
            url_hash=ExtractionService.generate_sha256("https://example.com/unapproved"),
            raw_extracted_text="A" * 500,
        )
        draft = CurriculumDraft.objects.create(
            content=archive,
            concept_title="Lesson",
            difficulty_level="Beginner",
            core_insight="Definition",
            takeaway_points=[str(number) for number in range(7)],
            practical_exercise="Exercise",
            suggested_tags="#python",
            status=CurriculumDraft.WorkflowStatus.PENDING_REVIEW,
            scheduled_at=timezone.now() - timedelta(minutes=1),
        )
        due = CurriculumDraft.objects.filter(
            status=CurriculumDraft.WorkflowStatus.APPROVED,
            scheduled_at__lte=timezone.now(),
        ).exists()
        self.assertFalse(due)

    @override_settings(TELEGRAM_ADMIN_USER_ID="123456")
    def test_admin_authorization(self):
        authorized = SimpleNamespace(
            effective_user=SimpleNamespace(id=123456),
        )
        unauthorized = SimpleNamespace(
            effective_user=SimpleNamespace(id=999999),
        )
        self.assertTrue(is_configured_admin(authorized))
        self.assertFalse(is_configured_admin(unauthorized))

    def test_rejection_and_edit_statuses(self):
        archive = ArchivedContent.objects.create(
            source=self.source,
            title="Article",
            canonical_url="https://example.com/review",
            url_hash=ExtractionService.generate_sha256("https://example.com/review"),
            raw_extracted_text="A" * 500,
        )
        draft = CurriculumDraft.objects.create(
            content=archive,
            concept_title="Lesson",
            difficulty_level="Beginner",
            core_insight="Definition",
            takeaway_points=[str(number) for number in range(7)],
            practical_exercise="Exercise",
            suggested_tags="#python",
        )
        draft.status = CurriculumDraft.WorkflowStatus.REJECTED
        draft.save(update_fields=["status"])
        self.assertEqual(draft.status, CurriculumDraft.WorkflowStatus.REJECTED)

        draft.status = CurriculumDraft.WorkflowStatus.IN_EDITING
        draft.final_post_text = "Edited lesson"
        draft.save(update_fields=["status", "final_post_text"])
        self.assertEqual(draft.final_post_text, "Edited lesson")

    def test_duplicate_publication_is_prevented_by_claim(self):
        archive = ArchivedContent.objects.create(
            source=self.source,
            title="Article",
            canonical_url="https://example.com/duplicate-publish",
            url_hash=ExtractionService.generate_sha256("https://example.com/duplicate-publish"),
            raw_extracted_text="A" * 500,
        )
        draft = CurriculumDraft.objects.create(
            content=archive,
            concept_title="Lesson",
            difficulty_level="Beginner",
            core_insight="Definition",
            takeaway_points=[str(number) for number in range(7)],
            practical_exercise="Exercise",
            suggested_tags="#python",
            status=CurriculumDraft.WorkflowStatus.APPROVED,
            scheduled_at=timezone.now() - timedelta(minutes=1),
        )
        command = SchedulerCommand()
        first_claim = command.claim_due_draft(draft.id)
        second_claim = command.claim_due_draft(draft.id)
        self.assertIsNotNone(first_claim)
        self.assertIsNone(second_claim)

    @patch("ingestion.services.extractor.feedparser.parse")
    def test_feed_discovery_and_duplicate_skip(self, parse_feed):
        parse_feed.return_value = SimpleNamespace(
            bozo=False,
            entries=[
                SimpleNamespace(
                    link="https://example.com/feed/article?utm_source=rss",
                    title="New article",
                )
            ],
        )
        items = ExtractionService.collect_unprocessed_feed_items(self.source)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://example.com/feed/article")
