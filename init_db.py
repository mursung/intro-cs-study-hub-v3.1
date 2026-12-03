"""初始化刷题数据库：建表（schema.sql）+ 导入 data/*.json 题库。

可重复执行（幂等）：同一份题库导入两次，题目数不变。
用法：
    python init_db.py                 # 默认写入 ./quiz.db
    python init_db.py --db /tmp/x.db  # 指定库路径
    python init_db.py --reset         # 先删库文件再重建
"""
import argparse
import glob
import json
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCHEMA_PATH = ROOT / "schema.sql"
DATA_DIR = ROOT / "data"


def connect(db_path):
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_schema(conn):
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()


def load_all_files():
    files = sorted(glob.glob(str(DATA_DIR / "*.json")))
    data = {}
    for fp in files:
        with open(fp, "r", encoding="utf-8") as f:
            data[fp] = json.load(f)
    return data


def validate(data):
    """导入前校验；返回错误列表。任一错误则不写库。"""
    errors = []
    seen_ext_ids = {}  # ext_id -> 文件路径
    for fp, doc in data.items():
        fname = os.path.basename(fp)
        chapter = doc.get("chapter")
        if not isinstance(chapter, dict):
            errors.append(f"{fname}: 缺少 chapter 对象")
            continue
        if not chapter.get("code") or not chapter.get("title"):
            errors.append(f"{fname}: chapter 缺少 code/title")

        kps = doc.get("knowledge_points", []) or []
        kp_codes = set()
        for i, kp in enumerate(kps):
            code = kp.get("code")
            title = kp.get("title")
            if not code or not title:
                errors.append(f"{fname}: knowledge_points[{i}] 缺少 code/title")
                continue
            if code in kp_codes:
                errors.append(f"{fname}: knowledge_points 中 code 重复: {code}")
            kp_codes.add(code)

        questions = doc.get("questions", []) or []
        for qi, q in enumerate(questions):
            ext_id = q.get("ext_id")
            if not ext_id:
                errors.append(f"{fname}: questions[{qi}] 缺少 ext_id")
                continue
            if ext_id in seen_ext_ids:
                errors.append(
                    f"{fname}: ext_id 重复: {ext_id} "
                    f"(与 {os.path.basename(seen_ext_ids[ext_id])} 冲突)"
                )
            seen_ext_ids[ext_id] = fp

            kind = q.get("qtype", "single")
            if kind not in {"single", "matching", "short_answer", "essay"}:
                errors.append(f"{fname}: {ext_id} 未知题型: {kind}")
            if not isinstance(q.get("stem"), str) or not q["stem"].strip():
                errors.append(f"{fname}: {ext_id} 题干为空")
            if kind in {"short_answer", "essay"} and not q.get("reference_answer"):
                errors.append(f"{fname}: {ext_id} 缺少参考答案")
            opts = q.get("options", []) or []
            if kind in {"single", "matching"} and len(opts) < 2:
                errors.append(f"{fname}: {ext_id} 选项少于 2 个（实际 {len(opts)}）")
                continue

            labels = []
            correct_count = 0
            for oi, opt in enumerate(opts):
                label = opt.get("label")
                if not label:
                    errors.append(f"{fname}: {ext_id} options[{oi}] 缺少 label")
                    continue
                labels.append(str(label).strip().upper())
                if opt.get("is_correct"):
                    correct_count += 1
            if len(labels) != len(set(labels)):
                errors.append(f"{fname}: {ext_id} 选项 label 重复: {labels}")
            if kind in {"single", "matching"} and correct_count != 1:
                errors.append(f"{fname}: {ext_id} 正确答案数量应为 1，实际 {correct_count}")
            if kind in {"short_answer", "essay"} and opts:
                errors.append(f"{fname}: {ext_id} 自评题不应带选择选项")
            for asset in q.get("prompt_images", []) + q.get("answer_images", []) + q.get("context_images", []):
                if not isinstance(asset, str) or not asset.startswith("bank/") or ".." in asset or "\\" in asset:
                    errors.append(f"{fname}: {ext_id} 图片路径不合法")
                elif not (ROOT / "static" / asset).is_file():
                    errors.append(f"{fname}: {ext_id} 图片缺失: {asset}")

            kp_ref = q.get("knowledge_point")
            if kp_ref and isinstance(kp_ref, dict) and kp_ref.get("code"):
                if kp_ref["code"] not in kp_codes:
                    errors.append(
                        f"{fname}: {ext_id} 引用了文件内不存在的知识点: {kp_ref['code']}"
                    )
    return errors


def upsert_chapter(conn, chapter):
    conn.execute(
        "INSERT INTO chapters(code, title, order_no) VALUES(?,?,?) "
        "ON CONFLICT(code) DO UPDATE SET title=excluded.title, order_no=excluded.order_no",
        (chapter["code"], chapter["title"], chapter.get("order_no", 0)),
    )
    row = conn.execute("SELECT id FROM chapters WHERE code=?", (chapter["code"],)).fetchone()
    return row[0]


