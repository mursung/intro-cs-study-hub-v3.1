"""Learning/quiz links must work with existing, unmigrated question metadata."""
import json
from pathlib import Path
import sqlite3

from knowledge_map import CHAPTERS, POINTS, QUESTION_POINTS, knowledge_ids_for, catalog_with_practice

ROOT = Path(__file__).resolve().parents[1]


def test_every_source_question_has_valid_same_chapter_topics():
    bank = json.loads((ROOT / "data/full-bank/questions.json").read_text(encoding="utf-8"))
    assert set(QUESTION_POINTS) == {q["question_id"] for q in bank}
    for question in bank:
        ids = QUESTION_POINTS[question["question_id"]]
        assert ids and len(ids) == len(set(ids))
        assert all(POINTS[point][0] == question["chapter_code"] for point in ids)
    assert not any(point.startswith("ch12-") for ids in QUESTION_POINTS.values() for point in ids)


def test_known_semantic_cases_and_new_question_fallback():
    assert knowledge_ids_for("ch01", "q-ch01-short_answer-013") == ["ch01-k05"]  # excess notation
    assert knowledge_ids_for("ch01", "q-ch01-matching-008", {"knowledge_ids": ["ch01-k01"]}) == ["ch01-k06"]  # ISO
    assert knowledge_ids_for("ch06", "q-ch06-single-021") == ["ch06-k07"]  # Prolog
    assert knowledge_ids_for("ch09", "q-ch09-short_answer-019") == ["ch09-k06"]  # hash function
    assert knowledge_ids_for("ch04", "future", {"knowledge_ids": ["ch01-k01", "ch04-k02", "ch04-k02", "unknown"]}) == ["ch04-k02"]
    assert knowledge_ids_for("ch04", "future") == []


def test_all_bank_questions_reachable_through_learning_filters(client, app):
    with sqlite3.connect(app.config["DATABASE"]) as db:
        qids = dict(db.execute("SELECT ext_id,id FROM questions"))
        # Fixture imports original files: later chapters have no stored mapping.
        stored = db.execute("SELECT d.metadata_json FROM questions q JOIN question_details d ON d.question_id=q.id WHERE q.ext_id='q-ch04-single-001'").fetchone()[0]
        assert not json.loads(stored).get("knowledge_ids")
    for code, chapter in CHAPTERS.items():
        expected = {qids[q] for q, ids in QUESTION_POINTS.items() if POINTS[ids[0]][0] == code}
        if not expected:
            continue
        seen = set()
        for point in chapter["points"]:
            response = client.get(f"/quiz/api/chapters/{code}/questions", query_string={"knowledge_id": point["id"]})
            assert response.status_code == 200
            actual = {q["id"] for q in response.json["questions"]}
            assert actual == {qids[q] for q, ids in QUESTION_POINTS.items() if point["id"] in ids}
            seen |= actual
        assert seen == expected


def test_learning_counts_and_empty_chapters(app, monkeypatch):
    from app import app as website
    monkeypatch.setitem(website.config, "DATABASE", app.config["DATABASE"])
    client = website.test_client()
    with sqlite3.connect(app.config["DATABASE"]) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("SELECT q.ext_id,c.code AS chapter_code,d.metadata_json FROM questions q JOIN chapters c ON c.id=q.chapter_id LEFT JOIN question_details d ON d.question_id=q.id").fetchall()
    catalog = {c["id"]: c for c in catalog_with_practice(rows)}
    assert sum(c["question_count"] for c in catalog.values()) == 832
    assert sum(c["unmapped_count"] for c in catalog.values()) == 0
    for code in ("ch00", "ch12"):
        html = client.get(f"/chapters/{code}").get_data(as_text=True)
        assert "本章暂无配套题库" in html
        assert "knowledge_id=" not in html
    for code in ("ch01", "ch04", "tb12"):
        html = client.get(f"/chapters/{code}").get_data(as_text=True)
        assert f'本章 {catalog[code]["question_count"]} 道题' in html
        for point in catalog[code]["points"]:
            if point["question_count"]:
                assert f'knowledge_id={point["id"]}' in html
                assert f'练习这个知识点 · {point["question_count"]} 题' in html


