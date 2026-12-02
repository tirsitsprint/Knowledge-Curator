# Knowledge Curator

Knowledge Curator discovers permitted technical articles, extracts readable text, uses Gemini to create structured learning lessons, asks the Telegram administrator to approve or edit them, and publishes approved lessons at 9:00 AM and 3:00 PM in the Africa/Addis_Ababa timezone.

## Architecture

The article workflow is:

```text
Approved RSS/Atom source
  -> canonical article URL
  -> duplicate check
  -> extraction
  -> Gemini structured lesson
  -> Telegram administrator review
  -> approved scheduled lesson
  -> Telegram public channel
```

The main components are:

- `ingestion/models.py`: database records for sources, articles, lessons, review state, scheduling, and publishing.
- `ingestion/services/extractor.py`: feed parsing, canonical URLs, duplicate hashes, and article extraction.
- `ingestion/services/synthesizer.py`: Gemini/OpenAI-compatible client and Pydantic lesson validation.
- `ingestion/services/bot_service.py`: Telegram review messages, callback authorization, editing, approval, and rejection.
- `ingestion/management/commands/run_reviewer.py`: long-running Telegram reviewer process.
- `ingestion/management/commands/run_discovery.py`: independent permitted-article discovery process.
- `ingestion/management/commands/run_scheduler.py`: independent approved-lesson publishing process.
- `ingestion/admin.py`: Django administration for sources, articles, lessons, and workflow status.

## Technology

- Python and Django
- SQLite
- Google Gemini through the OpenAI-compatible API
- Pydantic
- python-telegram-bot
- httpx, feedparser, and trafilatura
- Windows Task Scheduler

## Installation

Create and activate a virtual environment, then install dependencies:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py check
```

Copy `.env.example` to `.env` and fill in real values. Never commit `.env`.

```env
GEMINI_API_KEY=
OPENAI_API_KEY=
OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
GEMINI_MODEL=gemini-3.5-flash-lite

TELEGRAM_BOT_TOKEN=
TELEGRAM_ADMIN_CHAT_ID=
TELEGRAM_ADMIN_USER_ID=
TELEGRAM_PUBLIC_CHANNEL_ID=

SECRET_KEY=
```

`GEMINI_API_KEY` is the primary Gemini credential. `TELEGRAM_ADMIN_USER_ID` is used to verify callback actions and should be the administrator's numeric Telegram user ID. `TELEGRAM_ADMIN_CHAT_ID` is the private chat that receives review messages.

## Permitted sources

Open Django Admin and add a `Source` with:

- A meaningful name.
- The source RSS or Atom feed URL.
- `is_active` enabled.
- `robots_allowed` enabled only after confirming that automated discovery and reuse are permitted.
- A poll interval in minutes.

Do not enable sources that do not grant permission for the intended automated access and reuse. The system does not bypass authentication, CAPTCHAs, or access restrictions. GeeksforGeeks and similar sources should not be used without explicit permission.

## Running the processes

Reviewer:

```powershell
python manage.py run_reviewer
```

Discovery:

```powershell
python manage.py run_discovery --limit 10
# Optional:
python manage.py ingest_archive --limit 10 --source-id 1
```

Scheduler:

```powershell
python manage.py run_scheduler
```

Run reviewer and scheduler independently. Discovery can run periodically and is independent of publishing.

The scheduler checks every 30 seconds but only publishes lessons explicitly marked `APPROVED` whose `scheduled_at` is due. Publishing slots are 09:00 and 15:00 in Africa/Addis_Ababa.

## Telegram review

The administrator receives:

- Approve & Queue
- Reject
- Revise Message

Only `TELEGRAM_ADMIN_USER_ID` can use callbacks. Approving assigns the next free slot. Rejecting prevents publication. Editing replaces the review text and returns the lesson to review. Editing a lesson does not publish it.

## Windows Task Scheduler

Existing startup scripts remain in `startup/`:

- `run_reviewer.bat`
- `run_scheduler.bat`

Add a separate scheduled task for discovery, for example:

```text
Program: C:\Windows\System32\cmd.exe
Arguments: /d /c C:\Users\Administrator\Desktop\webscrap\startup\run_discovery.bat
Schedule: every 60 minutes
```

Do not restart existing scheduled tasks until migrations, Django checks, and tests pass.

## Testing

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test ingestion --verbosity 2
```

Tests mock external Gemini and Telegram behavior and do not consume API credits.

## Troubleshooting

- Missing Gemini credential: set `GEMINI_API_KEY` or `OPENAI_API_KEY`.
- Gemini HTTP 401/403: verify the credential and model access.
- Gemini HTTP 429/500/502/503: the synthesizer retries temporary failures with limited exponential backoff.
- Telegram callback rejected: verify `TELEGRAM_ADMIN_USER_ID` is the numeric administrator user ID.
- Article skipped: extraction may have been blocked or returned less than 200 characters.
- Duplicate article skipped: the canonical URL hash already exists.
- Lesson not publishing: it must be approved and have a scheduled time in the past or present.

## Database and Git safety

The existing SQLite database is preserved. Migrations add fields and choices without deleting articles or lessons. `.env`, SQLite databases, logs, and backups are excluded by `.gitignore`.
