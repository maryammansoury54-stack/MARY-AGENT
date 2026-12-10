# Mary — roadmap

Decisions agreed with the Owner from 2026-12-04 on (see [GLOSSARY.md](GLOSSARY.md) for the terms).
Status as of 2026-12-11: 127 tests pass on Python 3.14.

## Capabilities, in build order

1. **Case Files** — done. One Case File per Property Holder: Stage, Rental Mode, Properties, Listings, Services, Follow-up, and a dated log.
2. **Listing reading and the free 2026 check-up** — done.
   - Mary reads the Listing page with Firecrawl (`firecrawl-py`; works keyless at a lower rate limit, `FIRECRAWL_API_KEY` lifts it). If reading fails, she asks the Owner to paste the listing text.
   - The check-up follows the Owner's `xenia-2026-checkup` format: three checks, three quick wins, no invented numbers, no price judgement, in the Host's language.
   - Before the "2026 rules and fees" section Mary searches the web; the sources go in a separate note for the Owner, never in the Host's text.
   - Distances come from free OpenStreetMap services, rounded up and always written as "about". Airbnb gives only an approximate location, so its distances are approximate.
   - An AI readiness test asks 10 fixed guest questions; an answer counts only when its quote is in the listing.
   - The check-up is a Draft. Only after Approval does Mary build the branded PDF from that exact text.
   - Brand: main #1E3A8A, complement #3B82F6, accent #B0A7F2, background #F8FAFC, text #0F172A; fonts Jomhuria (Persian headings), Markazi Text (Persian body), Lato (English); tagline «هنر مهمان نوازی».
3. **Reminders** — done. Free Reminders and Follow-ups with a time go to the Owner on Telegram, each once; a late one is labelled late. The Daily Summary goes at 09:00. Mary runs on the Owner's computer, so reminders missed while it was off are sent when Mary starts.
4. **Gmail** — next. Read mail and prepare Drafts; send only after Approval (Send / Edit / Discard, per Draft). Mary sends only by Gmail; other channels get a Copy button. The check-up PDF will be attached to an email Draft.

## Model ("brain")

- Mary never depends on a single provider. `MARY_BRAIN` in `.env` picks the brain.
- **Claude** (built 2026-12-10, `ClaudeBrain` in `brain.py`): the official `anthropic` SDK, model Claude Opus 5.5 by default, adaptive thinking. Needs a Claude Console account with credit, separate from a claude.ai subscription.
- **OpenAI or any OpenAI-compatible service** (`OpenAIBrain`): OpenAI, or the Gemini free tier through `OPENAI_BASE_URL`.

## Later

- The Stage, Rental Mode and Service lists are written in both `casefiles.py` and `static/index.html`; keep one source.
- `XENIA_SITE_URL` is empty until the Xenia domain is ready.
