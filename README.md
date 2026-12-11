# Mary — back-office assistant for Xenia AI

Mary is a private assistant for the owner of **Xenia AI**, a consulting service for short-term-rental hosts (Airbnb, Booking.com).
She keeps a Case File for every property holder, reads their listings, writes the free *"Is your listing ready for 2026?"* check-up, and reminds the owner what to do and when.

Mary talks in Persian or English, through a local web chat and a private Telegram bot. She never sends anything to a host on her own: every outgoing text is a Draft that the owner approves first.

## For reviewers: start here

This repository is one of two parts of the Xenia AI project.

| Part | Where | What it is |
|---|---|---|
| Xenia website | https://xenia-website-2026.vercel.app | Public Astro site on Vercel. The *Free check-up* form stores the request and notifies the owner on Telegram. Its source is in a separate, private repository. |
| Mary (this repository) | https://github.com/maryammansoury54-stack/MARY-AGENT | The owner's back-office agent. It runs on the owner's computer, not on Vercel. |

### Demo (44 seconds)

![Demo: a host fills the free check-up form, the owner gets a Telegram message, and Mary opens a Case File, reads the listing and writes the check-up Draft](docs/demo.gif)

Recorded on 11 December 2026 against the live site, with a made-up host (*Elena, demo*) and a real public Booking.com listing:

1. A host fills the free check-up form on the live site and sees the *Thank you* page.
2. A few seconds later the site sends the owner a Telegram message: *New XENIA free check-up request*.
3. The owner asks Mary, in the same Telegram chat, to open a Case File for the host and attach the listing. Mary creates Case File #2.
4. The owner asks for the check-up. Mary reads the listing, runs the AI readiness test (8 of 10 guest questions answered from the listing), checks the 2026 rules, reads the guest scores, and saves an English check-up **Draft**.
5. The Draft waits for the owner's Approval. Nothing is sent to the host.

### The whole flow, step by step

| Step | Automatic or manual | Where it happens | Where to look |
|---|---|---|---|
| Host submits the form | automatic | Website (Vercel) | private site repository: `src/actions/index.ts` |
| Request saved (insert-only, row-level security) | automatic | Supabase | private site repository |
| Owner notified on Telegram | automatic | Website → Telegram Bot API | private site repository: `src/lib/owner-notify.ts`, `telegramChannel` |
| Owner tells Mary about the request | **manual** | Telegram or local web chat | [telegram_bot.py](telegram_bot.py), [web.py](web.py) |
| Case File, property and listing | automatic once asked | Mary, SQLite | [casefiles.py](casefiles.py) `CaseBook`; tools in [brain.py](brain.py) |
| Listing read, AI test, rules search, walking distances | automatic once asked | Mary + Firecrawl + OpenStreetMap | [listings.py](listings.py), [ai_test.py](ai_test.py), [web_search.py](web_search.py), [distances.py](distances.py) |
| Check-up Draft | automatic | Mary | `save_checkup_draft` in [casefiles.py](casefiles.py) |
| Approval → branded PDF → *sent* | **manual** (owner clicks) | local web chat, *Case Files* tab | `approve_draft` in [web.py](web.py); [report.py](report.py), [pdf.py](pdf.py) |
| Reminders and 09:00 Daily Summary | automatic | Mary → Telegram | [reminders.py](reminders.py) |

### What a reviewer can check without the owner's computer

- **The live site:** open it and read the pages; the form works, but its notification goes to the owner, not to you.
- **The code:** every file above is in this repository, except the website's.
- **The tests:** `python -m pytest -q` runs 140 tests with scripted fake models, so no API key and no internet are needed.
- **Only visible in the demo:** the Telegram messages and Mary's live answers, because they need the owner's keys and accounts.

### Security work

A security review of this repository was run on 11 December 2026. Three findings were fixed, each with tests:

1. **DNS rebinding:** the web chat now answers only requests addressed to `127.0.0.1` or `localhost` ([web.py](web.py), `_refusal`; [tests/test_web_guard.py](tests/test_web_guard.py)).
2. **Cross-site requests:** changes such as *approve* or *reset* are refused when the browser says they come from another site ([web.py](web.py); same tests).
3. **Prompt injection from listings and web pages:** once Mary has read text written by other people in a turn, she can only read and do check-up work until the owner's next message; changing memory, Case Files or reminders waits for the owner's confirmation ([brain.py](brain.py), `OUTSIDE_TEXT_TOOLS` and `_run_tool`; [tests/test_outside_text.py](tests/test_outside_text.py)). The demo shows this rule at work.

### Known limits and next steps

- The website does not hand requests to Mary by itself yet; the owner passes them on. Next: Mary moves to a small server and picks up new Supabase requests on her own.
- The local web chat has no password. That is safe only while it listens on `127.0.0.1`; a login comes before any move to a server.
- Python requirements are not all pinned to exact versions yet.
- Gmail (email Drafts with Approval) is next on the [roadmap](docs/ROADMAP.md).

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
├── tests/              pytest suite (140 tests, no network or API key needed)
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
