#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把题库 JSON 导入 SQLite，按 question_id upsert，重复导入不会产生重复记录。

只使用 Python 3 标准库。默认读取本目录上一级的 data/questions.json 等文件，
写入 data/quiz.sqlite3。

示例：
    python3 scripts/import_questions.py
    python3 scripts/import_questions.py --dry-run
    python3 scripts/import_questions.py --questions data/questions.sample.json
    python3 scripts/import_questions.py --verify
    python3 scripts/import_questions.py --self-test
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "quiz.sqlite3"
DEFAULT_QUESTIONS = ROOT / "data" / "questions.json"
DEFAULT_CHAPTERS = ROOT / "data" / "chapters.json"
DEFAULT_KNOWLEDGE_POINTS = ROOT / "data" / "knowledge_points.json"

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS chapters (
    chapter_id INTEGER PRIMARY KEY,
    title_en   TEXT NOT NULL,
    title_zh   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_points (
    knowledge_point_id TEXT PRIMARY KEY,
    chapter_id         INTEGER NOT NULL,
    title_zh           TEXT NOT NULL,
    title_en           TEXT NOT NULL,
    FOREIGN KEY (chapter_id) REFERENCES chapters(chapter_id)
);

CREATE TABLE IF NOT EXISTS questions (
    question_id             TEXT PRIMARY KEY,
    chapter_id              INTEGER NOT NULL,
    type                    TEXT NOT NULL,
    stem                    TEXT NOT NULL,
    correct_option_id       TEXT NOT NULL,
    explanation             TEXT NOT NULL DEFAULT '',
    source_file             TEXT NOT NULL,
    source_page             INTEGER NOT NULL,
    source_question_number  INTEGER NOT NULL,
    review_status           TEXT NOT NULL,
    review_notes            TEXT NOT NULL DEFAULT '',
    sample                  INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (chapter_id) REFERENCES chapters(chapter_id)
);

CREATE TABLE IF NOT EXISTS question_options (
    question_id TEXT NOT NULL,
    option_id   TEXT NOT NULL,
    text        TEXT NOT NULL,
    position    INTEGER NOT NULL,
    PRIMARY KEY (question_id, option_id),
    FOREIGN KEY (question_id) REFERENCES questions(question_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS question_knowledge_points (
    question_id         TEXT NOT NULL,
    knowledge_point_id  TEXT NOT NULL,
    PRIMARY KEY (question_id, knowledge_point_id),
    FOREIGN KEY (question_id) REFERENCES questions(question_id) ON DELETE CASCADE,
    FOREIGN KEY (knowledge_point_id) REFERENCES knowledge_points(knowledge_point_id)
);
"""


def load_json(path: Path):
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def upsert_chapters(conn: sqlite3.Connection, chapters) -> int:
    conn.executemany(
        """
        INSERT INTO chapters (chapter_id, title_en, title_zh)
        VALUES (:chapter_id, :title_en, :title_zh)
        ON CONFLICT(chapter_id) DO UPDATE SET
            title_en = excluded.title_en,
            title_zh = excluded.title_zh
        """,
        chapters,
    )
    return len(chapters)


def upsert_knowledge_points(conn: sqlite3.Connection, points) -> int:
    conn.executemany(
        """
        INSERT INTO knowledge_points (knowledge_point_id, chapter_id, title_zh, title_en)
        VALUES (:knowledge_point_id, :chapter_id, :title_zh, :title_en)
        ON CONFLICT(knowledge_point_id) DO UPDATE SET
            chapter_id = excluded.chapter_id,
            title_zh = excluded.title_zh,
            title_en = excluded.title_en
        """,
        points,
    )
    return len(points)


def upsert_questions(conn: sqlite3.Connection, questions) -> int:
    for item in questions:
        conn.execute(
            """
            INSERT INTO questions (
                question_id, chapter_id, type, stem, correct_option_id,
                explanation, source_file, source_page, source_question_number,
                review_status, review_notes, sample
            ) VALUES (
                :question_id, :chapter_id, :type, :stem, :correct_option_id,
                :explanation, :source_file, :source_page, :source_question_number,
                :review_status, :review_notes, :sample
            )
            ON CONFLICT(question_id) DO UPDATE SET
                chapter_id = excluded.chapter_id,
                type = excluded.type,
                stem = excluded.stem,
                correct_option_id = excluded.correct_option_id,
                explanation = excluded.explanation,
                source_file = excluded.source_file,
                source_page = excluded.source_page,
                source_question_number = excluded.source_question_number,
                review_status = excluded.review_status,
                review_notes = excluded.review_notes,
                sample = excluded.sample
            """,
            {
                "question_id": item["question_id"],
                "chapter_id": item["chapter_id"],
                "type": item["type"],
                "stem": item["stem"],
                "correct_option_id": item["correct_option_id"],
                "explanation": item.get("explanation") or "",
                "source_file": item["source_file"],
                "source_page": item["source_page"],
                "source_question_number": item["source_question_number"],
                "review_status": item["review_status"],
                "review_notes": item.get("review_notes") or "",
                "sample": 1 if item.get("sample") else 0,
            },
        )
        qid = item["question_id"]
        conn.execute("DELETE FROM question_options WHERE question_id = ?", (qid,))
        conn.execute(
            "DELETE FROM question_knowledge_points WHERE question_id = ?", (qid,)
        )
        option_rows = [
            (qid, opt["option_id"], opt["text"], idx)
            for idx, opt in enumerate(item["options"])
        ]
        conn.executemany(
            """
            INSERT INTO question_options (question_id, option_id, text, position)
            VALUES (?, ?, ?, ?)
            """,
            option_rows,
        )
        kp_rows = [(qid, kid) for kid in item.get("knowledge_point_ids") or []]
        if kp_rows:
            conn.executemany(
                """
                INSERT INTO question_knowledge_points (question_id, knowledge_point_id)
                VALUES (?, ?)
                """,
                kp_rows,
            )
    return len(questions)


def count_questions(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]


def validate_payload(questions) -> None:
    required = [
        "question_id",
        "chapter_id",
        "type",
        "stem",
        "options",
        "correct_option_id",
        "source_file",
        "source_page",
        "source_question_number",
        "review_status",
    ]
    seen = set()
    for item in questions:
        for key in required:
            if key not in item:
                raise ValueError("题目缺少字段 %s: %s" % (key, item.get("question_id")))
        qid = item["question_id"]
        if qid in seen:
            raise ValueError("JSON 内出现重复 question_id: %s" % qid)
        seen.add(qid)
        oids = [opt["option_id"] for opt in item["options"]]
        if len(oids) != len(set(oids)):
            raise ValueError("题目 %s 的 option_id 重复" % qid)
        if item["review_status"] == "ok" and item["correct_option_id"] not in oids:
            raise ValueError(
                "题目 %s 的正确答案 %s 不在选项中" % (qid, item["correct_option_id"])
            )


def verify(conn: sqlite3.Connection, file=sys.stdout) -> int:
    """按 chapter_id 打印题干、选项和正确答案，供人工核对。"""
    chapters = conn.execute(
        "SELECT chapter_id, title_zh, title_en FROM chapters ORDER BY chapter_id"
    ).fetchall()
    total = 0
    print("==== 按章节核对题库 ====", file=file)
    for ch in chapters:
        rows = conn.execute(
            """
            SELECT question_id, stem, correct_option_id, source_page,
                   source_question_number, sample, review_status
            FROM questions
            WHERE chapter_id = ?
            ORDER BY question_id
            """,
            (ch["chapter_id"],),
        ).fetchall()
        print(
            "\n[chapter_id=%s] %s / %s  （%d 道）"
            % (ch["chapter_id"], ch["title_zh"], ch["title_en"], len(rows)),
            file=file,
        )
        for row in rows:
            total += 1
            flag = []
            if row["sample"]:
                flag.append("sample")
            flag.append(row["review_status"])
            print(
                "  %s  (PDF p.%s # %s, %s)"
                % (
                    row["question_id"],
                    row["source_page"],
                    row["source_question_number"],
                    ", ".join(flag),
                ),
                file=file,
            )
            stem = " ".join(row["stem"].split())
            print("    题干: %s" % stem, file=file)
            options = conn.execute(
                """
                SELECT option_id, text FROM question_options
                WHERE question_id = ?
                ORDER BY position, option_id
                """,
                (row["question_id"],),
            ).fetchall()
            for opt in options:
                mark = "  <-- 正确答案" if opt["option_id"] == row["correct_option_id"] else ""
                text = opt["text"].replace("\n", " / ")
                print("    %s. %s%s" % (opt["option_id"], text, mark), file=file)
    print("\n合计 %d 道。" % total, file=file)
    return total


def import_all(conn, chapters, points, questions, dry_run=False):
    validate_payload(questions)
    if dry_run:
        return {
            "chapters": len(chapters),
            "knowledge_points": len(points),
            "questions": len(questions),
            "samples": sum(1 for q in questions if q.get("sample")),
        }
    upsert_chapters(conn, chapters)
    upsert_knowledge_points(conn, points)
    upsert_questions(conn, questions)
    conn.commit()
    return {
        "chapters": conn.execute("SELECT COUNT(*) FROM chapters").fetchone()[0],
        "knowledge_points": conn.execute(
            "SELECT COUNT(*) FROM knowledge_points"
        ).fetchone()[0],
        "questions": count_questions(conn),
        "samples": conn.execute(
            "SELECT COUNT(*) FROM questions WHERE sample = 1"
        ).fetchone()[0],
    }


def self_test(args) -> int:
    """导入一次，再导入一次，断言题目数不变，并按章打印核对。"""
    db_path = args.db
    questions = load_json(args.questions)
    chapters = load_json(args.chapters)
    points = load_json(args.knowledge_points)

    if db_path.exists():
        db_path.unlink()

    conn = connect(db_path)
    try:
        first = import_all(conn, chapters, points, questions)
        count_first = first["questions"]
        print(
            "第一次导入: 章节 %d，知识点 %d，题目 %d（其中样题 %d）"
            % (
                first["chapters"],
                first["knowledge_points"],
                first["questions"],
                first["samples"],
            )
        )
        second = import_all(conn, chapters, points, questions)
        count_second = second["questions"]
        print(
            "第二次导入: 章节 %d，知识点 %d，题目 %d（其中样题 %d）"
            % (
                second["chapters"],
                second["knowledge_points"],
                second["questions"],
                second["samples"],
            )
        )
        if count_first != count_second:
            print(
                "失败：重复导入后题目数从 %d 变成 %d" % (count_first, count_second),
                file=sys.stderr,
            )
            return 1
        print("去重检查通过：两次导入后题目数均为 %d，没有新增记录。" % count_second)
        verify(conn)
        return 0
    finally:
        conn.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="将题库 JSON 按 question_id upsert 到 SQLite。"
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help="SQLite 数据库路径（默认 data/quiz.sqlite3）",
    )
    parser.add_argument(
        "--questions",
        type=Path,
        default=DEFAULT_QUESTIONS,
        help="题目 JSON（默认 data/questions.json；联调可改用 questions.sample.json）",
    )
    parser.add_argument(
        "--chapters",
        type=Path,
        default=DEFAULT_CHAPTERS,
        help="章节 JSON（默认 data/chapters.json）",
    )
    parser.add_argument(
        "--knowledge-points",
        dest="knowledge_points",
        type=Path,
        default=DEFAULT_KNOWLEDGE_POINTS,
        help="知识点 JSON（默认 data/knowledge_points.json）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只校验并报告将要导入的数量，不写数据库",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="导入后（或对已有数据库）按章节打印题干、选项和答案",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="连续导入两次，断言题目数不变，并打印核对记录",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.self_test:
        return self_test(args)

    questions = load_json(args.questions)
    chapters = load_json(args.chapters)
    points = load_json(args.knowledge_points)
    validate_payload(questions)

    if args.dry_run:
        stats = import_all(None, chapters, points, questions, dry_run=True)
        print(
            "dry-run：将导入章节 %d、知识点 %d、题目 %d（其中样题 %d）。未写入数据库。"
            % (
                stats["chapters"],
                stats["knowledge_points"],
                stats["questions"],
                stats["samples"],
            )
        )
        return 0

    conn = connect(args.db)
    try:
        before = count_questions(conn)
        stats = import_all(conn, chapters, points, questions)
        print("数据库: %s" % args.db)
        print("导入文件: %s" % args.questions)
        print("导入前题目数: %d" % before)
        print(
            "导入后: 章节 %d，知识点 %d，题目 %d（其中样题 %d）"
            % (
                stats["chapters"],
                stats["knowledge_points"],
                stats["questions"],
                stats["samples"],
            )
        )
        if before and before == stats["questions"]:
            print("本次导入未增加题目数（按 question_id upsert）。")
        if args.verify:
            verify(conn)
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
