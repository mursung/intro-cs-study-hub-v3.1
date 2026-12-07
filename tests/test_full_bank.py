"""Exercise all four question types, source completeness, links and safe migration."""
import json
from pathlib import Path
import sqlite3

import init_db
from quiz.routes import POINTS, CHAPTERS

ROOT = Path(__file__).resolve().parents[1]


def test_source_coverage_and_assets():
    bank = json.loads((ROOT / "data/full-bank/questions.json").read_text(encoding="utf-8"))
    assert len(bank) == 832
    assert len({q["question_id"] for q in bank}) == 832
    assert {kind: sum(q["qtype"] == kind for q in bank) for kind in ("single", "short_answer", "matching", "essay")} == {
        "single": 248, "short_answer": 238, "matching": 212, "essay": 134,
    }
    assert len({(q["chapter_id"], q["qtype"], q["source_question_number"]) for q in bank}) == 832
    for q in bank:
        assert 1 <= q["source_page"] <= 124
        assert q["reference_answer"]
        assert all((ROOT / "static" / asset).is_file() for asset in q["prompt_images"] + q["answer_images"])
        for point in q["knowledge_ids"]:
            assert point in POINTS and POINTS[point][0] == q["chapter_code"]
    assert CHAPTERS["ch12"]["title"] == "从监督学习到强化学习"
    assert "计算理论" in CHAPTERS["tb12"]["title"]


def test_filters_and_answer_separation(client):
    for kind, expected in (("single", 21), ("short_answer", 20), ("matching", 22), ("essay", 15)):
        response = client.get("/quiz/api/chapters/ch01/questions", query_string={"type": kind})
        assert response.status_code == 200
        assert len(response.json["questions"]) == expected
        assert all(q["qtype"] == kind for q in response.json["questions"])
        for key in ("reference_answer", "correct_option", "is_correct", "answer_images", "review_notes"):
            assert key not in response.get_data(as_text=True)
    filtered = client.get("/quiz/api/chapters/ch01/questions?type=single&knowledge_id=ch01-k04")
    assert filtered.status_code == 200 and len(filtered.json["questions"]) == 6
    assert client.get("/quiz/api/chapters/ch02/questions?knowledge_id=ch01-k04").status_code == 400
    assert client.get("/quiz/api/chapters/ch01/questions?type=unknown").status_code == 400


def test_duplicate_text_images_are_removed_but_supplements_remain():
    bank = json.loads((ROOT / "data/full-bank/questions.json").read_text(encoding="utf-8"))
    policy = json.loads((ROOT / "data/full-bank/asset-policy.json").read_text(encoding="utf-8"))
    by_id = {q["question_id"]: q for q in bank}
    assert by_id["q-ch01-single-002"]["prompt_images"] == []  # NOR wording and choices already displayed
    assert by_id["q-ch01-short_answer-001"]["prompt_images"] == []
    shift = next(q for q in bank if "three bit positions to the right while filling" in q["stem"])
    assert shift["prompt_images"] == []
    assert len(shift["context_images"]) == 2  # machine language table is still required
    for ident in ("q-ch01-003", "q-ch01-essay-003", "q-ch02-short_answer-014", "q-ch11-single-005"):
        assert by_id[ident]["prompt_images"]  # vertical arithmetic, circuit, table and number grid
    assert by_id["q-ch06-essay-009"]["answer_images"]  # the reference answer is an actual tree
    assets = {f"bank/{p.name}" for p in (ROOT / "static/bank").glob("*.png")}
    assert assets == set(policy["retained_assets"])
    assert not assets.intersection(policy["removed_assets"])
    referenced = {asset for q in bank for field in ("prompt_images", "answer_images", "context_images") for asset in q.get(field, [])}
    assert referenced == assets
    assert len(assets) == policy["retained_count"] == 178
    assert policy["removed_count"] == 1115
    for q in bank:
        if not q["prompt_images"]:
            assert not any("原题选项" in opt["text"] for opt in q["options"])
    assert [o["text"] for o in by_id["q-ch06-single-020"]["options"]] == ["Q OR ¬R OR T", "T OR P", "P OR ¬R OR T", "Q OR T"]


