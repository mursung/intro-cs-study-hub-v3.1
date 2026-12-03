"""刷题后端接口测试，覆盖需求中的 A1 ~ A10。"""
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _run_init_db(db_path):
    """以子进程方式运行 init_db.py，返回 (returncode, stdout, stderr)。"""
    r = subprocess.run(
        [sys.executable, "-X", "utf8", "init_db.py", "--db", str(db_path)],
        cwd=str(REPO_ROOT),
        capture_output=True,
    )
    return (
        r.returncode,
        r.stdout.decode("utf-8", errors="replace"),
        r.stderr.decode("utf-8", errors="replace"),
    )


# A1：init_db.py 在空目录能建库，退出码 0
def test_a1_init_db_creates_db(tmp_path):
    db = tmp_path / "a1.db"
    rc, _out, err = _run_init_db(db)
    assert rc == 0, err
    assert db.exists()


# A2：init_db.py 连跑两次，第二次「新增 0」
def test_a2_init_db_idempotent(tmp_path):
    db = tmp_path / "a2.db"
    rc1, _out1, err1 = _run_init_db(db)
    assert rc1 == 0, err1
    rc2, out2, err2 = _run_init_db(db)
    assert rc2 == 0, err2
    assert "新增 0" in out2


# A3：GET /quiz/api/chapters 返回 ch01，question_count 正确
def test_a3_chapters(client):
    resp = client.get("/quiz/api/chapters")
    assert resp.status_code == 200
    data = resp.get_json()
    codes = [c["code"] for c in data["chapters"]]
    assert "ch01" in codes
    ch = next(c for c in data["chapters"] if c["code"] == "ch01")
    assert ch["question_count"] == 78


# A4：取题响应不含 is_correct，也不含解析文字
def test_a4_no_answer_leak(client):
    resp = client.get("/quiz/api/chapters/ch01/questions")
    assert resp.status_code == 200
    text = resp.get_data(as_text=True)
    for forbidden in ("is_correct", "explanation", "correct_option"):
        assert forbidden not in text


# A5：提交正确答案 → 200，correct=true，带 explanation 和 knowledge_point.code
def test_a5_submit_correct(client):
    resp = client.post(
        "/quiz/api/submit", json={"question_id": 1, "option": "C"}
    )
    assert resp.status_code == 200
    d = resp.get_json()
    assert d["correct"] is True
    assert d["correct_option"] == "C"
    assert d["explanation"]
    assert d["knowledge_point"]["code"] == "kp01-01"


# A6：提交错误答案 → 200，correct=false，correct_option 为正确答案
def test_a6_submit_wrong(client):
    resp = client.post(
        "/quiz/api/submit", json={"question_id": 1, "option": "A"}
    )
    assert resp.status_code == 200
    d = resp.get_json()
    assert d["correct"] is False
    assert d["correct_option"] == "C"


# A7：空提交五种情形 → 400 empty_answer
@pytest.mark.parametrize(
    "body",
    [
        {},
        {"question_id": 1},
        {"question_id": 1, "option": ""},
        {"question_id": 1, "option": "   "},
        {"question_id": 1, "option": None},
    ],
)
def test_a7_empty_answer(client, body):
    resp = client.post("/quiz/api/submit", json=body)
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "empty_answer"


# A8：题号不存在 → 404 invalid_question；选项 Z → 400 invalid_option
def test_a8_invalid_question_and_option(client):
    r = client.post(
        "/quiz/api/submit", json={"question_id": 99999, "option": "A"}
    )
    assert r.status_code == 404
    assert r.get_json()["error"]["code"] == "invalid_question"

    r = client.post("/quiz/api/submit", json={"question_id": 1, "option": "Z"})
    assert r.status_code == 400
    assert r.get_json()["error"]["code"] == "invalid_option"


# A9：非法 JSON body → 400 bad_request
def test_a9_bad_json(client):
    r = client.post(
        "/quiz/api/submit",
        data="{this is not valid json",
        content_type="application/json",
    )
    assert r.status_code == 400
    assert r.get_json()["error"]["code"] == "bad_request"


# A10：章节不存在 → 404 invalid_chapter
def test_a10_invalid_chapter(client):
    r = client.get("/quiz/api/chapters/does-not-exist/questions")
    assert r.status_code == 404
    assert r.get_json()["error"]["code"] == "invalid_chapter"
