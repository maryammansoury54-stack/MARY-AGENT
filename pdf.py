"""Print the report page to PDF with Microsoft Edge, which Windows already has (no install)."""
import subprocess
import tempfile
from pathlib import Path

EDGE_PLACES = (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
)


class PdfFailed(Exception):
    pass


def find_edge():
    return next((p for p in EDGE_PLACES if p.exists()), EDGE_PLACES[0])


class PdfMaker:
    def __init__(self, browser=None, run=subprocess.run):
        self.browser = Path(browser) if browser else find_edge()
        self.run = run

    def make(self, html):
        if not self.browser.exists():
            raise PdfFailed(f"Microsoft Edge was not found at {self.browser}; the PDF cannot be made")
        with tempfile.TemporaryDirectory() as folder:
            page, out = Path(folder) / "report.html", Path(folder) / "report.pdf"
            page.write_text(html, encoding="utf-8")
            try:
                done = self.run([str(self.browser), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                                 f"--user-data-dir={Path(folder) / 'profile'}",
                                 f"--print-to-pdf={out}", page.as_uri()],
                                capture_output=True, text=True, timeout=120)
            except (OSError, subprocess.TimeoutExpired) as e:
                raise PdfFailed(f"Edge could not print the report ({e})") from e
            if not out.exists() or out.stat().st_size == 0:
                raise PdfFailed(f"Edge made no PDF (exit code {done.returncode}: {done.stderr or ''}".strip()[:300] + ")")
            return out.read_bytes()
