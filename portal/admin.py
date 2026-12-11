"""管理后台：站点数据总览、公告、考试节点、小区与帖子管理。"""
from __future__ import annotations

from datetime import date

from flask import (Blueprint, flash, redirect, render_template, request, url_for)

from . import stats
from .auth import admin_required, current_user
from .db import ensure_ready, get_db

admin = Blueprint("admin", __name__, url_prefix="/admin")


@admin.get("")
@admin_required
def dashboard():
    ensure_ready()
    db = get_db()
    data = stats.collect()
    counters = {
        "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "posts": db.execute("SELECT COUNT(*) FROM posts").fetchone()[0],
        "replies": db.execute("SELECT COUNT(*) FROM replies").fetchone()[0],
        "boards": db.execute("SELECT COUNT(*) FROM boards").fetchone()[0],
        "announcements": db.execute("SELECT COUNT(*) FROM announcements").fetchone()[0],
        "events": db.execute("SELECT COUNT(*) FROM exam_events").fetchone()[0],
    }
    recent_posts = [dict(r) for r in db.execute(
        "SELECT p.id, p.title, p.created_at, b.name AS board_name, "
        "u.display_name AS author FROM posts p JOIN boards b ON b.id = p.board_id "
        "LEFT JOIN users u ON u.id = p.user_id ORDER BY datetime(p.created_at) DESC LIMIT 8"
    ).fetchall()]
    return render_template("admin/dashboard.html", data=data, counters=counters,
                           recent_posts=recent_posts, user=current_user())


@admin.route("/announcements", methods=["GET", "POST"])
@admin_required
def announcements():
    ensure_ready()
    db = get_db()
    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        body = (request.form.get("body") or "").strip()
        level = request.form.get("level") or "normal"
        pinned = 1 if request.form.get("pinned") else 0
        if level not in ("normal", "important", "event"):
            level = "normal"
        if not title:
            flash("公告标题不能为空。", "error")
        else:
            db.execute(
                "INSERT INTO announcements(title, body, level, pinned, author_id) "
                "VALUES(?,?,?,?,?)",
                (title[:80], body[:4000], level, pinned, current_user()["id"]),
            )
            db.commit()
            flash("公告已发布。", "ok")
        return redirect(url_for("admin.announcements"))
    rows = [dict(r) for r in db.execute(
        "SELECT * FROM announcements ORDER BY pinned DESC, datetime(created_at) DESC"
    ).fetchall()]
    return render_template("admin/announcements.html", rows=rows, user=current_user())


@admin.post("/announcements/<int:ann_id>/delete")
@admin_required
def delete_announcement(ann_id: int):
    ensure_ready()
    db = get_db()
    db.execute("DELETE FROM announcements WHERE id=?", (ann_id,))
    db.commit()
    flash("公告已删除。", "ok")
    return redirect(url_for("admin.announcements"))


@admin.post("/announcements/<int:ann_id>/pin")
@admin_required
def pin_announcement(ann_id: int):
    ensure_ready()
    db = get_db()
    db.execute("UPDATE announcements SET pinned = 1 - pinned WHERE id=?", (ann_id,))
    db.commit()
    return redirect(url_for("admin.announcements"))


@admin.route("/events", methods=["GET", "POST"])
@admin_required
def events():
    ensure_ready()
    db = get_db()
    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        day = request.form.get("event_date") or ""
        clock = request.form.get("event_time") or ""
        kind = request.form.get("kind") or "exam"
        note = (request.form.get("note") or "").strip()
        if kind not in ("exam", "quiz", "deadline", "lecture"):
            kind = "exam"
        try:
            date.fromisoformat(day)
        except ValueError:
            flash("日期格式不正确。", "error")
            return redirect(url_for("admin.events"))
        if not title:
            flash("节点标题不能为空。", "error")
            return redirect(url_for("admin.events"))
        db.execute(
            "INSERT INTO exam_events(title, event_date, event_time, kind, note) "
            "VALUES(?,?,?,?,?)",
            (title[:80], day, clock[:5], kind, note[:400]),
        )
        db.commit()
        flash("考试节点已添加。", "ok")
        return redirect(url_for("admin.events"))
    rows = [dict(r) for r in db.execute(
        "SELECT * FROM exam_events ORDER BY event_date, event_time"
    ).fetchall()]
    return render_template("admin/events.html", rows=rows, user=current_user())


@admin.post("/events/<int:event_id>/delete")
@admin_required
def delete_event(event_id: int):
    ensure_ready()
    db = get_db()
    db.execute("DELETE FROM exam_events WHERE id=?", (event_id,))
    db.commit()
    flash("节点已删除。", "ok")
    return redirect(url_for("admin.events"))


@admin.get("/boards")
@admin_required
def boards():
    ensure_ready()
    db = get_db()
    rows = [dict(r) for r in db.execute(
        "SELECT b.*, (SELECT COUNT(*) FROM posts p WHERE p.board_id = b.id) AS post_count "
        "FROM boards b ORDER BY b.sort_order, b.id"
    ).fetchall()]
    return render_template("admin/boards.html", rows=rows, user=current_user())


@admin.post("/boards/<int:board_id>/<action>")
@admin_required
def board_action(board_id: int, action: str):
    ensure_ready()
    db = get_db()
    if action == "lock":
        db.execute("UPDATE boards SET is_locked = 1 - is_locked WHERE id=?", (board_id,))
    elif action == "archive":
        db.execute("UPDATE boards SET is_archived = 1 - is_archived WHERE id=?", (board_id,))
    elif action == "delete":
        db.execute("DELETE FROM boards WHERE id=?", (board_id,))
    db.commit()
    flash("小区状态已更新。", "ok")
    return redirect(url_for("admin.boards"))


@admin.post("/posts/<int:post_id>/<action>")
@admin_required
def post_action(post_id: int, action: str):
    ensure_ready()
    db = get_db()
    if action == "pin":
        db.execute("UPDATE posts SET pinned = 1 - pinned WHERE id=?", (post_id,))
    elif action == "lock":
        db.execute("UPDATE posts SET locked = 1 - locked WHERE id=?", (post_id,))
    elif action == "delete":
        db.execute("DELETE FROM posts WHERE id=?", (post_id,))
    db.commit()
    flash("帖子状态已更新。", "ok")
    return redirect(request.referrer or url_for("admin.dashboard"))
