"""Shared learning topics and stable question-to-topic links; no database migration."""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "learning"
LEARNING_CHAPTERS = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))
CHAPTERS = {c["id"]: c for c in LEARNING_CHAPTERS}
POINTS = {p["id"]: (c["id"], p["title"]) for c in LEARNING_CHAPTERS for p in c["points"]}
QUESTION_POINTS = json.loads((ROOT / "question_map.json").read_text(encoding="utf-8"))["question_points"]


def knowledge_ids_for(chapter_code, question_id, metadata=None):
    """Prefer reviewed links; retain metadata support for newly imported questions."""
    candidates = QUESTION_POINTS.get(question_id, (metadata or {}).get("knowledge_ids", []))
    return list(dict.fromkeys(p for p in candidates if p in POINTS and POINTS[p][0] == chapter_code))


def catalog_with_practice(rows):
    """Count only questions present in the current database, including future imports."""
    catalog = copy.deepcopy(LEARNING_CHAPTERS)
    chapters = {c["id"]: c for c in catalog}
    points = {p["id"]: p for c in catalog for p in c["points"]}
    for chapter in catalog:
        chapter.update(question_count=0, unmapped_count=0)
        for point in chapter["points"]:
            point.update(question_count=0, practice_mapped=False)
    for row in rows:
        chapter = chapters.get(row["chapter_code"])
        if chapter is None:
            continue
        chapter["question_count"] += 1
        meta = json.loads(row["metadata_json"] or "{}")
        ids = knowledge_ids_for(row["chapter_code"], row["ext_id"], meta)
        if not ids:
            chapter["unmapped_count"] += 1
        for ident in ids:
            points[ident]["question_count"] += 1
            points[ident]["practice_mapped"] = True
    return catalog
