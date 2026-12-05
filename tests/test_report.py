"""The branded check-up report: the approved Draft's exact text on a Xenia page."""
import base64

from report import render_checkup
from tests.test_checkup_drafts import checkup

PNG = b"\x89PNG fake logo"


def test_the_report_holds_every_part_of_the_approved_text_with_the_xenia_brand():
    page = render_checkup(checkup(), day="2026-12-06", logo_png=PNG)

    for text in ["Sunny loft near Trastevere", "Il titolo è chiaro, mancano le distanze.",
                 "Recensioni ottime sulla posizione", "Foto luminose", "Aggiungi le distanze",
                 "Nomina il rumore e i tappi", "Completa i servizi",
                 "Una revisione completa guarda prezzi base", "Le camere sono separate?",
                 "Prenoti la sua chiamata gratuita di 30 minuti.", "2026-12-06"]:
        assert text in page
    assert "#1E3A8A" in page and "Xenia AI" in page
    assert base64.b64encode(PNG).decode() in page
    assert 'dir="ltr"' in page
    assert "هنر مهمان نوازی" not in page  # the Persian tagline only on Persian reports


def test_headings_come_from_the_draft_in_the_hosts_language_or_default_to_english():
    italian = render_checkup(checkup(headings={
        "title": "Il tuo annuncio è pronto per il 2026?", "ai_search": "Ricerca con IA",
        "rules_and_fees": "Regole e costi", "guest_complaints": "Lamentele degli ospiti",
        "overall": "In generale", "ready": "Pronto", "partly_ready": "Quasi pronto",
        "not_ready": "Non pronto", "whats_working": "Cosa funziona", "quick_wins": "Tre interventi rapidi",
        "full_review": "Cosa vedrebbe una revisione completa", "open_questions": "Domande per lei"}),
        day="2026-12-06")
    english = render_checkup(checkup(), day="2026-12-06")

    assert "Il tuo annuncio è pronto per il 2026?" in italian and "Quasi pronto" in italian
    assert "Is your listing ready for 2026?" not in italian
    assert "Is your listing ready for 2026?" in english and "Partly ready" in english


def test_a_persian_report_reads_right_to_left_and_text_is_escaped():
    page = render_checkup(checkup(language="Persian", listing_name="آپارتمان <b>آفتابی</b>"),
                          day="2026-12-06")

    assert 'dir="rtl"' in page
    assert "هنر مهمان نوازی" in page
    assert "&lt;b&gt;آفتابی&lt;/b&gt;" in page


def test_the_free_call_link_in_the_invitation_can_be_clicked():
    page = render_checkup(checkup(invitation="Prenoti qui: https://xenia.example/consultation."),
                          day="2026-12-06")

    assert '<a href="https://xenia.example/consultation">https://xenia.example/consultation</a>.' in page
