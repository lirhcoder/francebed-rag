"""
France Bed Knowledge Search — Web UI

Simple Flask app that provides a chat-like interface for searching
the France Bed knowledge base. No API key needed — runs entirely locally.

Usage:
    source .venv/bin/activate
    python web/app.py
    # Open http://localhost:5000
"""

import sys
from pathlib import Path

# Setup imports
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "pipeline"))

from flask import Flask, render_template, request, jsonify
from index_builder import hybrid_search

app = Flask(__name__)

# Command → content_type mapping
SEARCH_COMMANDS = {
    "products": {"content_type_filter": "product"},
    "care": "care",
    "guides": {"content_type_filter": "guide"},
    "services": {"content_type_filter": "service"},
    "company": "company",
    "glossary": {"content_type_filter": "glossary"},
    "all": {},
}


def search_care(query, top_k):
    guide_results = hybrid_search(query, top_k=top_k, content_type_filter="guide")
    glossary_results = hybrid_search(query, top_k=2, content_type_filter="glossary")
    faq_results = hybrid_search(query, top_k=2, content_type_filter="faq")
    seen = set()
    merged = []
    for r in guide_results + glossary_results + faq_results:
        if r["chunk_id"] not in seen:
            seen.add(r["chunk_id"])
            merged.append(r)
    merged.sort(key=lambda x: x["score"], reverse=True)
    return merged[:top_k]


def search_company(query, top_k):
    company_results = hybrid_search(query, top_k=top_k, content_type_filter="company")
    press_results = hybrid_search(query, top_k=2, content_type_filter="press")
    seen = set()
    merged = []
    for r in company_results + press_results:
        if r["chunk_id"] not in seen:
            seen.add(r["chunk_id"])
            merged.append(r)
    merged.sort(key=lambda x: x["score"], reverse=True)
    return merged[:top_k]


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/search", methods=["POST"])
def api_search():
    data = request.get_json()
    query = data.get("query", "").strip()
    command = data.get("command", "all")
    top_k = int(data.get("top_k", 5))

    if not query:
        return jsonify({"error": "query is required"}), 400

    # Execute search
    if command == "care":
        results = search_care(query, top_k)
    elif command == "company":
        results = search_company(query, top_k)
    elif command in SEARCH_COMMANDS:
        filters = SEARCH_COMMANDS[command]
        if isinstance(filters, dict):
            results = hybrid_search(query, top_k=top_k, **filters)
        else:
            results = hybrid_search(query, top_k=top_k)
    else:
        results = hybrid_search(query, top_k=top_k)

    # Format response
    formatted = []
    for r in results:
        formatted.append({
            "file_path": r["file_path"],
            "text": r["text"][:800],
            "score": round(r["score"], 4),
            "title": r["metadata"].get("title", ""),
            "content_type": r["metadata"].get("content_type", ""),
            "source_url": r["metadata"].get("source_url", ""),
        })

    return jsonify({"results": formatted, "query": query, "command": command})


if __name__ == "__main__":
    print("Loading embedding model on startup...")
    # Warm up the embedding model
    hybrid_search("テスト", top_k=1)
    print("Model loaded. Starting server...")
    print("Open http://localhost:5001")
    app.run(host="0.0.0.0", port=5001, debug=False)
