"""站点主路由：首页、学习总览、图谱浏览、知识浏览、错题本、日历。"""
from __future__ import annotations

from datetime import date

from flask import (Blueprint, abort, redirect, render_template, request, url_for)

from knowledge_map import CHAPTERS, LEARNING_CHAPTERS, POINTS
from . import stats
from .auth import current_user
from .db import ensure_ready, get_db

site = Blueprint("site", __name__)

NAV = (
    ("site.home", "首页", "home"),
    ("community.index", "交流区", "community"),
    ("site.map_view", "图谱浏览", "map"),
    ("site.overview", "学习总览", "overview"),
    ("site.knowledge", "知识浏览", "knowledge"),
    ("quiz", "题库刷题", "quiz"),
    ("site.wrongbook", "错题本", "wrongbook"),
)


def _events() -> list[dict]:
    ensure_ready()
    rows = get_db().execute(
        "SELECT * FROM exam_events ORDER BY event_date, event_time"
    ).fetchall()
    return [dict(row) for row in rows]


def _announcements(limit: int | None = None) -> list[dict]:
    ensure_ready()
    sql = ("SELECT a.*, u.display_name AS author FROM announcements a "
           "LEFT JOIN users u ON u.id = a.author_id "
           "WHERE (a.starts_at IS NULL OR a.starts_at <= datetime('now','localtime')) "
           "AND (a.ends_at IS NULL OR a.ends_at >= datetime('now','localtime')) "
           "ORDER BY a.pinned DESC, datetime(a.created_at) DESC")
    if limit:
        sql += f" LIMIT {int(limit)}"
    return [dict(row) for row in get_db().execute(sql).fetchall()]


def _chapter_cards() -> list[dict]:
    data = stats.collect()
    by_id = {chapter["id"]: chapter for chapter in data["chapters"]}
    cards = []
    for chapter in LEARNING_CHAPTERS:
        info = by_id.get(chapter["id"], {})
        cards.append({
            "id": chapter["id"],
            "title": chapter["title"],
            "group": chapter.get("group", "基础篇"),
            "number": info.get("number", ""),
            "points": len(chapter["points"]),
            "question_total": info.get("question_total", 0),
            "progress": info.get("progress", 0),
            "mastered": info.get("mastered", 0),
            "learning": info.get("learning", 0),
            "untouched": info.get("untouched", 0),
            "preview": [point["title"] for point in chapter["points"][:4]],
        })
    return cards


def _recent_posts(limit: int = 5) -> list[dict]:
    ensure_ready()
    rows = get_db().execute(
        "SELECT p.id, p.title, p.pinned, p.created_at, u.display_name AS author, "
        "(SELECT COUNT(*) FROM replies r WHERE r.post_id = p.id) AS reply_count "
        "FROM posts p LEFT JOIN users u ON u.id = p.user_id "
        "ORDER BY p.pinned DESC, datetime(p.created_at) DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [dict(row) for row in rows]


@site.get("/")
def home():
    data = stats.collect()
    events = _events()
    return render_template(
        "home.html",
        data=data,
        announcements=_announcements(limit=4),
        events=events,
        upcoming=stats.upcoming(events, limit=3),
        calendar=stats.calendar_month(date.today().year, date.today().month, events),
        chapter_cards=_chapter_cards()[:4],
        recent_posts=_recent_posts(),
        user=current_user(),
        nav=NAV,
    )


@site.get("/overview")
def overview():
    data = stats.collect()
    return render_template("overview.html", data=data, nav=NAV,
                           chapters=_chapter_cards(), user=current_user())


@site.get("/map")
def map_view():
    cards = _chapter_cards()
    groups = {}
    for card in cards:
        groups.setdefault(card["group"], []).append(card)
    return render_template("map.html", groups=groups, nav=NAV,
                           data=stats.collect(), user=current_user())


@site.get("/knowledge")
def knowledge():
    q = (request.args.get("q") or "").strip()
    chapter_filter = request.args.get("chapter") or ""
    rows = []
    for chapter in LEARNING_CHAPTERS:
        if chapter_filter and chapter["id"] != chapter_filter:
            continue
        for point in chapter["points"]:
            haystack = f"{point['title']} {point.get('concept', '')} {chapter['title']}"
            if q and q not in haystack:
                continue
            rows.append({
                "id": point["id"],
                "title": point["title"],
                "concept": point.get("concept", ""),
                "chapter": chapter["id"],
                "chapter_title": chapter["title"],
                "number": chapter["id"][2:] if chapter["id"].startswith("ch") else "补充",
                "group": chapter.get("group", "基础篇"),
            })
    chapters = [{"id": c["id"], "title": c["title"]} for c in LEARNING_CHAPTERS]
    return render_template("knowledge.html", rows=rows, q=q, chapters=chapters,
                           chapter_filter=chapter_filter, nav=NAV,
                           user=current_user(), total=len(rows))


@site.get("/knowledge/<point_id>")
def knowledge_detail(point_id: str):
    if point_id not in POINTS:
        abort(404)
    chapter_code, title = POINTS[point_id]
    chapter = CHAPTERS[chapter_code]
    point = next(p for p in chapter["points"] if p["id"] == point_id)
    data = stats.collect()
    bucket = data["points"].get(point_id, {})
    index = next((i for i, p in enumerate(chapter["points"]) if p["id"] == point_id), 0)
    siblings = chapter["points"]
    prev_point = siblings[index - 1] if index > 0 else None
    next_point = siblings[index + 1] if index + 1 < len(siblings) else None
    return render_template("knowledge_detail.html", point=point, chapter=chapter,
                           bucket=bucket, prev_point=prev_point,
                           next_point=next_point, nav=NAV, user=current_user())


@site.get("/wrongbook")
def wrongbook():
    data = stats.collect()
    return render_template("wrongbook.html", data=data, nav=NAV, user=current_user())


@site.get("/calendar")
def calendar():
    month = request.args.get("month") or date.today().strftime("%Y-%m")
    try:
        year, mon = (int(part) for part in month.split("-")[:2])
        date(year, mon, 1)
    except (ValueError, TypeError):
        year, mon = date.today().year, date.today().month
    events = _events()
    return render_template("calendar.html", nav=NAV, user=current_user(),
                           calendar=stats.calendar_month(year, mon, events),
                           events=events, upcoming=stats.upcoming(events, limit=12))