def upsert_kps(conn, chapter_id, kps):
    code_to_id = {}
    for kp in kps:
        conn.execute(
            "INSERT INTO knowledge_points(code, chapter_id, title, summary) "
            "VALUES(?,?,?,?) "
            "ON CONFLICT(code) DO UPDATE SET chapter_id=excluded.chapter_id, "
            "title=excluded.title, summary=excluded.summary",
            (kp["code"], chapter_id, kp["title"], kp.get("summary", "")),
        )
        row = conn.execute(
            "SELECT id FROM knowledge_points WHERE code=?", (kp["code"],)
        ).fetchone()
        code_to_id[kp["code"]] = row[0]
    return code_to_id


def import_file(conn, fp, doc, pre_existing_ext_ids, global_kp_map):
    fname = os.path.basename(fp)
    chapter_id = upsert_chapter(conn, doc["chapter"])
    kp_map = upsert_kps(conn, chapter_id, doc.get("knowledge_points", []) or [])
    global_kp_map.update(kp_map)

    inserted = 0
    updated = 0
    for qi, q in enumerate(doc.get("questions", []) or []):
        ext_id = q["ext_id"]
        kp_ref = q.get("knowledge_point") or {}
        kp_id = global_kp_map.get(kp_ref.get("code")) if kp_ref.get("code") else None
        is_update = ext_id in pre_existing_ext_ids

        conn.execute(
            "INSERT INTO questions(ext_id, chapter_id, kp_id, stem, explanation, "
            "source_page, qtype, order_no) VALUES(?,?,?,?,?,?,?,?) "
            "ON CONFLICT(ext_id) DO UPDATE SET chapter_id=excluded.chapter_id, "
            "kp_id=excluded.kp_id, stem=excluded.stem, explanation=excluded.explanation, "
            "source_page=excluded.source_page, qtype=excluded.qtype, order_no=excluded.order_no",
            (
                ext_id,
                chapter_id,
                kp_id,
                q["stem"],
                q.get("explanation", ""),
                q.get("source_page", ""),
                q.get("qtype", "single"),
                q.get("order_no", qi),
            ),
        )
        row = conn.execute(
            "SELECT id FROM questions WHERE ext_id=?", (ext_id,)
        ).fetchone()
        question_id = row[0]

        # 先删后插，避免改题后残留脏选项
        conn.execute("DELETE FROM options WHERE question_id=?", (question_id,))
        for oi, opt in enumerate(q.get("options", [])):
            label = str(opt["label"]).strip().upper()
            conn.execute(
                "INSERT INTO options(question_id, label, text, is_correct, order_no) "
                "VALUES(?,?,?,?,?)",
                (
                    question_id,
                    label,
                    opt.get("text", ""),
                    1 if opt.get("is_correct") else 0,
                    oi,
                ),
            )
        metadata_keys = ("knowledge_ids", "source_file", "source_pdf_page", "source_question_number",
                         "review_status", "review_notes", "grading_mode", "prompt_images",
                         "answer_images", "context_images", "show_original", "type", "chapter_code")
        metadata = {key: q[key] for key in metadata_keys if key in q}
        conn.execute(
            "INSERT INTO question_details(question_id, reference_answer, metadata_json) VALUES(?,?,?) "
            "ON CONFLICT(question_id) DO UPDATE SET reference_answer=excluded.reference_answer, "
            "metadata_json=excluded.metadata_json",
            (question_id, q.get("reference_answer", ""), json.dumps(metadata, ensure_ascii=False)),
        )
        conn.execute("DELETE FROM question_knowledge_points WHERE question_id=?", (question_id,))
        for code in q.get("knowledge_point_ids", [kp_ref.get("code")]):
            if code in global_kp_map:
                conn.execute("INSERT OR IGNORE INTO question_knowledge_points VALUES(?,?)",
                             (question_id, global_kp_map[code]))
        if is_update:
            updated += 1
        else:
            inserted += 1

    print(f"{fname}: 新增 {inserted} 题，更新 {updated} 题")
    return inserted, updated


def main():
    parser = argparse.ArgumentParser(description="初始化刷题数据库并导入题库")
    parser.add_argument("--db", default=None, help="数据库文件路径，默认 ./quiz.db")
    parser.add_argument("--reset", action="store_true", help="先删除数据库文件再重建")
    args = parser.parse_args()

    db_path = Path(args.db) if args.db else ROOT / "quiz.db"
    if args.reset and db_path.exists():
        db_path.unlink()

    data = load_all_files()
    if not data:
        conn = connect(db_path)
        init_schema(conn)
        conn.commit()
        conn.close()
        print(f"未找到题库文件（{DATA_DIR}/*.json），仅建立空库。")
        print("全库共 0 章 / 0 题")
        return 0

    errors = validate(data)
    if errors:
        print("题库校验失败，未写库：", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        sys.exit(1)

    conn = connect(db_path)
    init_schema(conn)

    pre = conn.execute("SELECT ext_id FROM questions").fetchall()
    pre_existing_ext_ids = {r[0] for r in pre}
    global_kp_map = {}

    for fp, doc in data.items():
        import_file(conn, fp, doc, pre_existing_ext_ids, global_kp_map)

    conn.commit()
    n_chapters = conn.execute("SELECT COUNT(*) FROM chapters").fetchone()[0]
    n_questions = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
    conn.close()
    print(f"全库共 {n_chapters} 章 / {n_questions} 题")
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
