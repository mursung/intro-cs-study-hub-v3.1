-- 刷题后端数据库 schema
-- 全部使用 CREATE TABLE IF NOT EXISTS，不 DROP，init_db.py 可重复执行。

CREATE TABLE IF NOT EXISTS chapters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    order_no INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS knowledge_points (
    id INTEGER PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    chapter_id INTEGER NOT NULL REFERENCES chapters(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY,
    ext_id TEXT UNIQUE NOT NULL,
    chapter_id INTEGER NOT NULL REFERENCES chapters(id) ON DELETE CASCADE,
    kp_id INTEGER REFERENCES knowledge_points(id) ON DELETE SET NULL,
    stem TEXT NOT NULL,
    explanation TEXT NOT NULL DEFAULT '',
    source_page TEXT NOT NULL DEFAULT '',
    qtype TEXT NOT NULL DEFAULT 'single',
    order_no INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS options (
    id INTEGER PRIMARY KEY,
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    text TEXT NOT NULL,
    is_correct INTEGER NOT NULL DEFAULT 0 CHECK (is_correct IN (0,1)),
    order_no INTEGER NOT NULL DEFAULT 0,
    UNIQUE(question_id, label)
);

CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY,
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    answer TEXT NOT NULL,
    correct INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- 每题最多一个正确选项
CREATE UNIQUE INDEX IF NOT EXISTS ux_options_one_correct ON options(question_id) WHERE is_correct = 1;
CREATE INDEX IF NOT EXISTS idx_questions_chapter ON questions(chapter_id);
CREATE INDEX IF NOT EXISTS idx_options_question ON options(question_id);

-- Full-bank extensions keep all existing question IDs and submission history.
CREATE TABLE IF NOT EXISTS question_details (
    question_id INTEGER PRIMARY KEY REFERENCES questions(id) ON DELETE CASCADE,
    reference_answer TEXT NOT NULL DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS question_knowledge_points (
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    knowledge_point_id INTEGER NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
    PRIMARY KEY(question_id, knowledge_point_id)
);
CREATE TABLE IF NOT EXISTS submission_reviews (
    submission_id INTEGER PRIMARY KEY REFERENCES submissions(id) ON DELETE CASCADE,
    assessment TEXT NOT NULL CHECK(assessment IN ('mastered', 'revisit'))
);
