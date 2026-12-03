"""Integration checks for reviewed bank data and the shared learning template."""
import sqlite3

from app import app
import learning
import init_db


def test_learning_pages_use_shared_navigation():
    client = app.test_client()
    for path, active in (
        ("/chapters", "知识点学习"),
        ("/chapters/ch01", "知识点学习"),
        ("/slides", "课程课件"),
    ):
        response = client.get(path)
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert 'aria-label="CS Study 首页"' in html
        assert 'aria-current="page">' + active in html
        assert "/static/css/learning.css" in html
    html = client.get("/chapters/ch01").get_data(as_text=True)
    for index in range(1, 8):
        assert f'id="ch01-k{index:02}"' in html
    assert 'href="/chapters/ch01"' in client.get("/chapters?q=补码").get_data(as_text=True)


def test_pdf_missing_and_available(tmp_path, monkeypatch):
    monkeypatch.setattr(learning, "ROOT", tmp_path)
    client = app.test_client()
    html = client.get("/slides").get_data(as_text=True)
    assert "课件 PDF 待配置" in html
    assert "/slides/ch01/pdf" not in html
    missing = client.get("/slides/ch01/pdf")
    assert missing.status_code == 404
    assert "尚未配置" in missing.get_data(as_text=True)
    assert client.get("/slides/unknown/pdf").status_code == 404
    slides = tmp_path / "slides"
    slides.mkdir()
    filename = next(item["file"] for item in learning.CHAPTERS if item["id"] == "ch01")
    (slides / filename).write_bytes(b"%PDF-1.4\n%%EOF\n")
    response = client.get("/slides/ch01/pdf")
    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF")
    assert "#page=52" in client.get("/chapters/ch01").get_data(as_text=True)


def test_all_reviewed_items_can_be_graded(client, app):
    expected = {}
    for document in init_db.load_all_files().values():
        for question in document["questions"]:
            if question["ext_id"].startswith("q-ch") and question.get("grading_mode") == "automatic":
                expected[question["ext_id"]] = next(
                    item["label"] for item in question["options"] if item["is_correct"]
                )
    assert len(expected) == 451
    assert "q-ch01-009" not in expected
    with sqlite3.connect(app.config["DATABASE"]) as db:
        rows = db.execute("SELECT id,ext_id FROM questions").fetchall()
    for question_id, ext_id in rows:
        if ext_id in expected:
            response = client.post(
                "/quiz/api/submit",
                json={"question_id": question_id, "option": expected[ext_id]},
            )
            assert response.status_code == 200
            assert response.json["correct"] is True
    for code, count in (("ch01", 78), ("ch02", 72), ("ch03", 63), ("tb12", 67), ("demo", 3)):
        response = client.get(f"/quiz/api/chapters/{code}/questions")
        assert len(response.json["questions"]) == count
        assert "is_correct" not in response.get_data(as_text=True)
