from ingestion.management.commands.ingest_archive import Command as IngestArchiveCommand


class Command(IngestArchiveCommand):
    help = "Runs permitted RSS/Atom discovery and creates lesson review drafts."
