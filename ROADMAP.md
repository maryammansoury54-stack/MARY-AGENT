# Mary — roadmap

Decisions agreed with the Owner on 2026-12-04 (see GLOSSARY.md for the terms).

## Capabilities, in build order

1. **Case Files** — done (tests in `tests/`).
2. **Listing reading** — open the Listing page with a headless browser; if Airbnb/Booking blocks it, ask the Owner to paste the listing text. Writes the free check-up.
3. **Reminders** — daily 09:00 summary on Telegram + reminders at a set time. Mary runs on the Owner's computer for now; missed reminders are sent when Mary starts.
4. **Gmail** — read mail, prepare Drafts; send only after Approval (Send / Edit / Discard, per Draft). Mary sends only by Gmail; other channels get a Copy button.

## Model ("brain")

- **Now (testing phase):** any OpenAI-compatible service via `.env` (OpenAI, or Gemini free tier). Real-model behaviour is checked by Claude Code playing the brain in a walkthrough (no API cost).
- **Phase B — after testing, when Mary goes into real use:** add the **Claude API** as one more brain option, next to OpenAI/Gemini, not as a replacement (Mary must never depend on a single provider). Build it as a separate adapter in `brain.py` using the official `anthropic` SDK (not an OpenAI-compatible shim); choose the model then (Claude Haiku 5.5 cheap, Claude Opus 5.5 best writing). Needs a Claude Console account with credit — separate from a claude.ai subscription.
