"""会话登录：注册、登录、退出，以及登录态装饰器。"""
from __future__ import annotations

import re
import sqlite3

from flask import (Blueprint, flash, redirect, render_template, request, session,
                   url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from .db import ensure_ready, get_db

auth = Blueprint("auth", __name__)

USERNAME = re.compile(r"^[A-Za-z0-9_\u4e00-\u9fa5]{2,20}$")


def current_user():
    """从 session 读取当前用户（每次请求读库，保证权限变更即时生效）。"""
    uid = session.get("uid")
    if not uid:
        return None
    ensure_ready()
    row = get_db().execute(
        "SELECT id, username, display_name, role FROM users WHERE id=?", (uid,)
    ).fetchone()
    if row is None:
        session.pop("uid", None)
        return None
    return dict(row)


def is_admin() -> bool:
    user = current_user()
    return bool(user and user["role"] == "admin")


def login_required(view):
    from functools import wraps

    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("auth.login", next=request.full_path))
        return view(*args, **kwargs)

    return wrapper


def admin_required(view):
    from functools import wraps

    @wraps(view)
    def wrapper(*args, **kwargs):
        user = current_user()
        if user is None:
            return redirect(url_for("auth.login", next=request.full_path))
        if user["role"] != "admin":
            flash("需要管理员权限才能进入后台。", "error")
            return redirect(url_for("site.home"))
        return view(*args, **kwargs)

    return wrapper


@auth.route("/login", methods=["GET", "POST"])
def login():
    ensure_ready()
    if request.method == "GET":
        return render_template("login.html", mode="login",
                               next=request.args.get("next", ""))
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    target = request.form.get("next") or url_for("site.home")
    if not target.startswith("/"):
        target = url_for("site.home")
    row = get_db().execute(
        "SELECT id, password_hash FROM users WHERE username=?", (username,)
    ).fetchone()
    if row is None or not check_password_hash(row["password_hash"], password):
        flash("用户名或密码不正确。", "error")
        return render_template("login.html", mode="login", next=target,
                               username=username), 401
    session.clear()
    session["uid"] = row["id"]
    db = get_db()
    db.execute("UPDATE users SET last_seen_at=datetime('now','localtime') WHERE id=?",
               (row["id"],))
    db.commit()
    return redirect(target)


@auth.route("/register", methods=["GET", "POST"])
def register():
    ensure_ready()
    if request.method == "GET":
        return render_template("login.html", mode="register",
                               next=request.args.get("next", ""))
    username = (request.form.get("username") or "").strip()
    display_name = (request.form.get("display_name") or "").strip() or username
    password = request.form.get("password") or ""
    confirm = request.form.get("confirm") or ""
    target = request.form.get("next") or url_for("site.home")
    if not target.startswith("/"):
        target = url_for("site.home")
    error = None
    if not USERNAME.match(username):
        error = "用户名需为 2–20 位中文、字母、数字或下划线。"
    elif len(password) < 8:
        error = "密码至少 8 位。"
    elif password != confirm:
        error = "两次输入的密码不一致。"
    if error is None:
        try:
            cursor = get_db().execute(
                "INSERT INTO users(username, display_name, password_hash) VALUES(?,?,?)",
                (username, display_name[:24], generate_password_hash(password)),
            )
            get_db().commit()
        except sqlite3.IntegrityError:
            error = "这个用户名已经被注册了。"
        else:
            session.clear()
            session["uid"] = cursor.lastrowid
            flash(f"欢迎加入，{display_name}！", "ok")
            return redirect(target)
    return render_template("login.html", mode="register", next=target,
                           username=username, display_name=display_name,
                           error=error), 400


@auth.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("site.home"))
