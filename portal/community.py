"""交流区：公共大区、小区（可自建）、帖子与回复。"""
from __future__ import annotations

import re

from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   url_for)
from markupsafe import Markup, escape

from .auth import current_user
from .db import ensure_ready, get_db

community = Blueprint("community", __name__, url_prefix="/community")

SLUG_OK = re.compile(r"^[a-z0-9-]{2,32}$")


def _slugify(name: str) -> str:
    """中文名也能生成稳定 slug：拼音不可用时退化为 zone-<随机数>。"""
    import secrets

    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return base if SLUG_OK.match(base or "") else f"zone-{secrets.token_hex(3)}"


def _plain(text: str) -> str:
    """帖子正文只做换行与转义，避免任何 HTML 注入。"""
    escaped = str(escape(text or ""))
    return escaped.replace("\r\n", "\n").replace("\n", "<br>")


def _board(slug: str):
    ensure_ready()
    row = get_db().execute("SELECT * FROM boards WHERE slug=?", (slug,)).fetchone()
    if row is None:
        abort(404)
    return row


def _posts_for(board_id: int, limit: int | None = None) -> list[dict]:
    sql = (
        "SELECT p.*, u.display_name AS author, "
        "(SELECT COUNT(*) FROM replies r WHERE r.post_id = p.id) AS reply_count "
        "FROM posts p LEFT JOIN users u ON u.id = p.user_id "
        "WHERE p.board_id = ? ORDER BY p.pinned DESC, datetime(p.created_at) DESC"
    )
    if limit:
        sql += f" LIMIT {int(limit)}"
    return [dict(row) for row in get_db().execute(sql, (board_id,)).fetchall()]


def _board_cards() -> list[dict]:
    rows = get_db().execute(
        "SELECT b.*, "
        "(SELECT COUNT(*) FROM posts p WHERE p.board_id = b.id) AS post_count, "
        "(SELECT MAX(created_at) FROM posts p WHERE p.board_id = b.id) AS last_post "
        "FROM boards b WHERE b.is_archived = 0 ORDER BY b.sort_order, b.id"
    ).fetchall()
    return [dict(row) for row in rows]


@community.get("")
def index():
    ensure_ready()
    boards = _board_cards()
    lobby = next((b for b in boards if b["kind"] == "lobby"), None)
    zones = [b for b in boards if b["kind"] != "lobby"]
    posts = _posts_for(lobby["id"], limit=6) if lobby else []
    total_posts = get_db().execute("SELECT COUNT(*) FROM posts").fetchone()[0]
    total_replies = get_db().execute("SELECT COUNT(*) FROM replies").fetchone()[0]
    return render_template("community/index.html", boards=boards, lobby=lobby,
                           zones=zones, posts=posts, total_posts=total_posts,
                           total_replies=total_replies)


@community.get("/b/<slug>")
def board(slug: str):
    row = _board(slug)
    posts = _posts_for(row["id"])
    return render_template("community/board.html", board=row, posts=posts,
                           boards=_board_cards())


@community.post("/b/<slug>/posts")
def create_post(slug: str):
    row = _board(slug)
    user = current_user()
    if user is None:
        return redirect(url_for("auth.login", next=url_for("community.board", slug=slug)))
    if row["is_locked"]:
        flash("这个小区已被管理员锁定，暂时不能发帖。", "error")
        return redirect(url_for("community.board", slug=slug))
    title = (request.form.get("title") or "").strip()
    body = (request.form.get("body") or "").strip()
    if not 4 <= len(title) <= 80:
        flash("标题需要 4–80 个字。", "error")
        return redirect(url_for("community.board", slug=slug))
    if len(body) > 8000:
        flash("正文过长，请精简到 8000 字以内。", "error")
        return redirect(url_for("community.board", slug=slug))
    db = get_db()
    cursor = db.execute(
        "INSERT INTO posts(board_id, user_id, title, body, last_reply_at) "
        "VALUES(?,?,?,?, datetime('now','localtime'))",
        (row["id"], user["id"], title, body),
    )
    db.commit()
    return redirect(url_for("community.post", post_id=cursor.lastrowid))


@community.get("/p/<int:post_id>")
def post(post_id: int):
    ensure_ready()
    db = get_db()
    row = db.execute(
        "SELECT p.*, b.slug, b.name AS board_name, u.display_name AS author, u.role AS author_role "
        "FROM posts p JOIN boards b ON b.id = p.board_id "
        "LEFT JOIN users u ON u.id = p.user_id WHERE p.id=?",
        (post_id,),
    ).fetchone()
    if row is None:
        abort(404)
    db.execute("UPDATE posts SET views = views + 1 WHERE id=?", (post_id,))
    db.commit()
    replies = [dict(r) for r in db.execute(
        "SELECT r.*, u.display_name AS author, u.role AS author_role FROM replies r "
        "LEFT JOIN users u ON u.id = r.user_id WHERE r.post_id=? "
        "ORDER BY datetime(r.created_at), r.id",
        (post_id,),
    ).fetchall()]
    return render_template("community/post.html", post=row, replies=replies,
                           body_html=Markup(_plain(row["body"])))


@community.post("/p/<int:post_id>/replies")
def reply(post_id: int):
    ensure_ready()
    user = current_user()
    if user is None:
        return redirect(url_for("auth.login", next=url_for("community.post", post_id=post_id)))
    body = (request.form.get("body") or "").strip()
    if not body:
        flash("回复内容不能为空。", "error")
        return redirect(url_for("community.post", post_id=post_id))
    if len(body) > 4000:
        flash("回复过长，请精简到 4000 字以内。", "error")
        return redirect(url_for("community.post", post_id=post_id))
    db = get_db()
    target = db.execute("SELECT locked, board_id FROM posts WHERE id=?", (post_id,)).fetchone()
    if target is None:
        abort(404)
    if target["locked"]:
        flash("该帖子已锁定，无法回复。", "error")
        return redirect(url_for("community.post", post_id=post_id))
    db.execute("INSERT INTO replies(post_id, user_id, body) VALUES(?,?,?)",
               (post_id, user["id"], body))
    db.execute("UPDATE posts SET last_reply_at=datetime('now','localtime') WHERE id=?", (post_id,))
    db.commit()
    return redirect(url_for("community.post", post_id=post_id) + f"#reply-{db.total_changes}")


@community.post("/boards")
def create_board():
    ensure_ready()
    user = current_user()
    if user is None:
        return redirect(url_for("auth.login", next=url_for("community.index")))
    name = (request.form.get("name") or "").strip()
    description = (request.form.get("description") or "").strip()
    if not 2 <= len(name) <= 20:
        flash("小区名称需要 2–20 个字。", "error")
        return redirect(url_for("community.index"))
    db = get_db()
    if db.execute("SELECT 1 FROM boards WHERE name=?", (name,)).fetchone():
        flash("已经有同名的小区了，换一个名字试试。", "error")
        return redirect(url_for("community.index"))
    slug = _slugify(name)
    while db.execute("SELECT 1 FROM boards WHERE slug=?", (slug,)).fetchone():
        slug = _slugify(name + "-")
    db.execute(
        "INSERT INTO boards(slug, name, description, kind, created_by, sort_order) "
        "VALUES(?,?,?,?,?,?)",
        (slug, name, description[:120] or f"{name}的讨论区。", "zone", user["id"], 100),
    )
    db.commit()
    flash(f"小区「{name}」已创建。", "ok")
    return redirect(url_for("community.board", slug=slug))
