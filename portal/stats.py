"""学习数据聚合：章节/知识点掌握度、正确率、连击、错题与近期活动。

数据来源：
- 课程结构：learning/content.json（经 knowledge_map 读取）
- 答题记录：quiz.db 的 questions / submissions 表
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta

from flask import current_app

from knowledge_map import CHAPTERS, LEARNING_CHAPTERS, POINTS, QUESTION_POINTS

# 章节分组，仅用于首页/总览的展示归类
GROUPS = ("基础篇", "进阶篇", "专题篇")


def _db_path() -> str:
    from quiz.db import DEFAULT_DB

    return current_app.config.get("DATABASE", DEFAULT_DB)


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def _chapter_meta() -> dict:
    """章节静态信息（编号、标题、分组、知识点数）。"""
    meta = {}
    for index, chapter in enumerate(LEARNING_CHAPTERS):
        code = chapter["id"]
        meta[code] = {
            "id": code,
            "title": chapter["title"],
            "group": chapter.get("group", "基础篇"),
            "file": chapter.get("file", ""),
            "order": index,
            "point_total": len(chapter["points"]),
            "number": _chapter_number(code),
        }
    return meta


def _chapter_number(code: str) -> str:
    if code.startswith("ch") and code[2:].isdigit():
        return str(int(code[2:]))
    return "补充"


def _question_rows(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    try:
        return conn.execute(
            "SELECT q.id, q.ext_id, q.qtype, q.stem, c.code AS chapter_code "
            "FROM questions q JOIN chapters c ON c.id = q.chapter_id"
        ).fetchall()
    except sqlite3.Error:
        return []


def _submission_rows(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    try:
        return conn.execute(
            "SELECT id, question_id, answer, correct, created_at FROM submissions "
            "ORDER BY datetime(created_at), id"
        ).fetchall()
    except sqlite3.Error:
        return []


def _review_rows(conn: sqlite3.Connection) -> dict:
    try:
        rows = conn.execute(
            "SELECT s.question_id, r.assessment FROM submissions s "
            "JOIN submission_reviews r ON r.submission_id = s.id"
        ).fetchall()
    except sqlite3.Error:
        return {}
    return {row["question_id"]: row["assessment"] for row in rows}


def _parse_date(value: str) -> date | None:
    try:
        return datetime.fromisoformat(str(value)[:19]).date()
    except (TypeError, ValueError):
        return None


def collect() -> dict:
    """一次性聚合全部学习数据，供总览 / 首页 / 错题本共用。"""
    meta = _chapter_meta()
    conn = connect()
    try:
        questions = _question_rows(conn)
        submissions = _submission_rows(conn)
        reviews = _review_rows(conn)
    finally:
        conn.close()

    # 每题最近一次作答
    latest: dict[int, sqlite3.Row] = {}
    for row in submissions:
        latest[row["question_id"]] = row

    # 题目 -> 知识点（优先人工映射，其次题目元数据）
    point_of_question: dict[int, str] = {}
    for question in questions:
        ids = QUESTION_POINTS.get(question["ext_id"]) or []
        if ids:
            point_of_question[question["id"]] = ids[0]

    point_stats = {pid: {"mastered": 0, "learning": 0, "untouched": 0, "total": 0}
                   for pid in POINTS}
    for question in questions:
        pid = point_of_question.get(question["id"])
        if not pid:
            continue
        bucket = point_stats[pid]
        bucket["total"] += 1
        row = latest.get(question["id"])
        if row is None:
            bucket["untouched"] += 1
        elif row["correct"] == 1:
            bucket["mastered"] += 1
        else:
            bucket["learning"] += 1

    chapters = []
    for code, info in meta.items():
        chapter_points = [p["id"] for p in CHAPTERS[code]["points"]]
        totals = {"mastered": 0, "learning": 0, "untouched": 0, "total": 0}
        for pid in chapter_points:
            for key, value in point_stats[pid].items():
                totals[key] += value
        touched = totals["mastered"] + totals["learning"]
        chapters.append({
            **info,
            "points": chapter_points,
            "question_total": totals["total"],
            "mastered": totals["mastered"],
            "learning": totals["learning"],
            "untouched": totals["untouched"],
            "progress": round(totals["mastered"] * 100 / totals["total"]) if totals["total"] else 0,
            "touched": touched,
            "point_mastered": sum(1 for pid in chapter_points if _point_mastered(point_stats[pid])),
            "point_learning": sum(1 for pid in chapter_points if _point_learning(point_stats[pid])),
        })

    graded = [row for row in submissions if row["correct"] in (0, 1)]
    correct = sum(1 for row in graded if row["correct"] == 1)
    today = date.today()
    daily = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        count = sum(1 for row in graded if _parse_date(row["created_at"]) == day)
        daily.append({"date": day.isoformat(), "label": day.strftime("%m/%d"),
                      "weekday": "一二三四五六日"[day.weekday()], "count": count,
                      "today": day == today})

    active_days = {_parse_date(row["created_at"]) for row in graded}
    active_days.discard(None)
    streak, cursor = 0, today
    if cursor not in active_days and cursor - timedelta(days=1) in active_days:
        cursor -= timedelta(days=1)
    while cursor in active_days:
        streak += 1
        cursor -= timedelta(days=1)

    # 错题：最近一次未答对；自评「需要再练」也计入
    wrong = []
    for question in questions:
        row = latest.get(question["id"])
        if row is None:
            continue
        if row["correct"] == 0 or reviews.get(question["id"]) == "revisit":
            meta_row = meta.get(question["chapter_code"], {})
            wrong.append({
                "question_id": question["id"],
                "ext_id": question["ext_id"],
                "chapter": question["chapter_code"],
                "chapter_title": meta_row.get("title", ""),
                "number": meta_row.get("number", "补充"),
                "point": point_of_question.get(question["id"]),
                "point_title": POINTS[point_of_question[question["id"]]][1]
                                if point_of_question.get(question["id"]) else "",
                "answered_at": row["created_at"],
            })

    recent = []
    for row in reversed(submissions[-8:]):
        question = next((q for q in questions if q["id"] == row["question_id"]), None)
        if question is None:
            continue
        pid = point_of_question.get(question["id"])
        stem = (question["stem"] or "").strip().replace("\n", " ")
        recent.append({
            "question_id": question["id"],
            "stem": (stem[:60] + "…") if len(stem) > 60 else stem,
            "chapter": question["chapter_code"],
            "chapter_title": meta.get(question["chapter_code"], {}).get("title", ""),
            "point": pid,
            "point_title": POINTS[pid][1] if pid else "",
            "correct": row["correct"],
            "at": row["created_at"],
        })

    point_total = len(POINTS)
    covered_points = sum(1 for pid in POINTS if point_stats[pid]["total"])
    mastered_points = sum(1 for pid in POINTS if _point_mastered(point_stats[pid]))
    learning_points = sum(1 for pid in POINTS if _point_learning(point_stats[pid]))
    untouch_points = point_total - mastered_points - learning_points

    next_step = _recommend(chapters, point_stats)

    return {
        "chapters": chapters,
        "points": point_stats,
        "point_total": point_total,
        "point_covered": covered_points,
        "point_mastered": mastered_points,
        "point_learning": learning_points,
        "point_untouched": untouch_points,
        "mastery": round(mastered_points * 100 / point_total) if point_total else 0,
        "question_total": len(questions),
        "answered": len(latest),
        "graded": len(graded),
        "correct": correct,
        "accuracy": round(correct * 100 / len(graded)) if graded else 0,
        "daily": daily,
        "streak": streak,
        "wrong": wrong,
        "wrong_count": len(wrong),
        "recent": recent,
        "next_step": next_step,
        "today": today.isoformat(),
    }


def _point_mastered(bucket: dict) -> bool:
    return bucket["total"] > 0 and bucket["mastered"] == bucket["total"]


def _point_learning(bucket: dict) -> bool:
    return bucket["total"] > 0 and bucket["mastered"] < bucket["total"] and (
        bucket["learning"] > 0 or bucket["mastered"] > 0
    )


def _recommend(chapters: list[dict], point_stats: dict) -> dict | None:
    """优先推荐「正在学但没掌握」的章节，其次推荐第一个还没开始的章节。"""
    in_progress = next((c for c in chapters if c["touched"] and c["progress"] < 100
                        and c["question_total"]), None)
    untouched = next((c for c in chapters if not c["touched"] and c["question_total"]), None)
    chosen = in_progress or untouched or (chapters[0] if chapters else None)
    if chosen is None:
        return None
    point = next((pid for pid in chosen["points"]
                  if not _point_mastered(point_stats[pid])), None)
    return {
        "chapter": chosen["id"],
        "title": chosen["title"],
        "number": chosen["number"],
        "point": point,
        "point_title": POINTS[point][1] if point else "",
        "state": "学习中" if chosen["touched"] else "未开始",
    }


def calendar_month(year: int, month: int, events: list[dict]) -> dict:
    """生成当月日历（周一起始），并挂上考试节点。"""
    first = date(year, month, 1)
    if month == 12:
        nxt = date(year + 1, 1, 1)
    else:
        nxt = date(year, month + 1, 1)
    last = nxt - timedelta(days=1)
    by_day: dict[str, list[dict]] = {}
    for event in events:
        by_day.setdefault(event["event_date"], []).append(event)
    weeks, week = [], []
    for _ in range(first.weekday()):
        week.append(None)
    day = first
    while day <= last:
        week.append({"date": day.isoformat(), "day": day.day,
                     "today": day == date.today(),
                     "events": by_day.get(day.isoformat(), [])})
        if len(week) == 7:
            weeks.append(week)
            week = []
        day += timedelta(days=1)
    if week:
        week += [None] * (7 - len(week))
        weeks.append(week)
    return {
        "year": year,
        "month": month,
        "label": f"{year} 年 {month} 月",
        "weeks": weeks,
        "prev": _shift(year, month, -1),
        "next": _shift(year, month, 1),
    }


def _shift(year: int, month: int, delta: int) -> str:
    index = year * 12 + (month - 1) + delta
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def upcoming(events: list[dict], limit: int = 4) -> list[dict]:
    """即将到来的节点（含今天），附带剩余天数。"""
    today = date.today()
    result = []
    for event in events:
        try:
            day = date.fromisoformat(event["event_date"])
        except (TypeError, ValueError):
            continue
        delta = (day - today).days
        if delta < 0:
            continue
        result.append({**event, "days_left": delta, "weekday": "一二三四五六日"[day.weekday()]})
    result.sort(key=lambda item: (item["event_date"], item["event_time"]))
    return result[:limit]
