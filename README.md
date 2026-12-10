# Mary — back-office assistant for Xenia AI

Mary is a private assistant for the owner of **Xenia AI**, a consulting service for short-term-rental hosts (Airbnb, Booking.com).
She keeps a Case File for every property holder, reads their listings, writes the free *"Is your listing ready for 2026?"* check-up, and reminds the owner what to do and when.

Mary talks in Persian or English, through a local web chat and a private Telegram bot. She never sends anything to a host on her own: every outgoing text is a Draft that the owner approves first.

## What Mary can do

| Capability | What it means |
|---|---|
| **Case Files** | One record per property holder: stage (lead, client, …), rental mode, properties, listings, services, follow-up date, and a dated log. |
| **Listing reading** | Reads an Airbnb or Booking.com page (Firecrawl) and saves the listing facts. |
| **Free 2026 check-up** | Three checks and three quick wins, a web search for the 2026 rules and fees, walking distances from OpenStreetMap, and an *AI readiness test* (10 guest questions answered only from quotes in the listing). |
| **Approval and PDF** | The check-up is a Draft. After the owner approves it, Mary builds a branded PDF from that exact text. |
| **Reminders** | Reminders and follow-ups at a set time, plus a Daily Summary at 09:00, sent to the owner on Telegram. |
| **Two brains** | Claude (Anthropic SDK, Claude Opus 5.5 by default) or any OpenAI-compatible model, chosen in `.env`. |

Next: Gmail — read mail and prepare email Drafts, sent only after Approval. See [docs/ROADMAP.md](docs/ROADMAP.md).

## How it works

```
 Web chat (Flask)  ─┐
                    ├─►  Mary (brain.py)  ─►  Claude  or  OpenAI-compatible model
 Telegram bot     ─┘         │
                             ├─ tools ─► Case Book (SQLite)      casefiles.py
                             │          Listing reader          listings.py
                             │          Web search              web_search.py
                             │          Walking distances       distances.py
                             │          AI readiness test       ai_test.py
                             │          Report + PDF            report.py, pdf.py
                             └─ memory ─► facts + chat history  memory.py

 Reminder clock (reminders.py) ── every 30 s ──► Telegram
```

The model decides *what* to do; the tools do the work and keep the records. Mary's rules and voice are in [persona.md](persona.md).

## Project layout

```
mary/
├── run.py              start here: web chat, Telegram bot and reminder clock
├── start.bat           one-click start on Windows (sets everything up the first time)
├── brain.py            the brain: model adapters, tools, conversation
├── persona.md          Mary's instructions and voice
├── casefiles.py        Case Book (SQLite): Case Files, Drafts, Reminders
├── reminders.py        reminder clock and Daily Summary
├── listings.py         listing reader (Firecrawl)
├── web_search.py       web search (Firecrawl)
├── distances.py        walking distances (OpenStreetMap)
├── ai_test.py          AI readiness test
├── report.py, pdf.py   branded check-up report and its PDF
├── memory.py           long-term facts and chat history
├── telegram_bot.py     Telegram bot for the owner only
├── web.py              web chat and its API
├── static/index.html   web chat page
├── tests/              pytest suite (127 tests, no network or API key needed)
└── docs/
    ├── GLOSSARY.md     the project's words (Owner, Host, Lead, Case File, Draft, …)
    └── ROADMAP.md      what is built and what comes next
```

## Run it

Needs Python 3 (tested on Python 3.14, Windows 10).

1. Double-click `start.bat`. The first time, it builds the Python environment and opens `.env`.
2. In `.env`, set `MARY_BRAIN` and the key for that brain (`ANTHROPIC_API_KEY` or `OPENAI_API_KEY`). Telegram and Firecrawl keys are optional; every setting is explained in [.env.example](.env.example).
3. Run `start.bat` again and open http://127.0.0.1:5000.

On other systems:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env      # then fill it in
.venv/bin/python run.py
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

The tests use scripted fake models, so they need no API key and no internet.

## Privacy and safety

- Secrets live only in `.env`, and personal data only in `data/`. Git ignores both.
- Mary refuses to store passwords, payment details or guest data.
- The Telegram bot answers only the owner's user id, and its token is kept out of error messages and logs.
- Nothing reaches a host without the owner's Approval.
