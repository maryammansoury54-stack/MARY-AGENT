"""Local web chat for Mary (only reachable from this computer)."""
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

STATIC = Path(__file__).parent / "static"


def create_app(mary):
    app = Flask(__name__, static_folder=None)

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

    return app