def test_unmapped_future_questions_are_counted_without_fabricated_links():
    catalog = catalog_with_practice([
        {"chapter_code": "ch04", "ext_id": "future", "metadata_json": "{}"},
        {"chapter_code": "ch04", "ext_id": "future2", "metadata_json": '{"knowledge_ids":["ch04-k02"]}'},
    ])
    chapter = next(c for c in catalog if c["id"] == "ch04")
    assert chapter["question_count"] == 2 and chapter["unmapped_count"] == 1
    assert sum(p["question_count"] for p in chapter["points"]) == 1
    assert next(p for p in chapter["points"] if p["id"] == "ch04-k02")["practice_mapped"]


def test_knowledge_entry_counts_cover_all_types_instead_of_only_single_choice(client):
    summary = client.get('/quiz/api/chapters?knowledge_id=ch04-k01')
    assert summary.status_code == 200
    assert summary.json['knowledge_title'] == '网络与协议分层'
    chapter = summary.json['chapters'][0]
    assert chapter['code'] == 'ch04' and chapter['question_count'] == 8
    assert chapter['type_counts']['single'] == 4
    questions = client.get('/quiz/api/chapters/ch04/questions?knowledge_id=ch04-k01').json['questions']
    assert len(questions) == 8
    for kind, count in chapter['type_counts'].items():
        filtered = client.get(f'/quiz/api/chapters/ch04/questions?knowledge_id=ch04-k01&type={kind}').json['questions']
        assert len(filtered) == count == sum(q['qtype'] == kind for q in questions)
    assert client.get('/quiz/api/chapters?knowledge_id=unknown').status_code == 400


def test_all_knowledge_summary_counts_match_actual_questions(client):
    for point, (code, _) in POINTS.items():
        response = client.get('/quiz/api/chapters', query_string={'knowledge_id': point})
        assert response.status_code == 200
        chapters = response.json['chapters']
        if code in {'ch00', 'ch12'}:
            assert chapters == []
            continue
        questions = client.get(f'/quiz/api/chapters/{code}/questions', query_string={'knowledge_id': point}).json['questions']
        assert len(chapters) == 1
        assert chapters[0]['question_count'] == len(questions)
        assert sum(t['question_count'] for t in response.json['types']) == len(questions)
        for kind, count in chapters[0]['type_counts'].items():
            assert count == sum(q['qtype'] == kind for q in questions)


def test_every_topic_remains_visible_in_map_and_practice_stays_below(app, monkeypatch):
    import re
    import xml.etree.ElementTree as ET
    from app import app as website
    from learning.mindmap import build_mindmap
    monkeypatch.setitem(website.config, 'DATABASE', app.config['DATABASE'])
    client = website.test_client()
    ns = {'s': 'http://www.w3.org/2000/svg'}
    for code, chapter in CHAPTERS.items():
        response = client.get(f'/chapters/{code}')
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        svg_markup = re.search(r'<svg class="mind-tree".*?</svg>', html, re.S).group()
        svg = ET.fromstring(svg_markup)
        links = svg.findall('.//s:a', ns)
        assert {link.attrib['href'][1:] for link in links} == {p['id'] for p in chapter['points']}
        assert all(link.attrib['href'].startswith('#') for link in links)
        assert '/quiz?' not in svg_markup
        if code not in {'ch00', 'ch12'}:
            assert html.index('class="practice-link"') > html.index('class="point-list"')
            assert 'type=all' in html
        layout = build_mindmap(chapter)
        for group in layout['groups']:
            for leaf in group['leaves']:
                assert 30 < leaf['y'] < layout['height'] - 30
                assert len(leaf['lines']) <= 3
