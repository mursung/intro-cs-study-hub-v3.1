from pathlib import Path
import json

from flask import Blueprint, abort, render_template, request, send_from_directory

ROOT = Path(__file__).parent
learning = Blueprint("learning", __name__, template_folder="templates")
CHAPTERS = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))


@learning.context_processor
def pdf_availability():
    return {
        "available_pdfs": {
            chapter["id"] for chapter in CHAPTERS
            if (ROOT / "slides" / chapter["file"]).is_file()
        }
    }


@learning.get("/chapters")
def chapters():
    query = request.args.get("q", "").strip()
    items = [
        chapter for chapter in CHAPTERS
        if not query or query.lower() in (
            chapter["title"] + str(chapter["points"])
        ).lower()
    ]
    return render_template(
        "learning.html", chapters=items, selected=None, q=query, slides=False
    )


@learning.get("/chapters/<chapter_id>")
def chapter(chapter_id):
    selected = next((item for item in CHAPTERS if item["id"] == chapter_id), None)
    if selected is None:
        abort(404)
    return render_template(
        "learning.html", chapters=CHAPTERS, selected=selected, q="", slides=False
    )


@learning.get("/slides")
def slides():
    return render_template(
        "learning.html", chapters=CHAPTERS, selected=None, q="", slides=True
    )


@learning.get("/slides/<chapter_id>/pdf")
def pdf(chapter_id):
    selected = next((item for item in CHAPTERS if item["id"] == chapter_id), None)
    if selected is None:
        abort(404)
    if not (ROOT / "slides" / selected["file"]).is_file():
        return render_template(
            "learning.html", chapters=CHAPTERS, selected=selected, q="",
            slides=True, missing_pdf=True
        ), 404
    return send_from_directory(ROOT / "slides", selected["file"])
