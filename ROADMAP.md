# Mary — roadmap

Decisions agreed with the Owner on 2026-12-04 (see GLOSSARY.md for the terms).

## Capabilities, in build order

1. **Case Files** — done (tests in `tests/`).
2. **Listing reading** — read the Listing page with Firecrawl (`firecrawl-py`; works keyless with a rate limit, `FIRECRAWL_API_KEY` in `.env` lifts it); if it still fails, ask the Owner to paste the listing text. Saves the listing facts to the Case File, then writes the free check-up Draft. The check-up uses exactly the format and rules of the Owner's `xenia-2026-checkup` skill (three checks, three quick wins, no invented numbers, no price judgement, in the Host's language). Before the "2026 rules and fees" section Mary searches the web with Firecrawl search; the sources go in a separate note for the Owner, not in the text the Host receives. Distances: Mary measures them herself with free OpenStreetMap services (no key; locate the listing and the place, estimate walking time along real paths, round up, always write "about"). Airbnb shows only an approximate location, so Airbnb distances are always approximate. Output: the check-up text is shown as a Draft (Send / Edit / Discard); only after Approval does Mary build the branded PDF from that exact text (logos in `D:\xe1\website-2026-11-11\public\brand` — the main Xenia folder is `D:\xe1`, never `Desktop\xenia`; colours and fonts from the brand guide, read once from `Downloadsrand-guide.pdf` on 2026-12-06: main #1E3A8A, complement #3B82F6, accent #B0A7F2, background #F8FAFC, text #0F172A; fonts Jomhuria (Persian headings), Markazi Text (Persian body), Lato (English); tagline «هنر مهمان نوازی»; logo-light.png on white, logo-on-blue.png on the main blue). Until Gmail exists the Owner sends the PDF; afterwards Mary attaches it to an email Draft.
3. **Reminders** — daily 09:00 summary on Telegram + reminders at a set time. Mary runs on the Owner's computer for now; missed reminders are sent when Mary starts.
4. **Gmail** — read mail, prepare Drafts; send only after Approval (Send / Edit / Discard, per Draft). Mary sends only by Gmail; other channels get a Copy button.

## Model ("brain")

- **Now (testing phase):** any OpenAI-compatible service via `.env` (OpenAI, or Gemini free tier). Real-model behaviour is checked by Claude Code playing the brain in a walkthrough (no API cost).
- **Phase B — built 2026-12-10 (`ClaudeBrain` in brain.py, `MARY_BRAIN=claude`, default model Claude Opus 5.5; OpenAI stays an option):** add the **Claude API** as one more brain option, next to OpenAI/Gemini, not as a replacement (Mary must never depend on a single provider). Build it as a separate adapter in `brain.py` using the official `anthropic` SDK (not an OpenAI-compatible shim); choose the model then (Claude Haiku 5.5 cheap, Claude Opus 5.5 best writing). Needs a Claude Console account with credit — separate from a claude.ai subscription.
