"""The branded free check-up report: the approved Draft's exact text on one Xenia page.

Colours and fonts come from the Xenia brand guide (see docs/ROADMAP.md). The page is
printed to PDF by pdf.py; nothing here changes the approved words.
"""
import base64
import re
from html import escape

BRAND = {"main": "#1E3A8A", "complement": "#3B82F6", "accent": "#B0A7F2",
         "background": "#F8FAFC", "text": "#0F172A"}
# Used when the Draft has no headings in the Host's language.
ENGLISH_HEADINGS = {
    "title": "Is your listing ready for 2026?", "ai_search": "Ready for AI search",
    "rules_and_fees": "2026 rules and fees", "guest_complaints": "What guests complain about",
    "overall": "Overall", "ready": "Ready", "partly_ready": "Partly ready", "not_ready": "Not ready",
    "whats_working": "What's working", "quick_wins": "Three quick wins",
    "full_review": "What a full review would cover", "open_questions": "Questions for you",
}
LEVEL_COLOURS = {"ready": "#15803D", "partly_ready": "#B45309", "not_ready": "#B91C1C"}
RTL_LANGUAGES = {"persian", "farsi", "arabic", "hebrew", "urdu"}


_LINK = re.compile(r"https?://[^\s<]+?(?=[.,;:!?)]*(?:\s|$))")


def _linked(text):
    """Escape the text and make its web links clickable in the PDF."""
    return _LINK.sub(lambda m: f'<a href="{m.group(0)}">{m.group(0)}</a>', escape(text))


def _items(items):
    return "".join(f'<li dir="auto">{escape(i)}</li>' for i in items)


def render_checkup(checkup, day, logo_png=None):
    h = {**ENGLISH_HEADINGS, **(checkup.get("headings") or {})}
    rtl = checkup["language"].strip().lower() in RTL_LANGUAGES
    logo = (f'<img class="logo" alt="Xenia AI" src="data:image/png;base64,'
            f'{base64.b64encode(logo_png).decode()}">' if logo_png else "")
    status = "".join(
        f'<tr><th>{escape(h[line])}</th>'
        f'<td><span class="level" style="background:{LEVEL_COLOURS[s["level"]]}">'
        f'{escape(h[s["level"]])}</span></td><td dir="auto">{escape(s["text"])}</td></tr>'
        for line, s in checkup["status"].items())
    questions = (f'<h2>{escape(h["open_questions"])}</h2><ul>{_items(checkup["open_questions"])}</ul>'
                 if checkup.get("open_questions") else "")
    return f"""<!DOCTYPE html>
<html lang="{escape(checkup["language"])}" dir="{"rtl" if rtl else "ltr"}">
<head><meta charset="utf-8"><title>Xenia AI · {escape(checkup["listing_name"])}</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Lato:wght@400;700&family=Markazi+Text:wght@400;600&family=Jomhuria&display=swap">
<style>
  @page {{ size: A4; margin: 14mm; }}
  body {{ font-family: Lato, "Markazi Text", sans-serif; color: {BRAND["text"]};
         background: {BRAND["background"]}; margin: 0; font-size: 11pt; line-height: 1.5; }}
  [dir=rtl] body, [dir=rtl] {{ font-family: "Markazi Text", Lato, serif; font-size: 13pt; }}
  header {{ background: {BRAND["main"]}; color: white; padding: 18px 22px; border-radius: 10px;
           display: flex; align-items: center; gap: 18px; }}
  header .logo {{ height: 56px; background: white; border-radius: 8px; padding: 4px; }}
  header h1 {{ margin: 0; font-size: 20pt; }}
  header p {{ margin: 2px 0 0; color: {BRAND["accent"]}; }}
  h2 {{ color: {BRAND["main"]}; border-bottom: 2px solid {BRAND["accent"]}; padding-bottom: 3px;
       font-size: 13pt; margin: 18px 0 8px; }}
  table {{ width: 100%; border-collapse: collapse; }}
  th, td {{ text-align: start; vertical-align: top; padding: 6px 8px; border-bottom: 1px solid #E2E8F0; }}
  .level {{ color: white; border-radius: 10px; padding: 1px 9px; white-space: nowrap; font-size: 9.5pt; }}
  ol.wins li {{ margin-bottom: 6px; }}
  .invite {{ background: {BRAND["main"]}; color: white; border-radius: 10px; padding: 14px 18px;
            margin-top: 18px; }}
  .invite a {{ color: white; font-weight: bold; }}
  footer {{ margin-top: 16px; color: #64748B; font-size: 9pt; text-align: center; }}
</style></head>
<body>
<header>{logo}<div><h1>{escape(h["title"])}</h1>
<p>{escape(checkup["listing_name"])} · {escape(day)}</p></div></header>
<table>{status}</table>
<h2>{escape(h["whats_working"])}</h2><ul>{_items(checkup["whats_working"])}</ul>
<h2>{escape(h["quick_wins"])}</h2><ol class="wins">{_items(checkup["quick_wins"])}</ol>
<h2>{escape(h["full_review"])}</h2><p dir="auto">{escape(checkup["full_review"])}</p>
{questions}
<div class="invite" dir="auto">{_linked(checkup["invitation"])}</div>
<footer>Xenia AI{" · هنر مهمان نوازی" if rtl else ""}</footer>
</body></html>
"""
