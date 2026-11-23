"""数据库连接管理：每个请求一个连接，请求结束自动关闭。"""
import sqlite3
from pathlib import Path

from flask import current_app, g

# 默认库路径：应用根目录（quiz 包的上一层）下的 quiz.db
DEFAULT_DB = str(Path(__file__).resolve().parent.parent / "quiz.db")


def get_db():
    """获取当前请求的数据库连接。

    路径优先取 current_app.config["DATABASE"]，便于测试用临时库覆盖。
    """
    if "db" not in g:
        db_path = current_app.config.get("DATABASE", DEFAULT_DB)
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()
