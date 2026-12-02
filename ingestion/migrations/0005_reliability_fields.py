from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("ingestion", "0004_curriculumdraft_key_takeaway_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="archivedcontent",
            name="discovery_date",
            field=models.DateTimeField(auto_now_add=True),
        ),
        migrations.AddField(
            model_name="archivedcontent",
            name="extraction_error",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="archivedcontent",
            name="generation_error",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="archivedcontent",
            name="raw_extracted_text",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="curriculumdraft",
            name="generation_error",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="curriculumdraft",
            name="publication_error",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="curriculumdraft",
            name="published_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="curriculumdraft",
            name="telegram_message_id",
            field=models.BigIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="source",
            name="poll_interval_minutes",
            field=models.PositiveIntegerField(default=60),
        ),
        migrations.AddField(
            model_name="source",
            name="robots_allowed",
            field=models.BooleanField(
                default=True,
                help_text="Set false to prevent the system from fetching this source.",
            ),
        ),
        migrations.AlterField(
            model_name="curriculumdraft",
            name="status",
            field=models.CharField(
                choices=[
                    ("PENDING", "Pending Review"),
                    ("EDITING", "In Editing"),
                    ("APPROVED", "Approved"),
                    ("PUBLISHING", "Publishing"),
                    ("PUBLISHED", "Published"),
                    ("REJECTED", "Rejected"),
                ],
                default="PENDING",
                max_length=20,
            ),
        ),
    ]
