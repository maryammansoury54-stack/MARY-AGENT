"""Local web chat for Mary (only reachable from this computer)."""
from pathlib import Path

from pdf import PdfFailed

from flask import Flask, jsonify, request, send_file, send_from_directory

STATIC = Path(__file__).parent / "static"

LOCAL_HOSTS = {"127.0.0.1", "localhost"}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _refusal():
    """Why a request is not served, or None. Only Mary's own page on this computer may use the API."""
    # Another host name means DNS rebinding: an outside site that points its own name at 127.0.0.1.
    if request.host.rsplit(":", 1)[0].lower() not in LOCAL_HOSTS:
        return "unknown host"
    if request.method in SAFE_METHODS:
        return None
    # A button pressed on another site (CSRF). Browsers send Origin with every POST/PATCH/DELETE,
    # and Sec-Fetch-Site when they know it; a request with neither is not from a browser page.
    origin = request.headers.get("Origin")
    if origin is not None and origin != f"{request.scheme}://{request.host}":
        return "cross-site request"
    if request.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
        return "cross-site request"
    return None


def create_app(mary):
    app = Flask(__name__, static_folder=None)

    @app.before_request
    def only_marys_own_page():
        reason = _refusal()
        if reason:
            return jsonify({"error": reason}), 403

    @app.get("/")
    def index():
        return send_from_directory(STATIC, "index.html")

    @app.get("/api/history")
    def history():
        return jsonify(mary.memory.load_history("web"))

    @app.post("/api/chat")
    def chat():
        text = (request.get_json(silent=True) or {}).get("message", "").strip()
        if not text:
            return jsonify({"error": "empty message"}), 400
        return jsonify({"reply": mary.chat("web", text)})

    @app.post("/api/reset")
    def reset():
        mary.reset("web")
        return jsonify({"ok": True})

    @app.get("/api/memory")
    def memory():
        return jsonify(mary.memory.facts())

    @app.delete("/api/memory/<int:fact_id>")
    def forget(fact_id):
        return jsonify({"ok": mary.memory.remove_fact(fact_id)})

    @app.get("/api/reminders")
    def reminders():
        return jsonify(mary.cases.upcoming_reminders())

    @app.get("/api/cases")
    def cases():
        q = request.args.get("q", "").strip()
        return jsonify(mary.cases.search(q) if q else mary.cases.list())

    @app.get("/api/cases/<int:case_id>")
    def case(case_id):
        found = mary.cases.get(case_id)
        return (jsonify(found), 200) if found else (jsonify({"error": "no such case file"}), 404)

    @app.patch("/api/cases/<int:case_id>")
    def edit_case(case_id):
        body = request.get_json(silent=True) or {}
        if not mary.cases.get(case_id):
            return jsonify({"error": "no such case file"}), 404
        try:
            mary.cases.edit(case_id, body)  # all-or-nothing; an empty follow_up_date clears it
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        return jsonify(mary.cases.get(case_id))

    def _draft_action(draft_id, act):
        draft = mary.cases.draft(draft_id)
        if not draft:
            return jsonify({"error": "no such draft"}), 404
        try:
            act(draft_id)
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        except PdfFailed as e:
            return jsonify({"error": str(e)}), 502
        return jsonify(mary.cases.get(draft["case_id"]))

    @app.post("/api/drafts/<int:draft_id>/approve")
    def approve_draft(draft_id):
        return _draft_action(draft_id, mary.approve_checkup)

    @app.post("/api/drafts/<int:draft_id>/sent")
    def draft_sent(draft_id):
        return _draft_action(draft_id, mary.cases.mark_draft_sent)

    @app.post("/api/drafts/<int:draft_id>/discard")
    def discard_draft(draft_id):
        return _draft_action(draft_id, mary.cases.discard_draft)

    @app.get("/api/drafts/<int:draft_id>/pdf")
    def draft_pdf(draft_id):
        draft = mary.cases.draft(draft_id)
        path = mary.checkup_pdf_path(draft_id)
        if not draft or draft["status"] not in ("approved", "sent") or not path.is_file():
            return jsonify({"error": "this draft has no approved PDF"}), 404
        return send_file(path, mimetype="application/pdf", download_name=f"xenia-checkup-{draft_id}.pdf")

    return app
