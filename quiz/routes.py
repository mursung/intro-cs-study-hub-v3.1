"""刷题后端路由：章节列表 / 章节取题 / 提交判分 / 健康检查。"""
from flask import jsonify, request

from . import quiz_bp
from .db import get_db


def error_response(code, message, status):
    return jsonify({"error": {"code": code, "message": message}}), status


@quiz_bp.route("/api/health", methods=["GET"])
def health():
    db = get_db()
    n = db.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
    return jsonify({"ok": True, "questions": n})


@quiz_bp.route("/api/chapters", methods=["GET"])
def list_chapters():
    db = get_db()
    rows = db.execute(
        "SELECT c.code, c.title, "
        "(SELECT COUNT(*) FROM questions q WHERE q.chapter_id = c.id) AS question_count "
        "FROM chapters c ORDER BY c.order_no, c.id"
    ).fetchall()
    chapters = [
        {
            "code": r["code"],
            "title": r["title"],
            "question_count": r["question_count"],
        }
        for r in rows
    ]
    return jsonify({"chapters": chapters})


@quiz_bp.route("/api/chapters/<code>/questions", methods=["GET"])
def chapter_questions(code):
    db = get_db()
    chapter = db.execute(
        "SELECT code, title FROM chapters WHERE code = ?", (code,)
    ).fetchone()
    if chapter is None:
        return error_response("invalid_chapter", f"章节不存在: {code}", 404)

    q_rows = db.execute(
        "SELECT id, stem FROM questions "
        "WHERE chapter_id = (SELECT id FROM chapters WHERE code = ?) "
        "ORDER BY order_no, id",
        (code,),
    ).fetchall()

    questions = []
    for q in q_rows:
        opts = db.execute(
            "SELECT label, text FROM options "
            "WHERE question_id = ? ORDER BY order_no, id",
            (q["id"],),
        ).fetchall()
        questions.append(
            {
                "id": q["id"],
                "stem": q["stem"],
                "options": [{"label": o["label"], "text": o["text"]} for o in opts],
            }
        )

    return jsonify(
        {
            "chapter": {"code": chapter["code"], "title": chapter["title"]},
            "questions": questions,
        }
    )


def _normalize_label(value):
    """选项 label 统一转大写并去首尾空白；非字符串先转字符串。"""
    if value is None:
        return None
    return str(value).strip().upper()


@quiz_bp.route("/api/submit", methods=["POST"])
def submit():
    # 1) body 必须是合法 JSON 对象
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("bad_request", "请求体必须是合法 JSON 对象", 400)

    qid = data.get("question_id")
    has_qid = "question_id" in data

    # 2) 若显式提供了 question_id 但类型/取值非法 → invalid_question（400）
    if has_qid and (
        not isinstance(qid, int) or isinstance(qid, bool) or qid <= 0
    ):
        return error_response("invalid_question", "question_id 必须是正整数", 400)

    # 3) 答案校验：option 优先，兼容 answer；缺失 / null / 空串 / 全空白 → empty_answer
    if "option" in data:
        raw_answer = data["option"]
    elif "answer" in data:
        raw_answer = data["answer"]
    else:
        raw_answer = None

    if raw_answer is None:
        return error_response("empty_answer", "option 不能为空", 400)
    submitted = _normalize_label(raw_answer)
    if submitted == "":
        return error_response("empty_answer", "option 不能为空", 400)

    # 4) question_id 缺失（此时答案已非空）→ invalid_question（400）
    if not has_qid:
        return error_response("invalid_question", "question_id 必须是正整数", 400)

    db = get_db()

    # 5) 题号是否存在
    q = db.execute(
        "SELECT q.id, q.explanation, q.source_page, "
        "kp.code AS kp_code, kp.title AS kp_title "
        "FROM questions q "
        "LEFT JOIN knowledge_points kp ON kp.id = q.kp_id "
        "WHERE q.id = ?",
        (qid,),
    ).fetchone()
    if q is None:
        return error_response("invalid_question", f"题号不存在: {qid}", 404)

    # 6) 取该题所有选项 + 正确答案，校验选项是否属于该题
    opts = db.execute(
        "SELECT label, is_correct FROM options "
        "WHERE question_id = ? ORDER BY order_no, id",
        (qid,),
    ).fetchall()
    valid_labels = {o["label"] for o in opts}
    if submitted not in valid_labels:
        return error_response("invalid_option", f"选项 {submitted} 不属于该题", 400)

    correct_option = None
    for o in opts:
        if o["is_correct"] == 1:
            correct_option = o["label"]
            break

    is_correct = submitted == correct_option

    # 7) 写入作答记录；即使该表异常也不得影响判分返回
    try:
        db.execute(
            "INSERT INTO submissions(question_id, answer, correct) VALUES(?,?,?)",
            (qid, submitted, 1 if is_correct else 0),
        )
        db.commit()
    except Exception:
        pass

    kp = None
    if q["kp_code"] is not None:
        kp = {"code": q["kp_code"], "title": q["kp_title"]}

    return jsonify(
        {
            "question_id": qid,
            "correct": is_correct,
            "correct_option": correct_option,
            "explanation": q["explanation"],
            "knowledge_point": kp,
            "source_page": q["source_page"],
        }
    )
