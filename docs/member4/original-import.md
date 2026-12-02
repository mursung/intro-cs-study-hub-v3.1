# 题库导入步骤

导入脚本只用 Python 3 标准库（`json`、`sqlite3`、`argparse`、`pathlib`），不必安装第三方包。下面的命令都在**本交付目录**下执行；以后合并进仓库时，把该目录当作仓库根目录即可（或把 `data/`、`scripts/` 按同样相对位置放好）。

## 1. 确认 Python 版本

需要 Python 3.8 或更高版本（使用了 `INSERT ... ON CONFLICT DO UPDATE`）：

```bash
python3 --version
```

## 2. 可选：建立虚拟环境

本脚本没有第三方依赖，直接用系统 Python 也可以。若希望和整站 Flask 环境保持一致，可以建一个空的虚拟环境：

**macOS / Linux：**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows（cmd）：**

```bat
python -m venv .venv
.venv\Scripts\activate
```

无需 `pip install`。`requirements-import.txt` 里只是说明了这一点。

## 3. 先做一次演练（不写库）

```bash
python3 scripts/import_questions.py --dry-run
```

应看到将导入 3 个章节、19 个知识点、30 道题（其中 8 道样题），并且提示未写入数据库。

首轮联调如果只想导入样题，改用：

```bash
python3 scripts/import_questions.py --dry-run --questions data/questions.sample.json
```

此时题目数为 8。

## 4. 正式导入

```bash
python3 scripts/import_questions.py
```

默认会：

- 读取 `data/chapters.json`、`data/knowledge_points.json`、`data/questions.json`
- 在 `data/quiz.sqlite3` 建表（若不存在）并按 `question_id` upsert

也可以指定路径：

```bash
python3 scripts/import_questions.py --db data/quiz.sqlite3 --questions data/questions.json
```

只导入 8 道样题（给成员 2、3 首轮联调用）：

```bash
python3 scripts/import_questions.py --questions data/questions.sample.json
```

注意：样题文件只含 8 道题。如果库里已经有完整 30 题，再只导入样题文件，不会删除其余题目，只会更新这 8 道的内容。

## 5. 验证去重：再导入一次

不要清空数据库，把同样的命令再跑一遍：

```bash
python3 scripts/import_questions.py
```

脚本会打印「导入前题目数」和「导入后题目数」。两次数字应相同，并出现「本次导入未增加题目数（按 question_id upsert）。」

也可以一次做完「导入两次 + 按章打印」：

```bash
python3 scripts/import_questions.py --self-test
```

`--self-test` 会先删除已有的 `data/quiz.sqlite3` 再重建，适合本地验收，不要在已经写入过其他测试数据的库上使用。

## 6. 按章节查看题干、选项和答案

```bash
python3 scripts/import_questions.py --verify
```

会先执行一次导入（upsert），再按 `chapter_id` 打印每道题的题干、全部选项，并用 `<-- 正确答案` 标出 `correct_option_id`。

只查看、不再次导入时，只要库已经存在，也可以用 SQLite 命令行：

```bash
sqlite3 data/quiz.sqlite3
```

```sql
-- 第 1 章全部题目
SELECT question_id, stem, correct_option_id
FROM questions
WHERE chapter_id = 1
ORDER BY question_id;

-- 某题的选项
SELECT option_id, text
FROM question_options
WHERE question_id = 'q-ch01-001'
ORDER BY position;

-- 样题清单
SELECT question_id, chapter_id, correct_option_id
FROM questions
WHERE sample = 1
ORDER BY question_id;
```

把 `chapter_id` 换成 `2` 或 `3` 即可核对其余两章。

## 7. 表结构（供成员 3 接入）

与《接口与协作交接说明》第 5、6、7.1 节字段对齐：

| 表 | 作用 |
| --- | --- |
| `chapters` | `chapter_id`, `title_en`, `title_zh` |
| `knowledge_points` | `knowledge_point_id`, `chapter_id`, `title_zh`, `title_en` |
| `questions` | 题干、`correct_option_id`、`explanation`、来源页和题号、`review_status`、`review_notes`、`sample` |
| `question_options` | 每题选项（`option_id`, `text`, `position`） |
| `question_knowledge_points` | 题目与知识点的多对多关系 |

判分时：按 `question_id` 取 `correct_option_id` 和 `explanation`，不要把正确答案放进「读取练习题目」的接口响应里。读取题目时返回 `stem` 与 `question_options` 即可。

`review-queue.json` 默认不导入。里面是整理时发现但未纳入正式题库的问题题，供后续复核，不要直接用于刷题页。

## 8. 常见问题

- **提示没有 `python3`：** Windows 上可改用 `python scripts/import_questions.py`。
- **想换数据库位置：** 加 `--db 路径`。
- **重复导入后题目变多：** 不应当发生。若出现，先确认没有改过 `question_id`，再检查是否对同一数据库混入了另一份 JSON（例如先导入 30 题再导入一份 `question_id` 不同的拷贝）。
- **章节存在但暂无题目：** 这是后端接口的约定，导入脚本只负责写入已整理的题目；第 4 章及以后尚未纳入本批次。
