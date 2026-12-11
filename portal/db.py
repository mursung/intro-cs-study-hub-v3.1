"""站点内容库：连接管理 + 首次初始化 + 示例数据。

数据库默认落在 Flask instance 目录（instance/community.db），与题库 quiz.db 分离。
测试或部署时可用 PORTAL_DATABASE 覆盖路径。
"""
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA = Path(__file__).with_name("schema.sql")

# 首次初始化时写入的示例内容；管理员登录后可在后台全部修改或删除。
DEFAULT_ZONES = [
    ("课程答疑", "课程概念、作业与实验的提问区，发帖前先看看置顶说明。", 10),
    ("组队自习", "找搭子、约自习、互相讲题。", 20),
    ("资源分享", "课件笔记、复习提纲、好用的工具。", 30),
]

DEFAULT_ANNOUNCEMENTS = [
    ("期末复习资料与题库更新说明", "important",
     "题库已同步至本学期课程范围：共 13 个章节、835 道练习，包含单选、填空／简答、术语配对与综合应用。"
     "知识浏览页可逐章查看知识结构，题库页可按章节与知识点筛选。"),
    ("知识图谱浏览开放预览", "normal",
     "「图谱浏览」已开放预览版：以章节—知识点两级结构展示课程全貌，点击节点可进入对应章节。"
     "后续会替换为可缩放、可拖拽的完整图谱。"),
    ("交流区使用说明", "normal",
     "公共大区用于课程公共讨论；如需更细分的话题，可自行新建「小区」。"
     "请勿发布与课程无关的广告内容，违规帖子会被管理员删除。"),
]


def _database_path() -> str:
    configured = current_app.config.get("PORTAL_DATABASE")
    if configured:
        return configured
    instance = Path(current_app.instance_path)
    instance.mkdir(parents=True, exist_ok=True)
    return str(instance / "community.db")


def get_db() -> sqlite3.Connection:
    """每个请求一个连接，请求结束自动关闭。"""
    if "portal_db" not in g:
        Path(current_app.instance_path).mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(_database_path())
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.portal_db = conn
    return g.portal_db


def close_db(exc=None):
    conn = g.pop("portal_db", None)
    if conn is not None:
        conn.close()


def init_db(conn: sqlite3.Connection) -> None:
    """建表并写入示例数据；重复执行安全。"""
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    _seed(conn)
    conn.commit()


def ensure_ready() -> None:
    """首次访问时初始化内容库（导入应用不产生副作用）。"""
    if current_app.config.get("PORTAL_READY"):
        return
    conn = get_db()
    init_db(conn)
    current_app.config["PORTAL_READY"] = True


def _seed(conn: sqlite3.Connection) -> None:
    """只在空库时写入示例数据。"""
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        password = current_app.config.get("ADMIN_PASSWORD") or "admin12345"
        conn.execute(
            "INSERT INTO users(username, display_name, password_hash, role) VALUES(?,?,?,?)",
            ("admin", "课程管理员", generate_password_hash(password), "admin"),
        )
        current_app.logger.info("已创建管理员账号 admin（密码见 ADMIN_PASSWORD 或 README）")

    admin_id = conn.execute("SELECT id FROM users WHERE username='admin'").fetchone()
    admin_id = admin_id[0] if admin_id else None

    if conn.execute("SELECT COUNT(*) FROM boards").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO boards(slug, name, description, kind, sort_order) VALUES(?,?,?,?,?)",
            ("lobby", "公共大区", "课程公共讨论区：通知讨论、概念辨析、学习经验都可以发在这里。", "lobby", 0),
        )
        for name, description, order in DEFAULT_ZONES:
            conn.execute(
                "INSERT INTO boards(slug, name, description, kind, created_by, sort_order) "
                "VALUES(?,?,?,?,?,?)",
                (f"zone-{order}", name, description, "zone", admin_id, order),
            )

    if conn.execute("SELECT COUNT(*) FROM announcements").fetchone()[0] == 0:
        for title, level, body in DEFAULT_ANNOUNCEMENTS:
            conn.execute(
                "INSERT INTO announcements(title, body, level, pinned, author_id) VALUES(?,?,?,?,?)",
                (title, body, level, 1 if level == "important" else 0, admin_id),
            )

    if conn.execute("SELECT COUNT(*) FROM exam_events").fetchone()[0] == 0:
        today = date.today()
        events = [
            ("章节小测（第 3–5 章）", today + timedelta(days=8), "14:00", "quiz",
             "闭卷，覆盖数据表示、数据操作与操作系统。"),
            ("课程设计选题提交", today + timedelta(days=16), "23:59", "deadline",
             "在课程平台提交选题说明与分工，逾期按缺省处理。"),
            ("期末考试", today + timedelta(days=29), "09:00", "exam",
             "闭卷，覆盖全部章节；考场与座号以教务系统为准。"),
        ]
        for title, day, clock, kind, note in events:
            conn.execute(
                "INSERT INTO exam_events(title, event_date, event_time, kind, note) VALUES(?,?,?,?,?)",
                (title, day.isoformat(), clock, kind, note),
            )

    if conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0] == 0 and admin_id:
        lobby = conn.execute("SELECT id FROM boards WHERE slug='lobby'").fetchone()
        if lobby:
            conn.execute(
                "INSERT INTO posts(board_id, user_id, title, body, pinned) VALUES(?,?,?,?,1)",
                (lobby[0], admin_id, "公共大区使用说明",
                 "这里是全站公共讨论区，发帖前请先搜索是否已有同类问题。\n"
                 "提问时写清楚章节、题号和你已经尝试过的思路，会更快得到回复。"),
            )
