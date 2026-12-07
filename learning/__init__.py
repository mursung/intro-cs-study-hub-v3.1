from pathlib import Path

from flask import Blueprint, abort, render_template, request, send_from_directory

from knowledge_map import LEARNING_CHAPTERS as CHAPTERS, catalog_with_practice
from .mindmap import build_mindmap

ROOT = Path(__file__).parent
learning = Blueprint("learning", __name__, template_folder="templates")


def practice_catalog():
    from quiz.db import get_db
    rows = get_db().execute(
        "SELECT q.ext_id,c.code AS chapter_code,d.metadata_json FROM questions q "
        "JOIN chapters c ON c.id=q.chapter_id "
        "LEFT JOIN question_details d ON d.question_id=q.id"
    ).fetchall()
    return catalog_with_practice(rows)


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
        chapter for chapter in practice_catalog()
        if not query or query.lower() in (
            chapter["title"] + str(chapter["points"])
        ).lower()
    ]
    return render_template(
        "learning.html", chapters=items, selected=None, q=query, slides=False
    )


@learning.get("/chapters/<chapter_id>")
def chapter(chapter_id):
    catalog = practice_catalog()
    selected = next((item for item in catalog if item["id"] == chapter_id), None)
    if selected is None:
        abort(404)
    return render_template(
        "learning.html", chapters=catalog, selected=selected, q="", slides=False,
        mindmap=build_mindmap(selected)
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
