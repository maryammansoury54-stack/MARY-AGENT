"""Printing the report page to PDF with the Edge browser already on the computer."""
from pathlib import Path

import pytest

from pdf import PdfFailed, PdfMaker


def fake_edge(pdf_bytes=b"%PDF-1.7 fake", code=0):
    """Stands in for Edge: writes the PDF where it is told to and records the command."""
    seen = []

    def run(command, **kwargs):
        seen.append(command)
        page = Path(command[-1].removeprefix("file:///"))
        seen.append(page.read_text(encoding="utf-8"))
        out = next(a for a in command if a.startswith("--print-to-pdf=")).split("=", 1)[1]
        if pdf_bytes:
            Path(out).write_bytes(pdf_bytes)
        return type("Done", (), {"returncode": code, "stderr": "boom"})()

    run.seen = seen
    return run


def test_the_page_is_printed_headless_and_the_pdf_bytes_come_back(tmp_path):
    browser = tmp_path / "msedge.exe"
    browser.write_bytes(b"")
    run = fake_edge()

    pdf = PdfMaker(browser=browser, run=run).make("<html>Rapporto</html>")

    assert pdf == b"%PDF-1.7 fake"
    command, page = run.seen
    assert command[0] == str(browser) and "--headless" in command
    assert page == "<html>Rapporto</html>"


def test_a_missing_browser_gives_a_clear_message(tmp_path):
    with pytest.raises(PdfFailed, match="Edge"):
        PdfMaker(browser=tmp_path / "nowhere.exe", run=fake_edge()).make("<html></html>")


def test_a_browser_that_writes_no_pdf_gives_a_clear_message(tmp_path):
    browser = tmp_path / "msedge.exe"
    browser.write_bytes(b"")
    with pytest.raises(PdfFailed, match="no PDF"):
        PdfMaker(browser=browser, run=fake_edge(pdf_bytes=None, code=1)).make("<html></html>")
