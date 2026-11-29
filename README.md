# 📚 Knowledge Curator

### AI-Powered Educational Content Automation

**Knowledge Curator** is an intelligent educational content automation system built with Django, Python, Gemini AI, and Telegram.

It transforms technical articles into structured, beginner-friendly educational lessons. Instead of manually reading, summarizing, formatting, and publishing articles, the system automates the entire process while keeping a human approval step before publication.

---

## 🎯 Project Overview

The main goal of Knowledge Curator is to make technical learning more accessible by converting trusted online educational resources into clear, practical learning materials.

The system allows an administrator to submit an article URL through Telegram. It automatically extracts the article, uses AI to generate a structured lesson, and sends the result for human review.

Once approved, the lesson is automatically scheduled and published to a public Telegram channel.

## ✨ Key Features

- **Automated Article Extraction:** Receives article URLs and extracts their content.
- **AI-Powered Lesson Generation:** Uses Google Gemini to transform technical content into understandable lessons.
- **Structured Learning Content:** Generates lesson titles, explanations, key takeaways, practical exercises, and hashtags.
- **Human-in-the-Loop Approval:** Allows the administrator to approve, reject, or revise generated lessons.
- **Automatic Scheduling:** Assigns approved lessons to available publishing slots.
- **Automated Telegram Publishing:** Publishes approved lessons to a public Telegram channel.
- **Database Management:** Stores archived content, generated lessons, workflow statuses, and scheduled publication times.

## 🔄 System Workflow

```text
       ARTICLE URL
            |
            v
     TELEGRAM BOT
            |
            v
    ARTICLE EXTRACTION
            |
            v
       GEMINI AI
            |
            v
   STRUCTURED LESSON
            |
            v
     HUMAN REVIEW
            |
      +-----+-----+
      |           |
    REJECT      APPROVE
      |           |
      v           v
   REJECTED    SCHEDULED
                  |
                  v
             SCHEDULER
                  |
                  v
          TELEGRAM CHANNEL
                  |
                  v
           PUBLISHED
```

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| Django | Backend framework |
| SQLite | Database |
| Google Gemini AI | AI-powered lesson generation |
| Telegram Bot API | Communication and automation |
| python-telegram-bot | Telegram bot integration |
| Pydantic | AI response validation |
| BeautifulSoup | HTML content extraction |
| Git & GitHub | Version control |

## 🏗️ Project Structure

```text
webscrap/
│
├── curator_engine/
│   └── Django project configuration
│
├── ingestion/
│   ├── models.py
│   │
│   ├── management/
│   │   └── commands/
│   │       ├── run_reviewer.py
│   │       └── run_scheduler.py
│   │
│   └── services/
│       ├── bot_service.py
│       ├── extractor.py
│       └── synthesizer.py
│
├── manage.py
├── .env
├── .gitignore
└── README.md
```

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/tirsitsprint/Knowledge-Curator.git
cd Knowledge-Curator
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root and configure your API credentials and Telegram settings.

Example configuration:

```env
OPENAI_API_KEY=your_gemini_api_key
OPENAI_BASE_URL=your_gemini_api_base_url

TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_PUBLIC_CHANNEL_ID=your_channel_id
TELEGRAM_ADMIN_CHAT_ID=your_admin_id
```

Use the exact environment variable names expected by your Django settings.

**Never upload your `.env` file or expose API credentials publicly.**

### 5. Apply database migrations

```bash
python manage.py migrate
```

### 6. Check the Django project

```bash
python manage.py check
```

## 🚀 Running the Application

Knowledge Curator uses two independent background processes.

### Terminal 1: Start the Reviewer

```bash
python manage.py run_reviewer
```

The reviewer listens for Telegram messages, extracts articles, generates lessons, and handles administrator review actions.

### Terminal 2: Start the Scheduler

```bash
python manage.py run_scheduler
```

The scheduler checks the database every 30 seconds and publishes approved lessons when their scheduled time arrives.

Both processes must remain running for continuous local automation.

## 🕒 Publishing Schedule

The system is configured for two daily publishing slots:

| Publishing time | Time zone |
|---|---|
| 9:00 AM | Africa/Addis_Ababa |
| 3:00 PM | Africa/Addis_Ababa |

Approved lessons are assigned to available publishing slots.

## 🤖 Human Approval System

Knowledge Curator uses a human-in-the-loop approach.

AI-generated lessons are not published immediately. The administrator receives the generated lesson through Telegram and can:

- **Approve & Queue:** Approve the lesson and assign a publishing time.
- **Reject:** Reject the generated lesson.
- **Revise Message:** Edit the generated content before approval.

This ensures that AI-generated educational content receives human review before reaching the public channel.

## 🔐 Security

The project uses environment variables to keep API credentials and Telegram bot tokens outside the source code.

The `.gitignore` file excludes sensitive and unnecessary files, including:

- `.env`
- `db.sqlite3`
- Python cache files
- Virtual environments
- Local editor configuration

Never commit API keys, bot tokens, or private credentials to GitHub.

## 🌱 Future Improvements

Potential future developments include:

- Cloud deployment for continuous 24/7 operation.
- Support for additional educational websites.
- Improved AI-generated quizzes and exercises.
- Advanced content quality evaluation.
- Analytics and publication statistics.
- Web-based administrator dashboard.
- Automated duplicate article detection.

## 👩‍💻 Author

**Tirsit Bizualem**

Software Engineering Student | AI & Automation Enthusiast

GitHub: [@tirsitsprint](https://github.com/tirsitsprint)

---

*Knowledge Curator — Turning technical knowledge into accessible learning experiences.*