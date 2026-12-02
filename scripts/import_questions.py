"""Import the reviewed chapter JSON into the application's existing SQLite schema."""
import argparse
from datetime import datetime
from pathlib import Path
import sqlite3
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import init_db


def import_bank(db_path, documents, backup=True):
    db_path = Path(db_path)
    if backup and db_path.is_file():
        backup_dir = ROOT / ".backups"
        backup_dir.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        backup_path = backup_dir / f"{db_path.stem}-{stamp}.sqlite3"
        with sqlite3.connect(str(db_path)) as source:
            with sqlite3.connect(str(backup_path)) as target:
                source.backup(target)
        print(f"数据库备份：{backup_path}")
    conn = init_db.connect(db_path)
    try:
        init_db.init_schema(conn)
        existing = {row[0] for row in conn.execute("SELECT ext_id FROM questions")}
        with conn:
            point_map = {}
            for path, document in documents.items():
                init_db.import_file(conn, path, document, existing, point_map)
        total = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
        print(f"现有应用数据库：{db_path}；题目总数：{total}")
        return total
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="导入网站现有 quiz.db；重复执行按 ext_id 更新")
    parser.add_argument("--db", type=Path, default=ROOT / "quiz.db")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    documents = init_db.load_all_files()
    errors = init_db.validate(documents)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    if args.dry_run:
        count = sum(len(doc.get("questions", [])) for doc in documents.values())
        print(f"校验通过，计划导入 {count} 题（含 3 道旧版演示题），未写数据库。")
        return 0
    if args.self_test:
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "quiz.db"
            first = import_bank(db_path, documents, backup=False)
            second = import_bank(db_path, documents, backup=False)
            assert first == second, "重复导入后题目数发生变化"
            print("独立临时库重复导入验证通过。")
        return 0
    import_bank(args.db, documents)
    if args.verify:
        with sqlite3.connect(str(args.db)) as conn:
            for code, count in conn.execute(
                "SELECT c.code, COUNT(q.id) FROM chapters c "
                "LEFT JOIN questions q ON q.chapter_id=c.id GROUP BY c.id ORDER BY c.order_no"
            ):
                print(f"{code}: {count} 题")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