def test_subjective_answer_and_self_review_are_saved(client, app):
    question = client.get("/quiz/api/chapters/ch01/questions?type=essay").json["questions"][0]
    answer = "溢出与截断。\nOverflow and truncation."
    response = client.post("/quiz/api/submit", json={"question_id": question["id"], "answer": answer})
    assert response.status_code == 200
    result = response.json
    assert result["correct"] is None and result["grading_mode"] == "self_review"
    assert result["reference_answer"] and not result["answer_images"]
    assert {link["url"] for link in result["knowledge_links"]} == {"/chapters/ch01#ch01-k04", "/chapters/ch01#ch01-k05"}
    sid = result["submission_id"]
    for rating in ("revisit", "mastered"):
        assert client.post("/quiz/api/self-review", json={"submission_id": sid, "assessment": rating}).status_code == 200
    with sqlite3.connect(app.config["DATABASE"]) as db:
        assert db.execute("SELECT answer,correct FROM submissions WHERE id=?", (sid,)).fetchone() == (answer, -1)
        assert db.execute("SELECT assessment FROM submission_reviews WHERE submission_id=?", (sid,)).fetchone()[0] == "mastered"
    assert client.post("/quiz/api/submit", json={"question_id": question["id"], "answer": "  "}).status_code == 400
    assert client.post("/quiz/api/submit", json={"question_id": question["id"], "answer": ["x"]}).status_code == 400
    assert client.post("/quiz/api/self-review", json={"submission_id": sid, "assessment": ["mastered"]}).status_code == 400


def test_matching_and_errata(client, app):
    with sqlite3.connect(app.config["DATABASE"]) as db:
        qid = db.execute("SELECT id FROM questions WHERE ext_id='q-ch01-matching-001'").fetchone()[0]
        correct = db.execute("SELECT label FROM options WHERE question_id=? AND is_correct=1", (qid,)).fetchone()[0]
        errata = db.execute("SELECT id FROM questions WHERE ext_id='q-ch01-single-003'").fetchone()[0]
    matched = client.post("/quiz/api/submit", json={"question_id": qid, "answer": correct}).json
    assert matched["correct"] is True and matched["reference_answer"] == "bit"
    assert client.post("/quiz/api/self-review", json={"submission_id": matched["submission_id"], "assessment": "mastered"}).status_code == 400
    flagged = client.post("/quiz/api/submit", json={"question_id": errata, "option": "C"}).json
    assert flagged["correct"] is None and flagged["review_notes"]


def test_precise_supplement_and_network_links(client):
    question = client.get("/quiz/api/chapters/tb12/questions?type=short_answer").json["questions"][0]
    result = client.post("/quiz/api/submit", json={"question_id": question["id"], "answer": "my proof"}).json
    assert result["knowledge_links"][0]["url"] == "/chapters/tb12#tb12-k01"
    question = client.get("/quiz/api/chapters/ch04/questions?type=short_answer").json["questions"][0]
    result = client.post("/quiz/api/submit", json={"question_id": question["id"], "answer": "my answer"}).json
    assert result["knowledge_links"][0]["url"] == "/chapters/ch04#ch04-k01"


def test_import_preserves_ids_and_submission_history(tmp_path):
    db = init_db.connect(tmp_path / "existing.db")
    init_db.init_schema(db)
    docs = init_db.load_all_files()
    original = next(doc for doc in docs.values() if doc["chapter"]["code"] == "demo")
    init_db.import_file(db, "demo", original, set(), {})
    qid = db.execute("SELECT id FROM questions WHERE ext_id='ch01-q001'").fetchone()[0]
    db.execute("INSERT INTO submissions VALUES(900,?,?,1,'2026-12-01')", (qid, "C"))
    db.commit()
    for _ in range(2):
        prior = {r[0] for r in db.execute("SELECT ext_id FROM questions")}
        points = {}
        for name, doc in docs.items():
            init_db.import_file(db, name, doc, prior, points)
        db.commit()
        assert db.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 835
        assert db.execute("SELECT id FROM questions WHERE ext_id='ch01-q001'").fetchone()[0] == qid
        assert db.execute("SELECT question_id,answer,correct FROM submissions WHERE id=900").fetchone() == (qid, "C", 1)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    db.close()
