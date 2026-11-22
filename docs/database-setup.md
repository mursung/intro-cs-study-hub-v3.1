# 数据库初始化与题库维护说明

本模块使用 **SQLite 单文件**数据库（默认 `quiz.db`，位于应用根目录），
不引入迁移框架，全部建表语句集中在 `schema.sql`，通过 `init_db.py` 建库并导入题库。

## 1. 快速初始化

在仓库根目录执行：

```bash
python init_db.py
```

- 读取 `schema.sql` 建表（全部 `CREATE TABLE IF NOT EXISTS`，可重复执行）。
- 读取 `data/*.json`，把题库导入 `quiz.db`。
- 结束时打印每个文件「新增 X 题，更新 Y 题」，以及全库「共 N 章 / M 题」。

## 2. 常用参数

| 参数 | 作用 |
| --- | --- |
| `--db <路径>` | 指定数据库文件路径（默认 `./quiz.db`）。测试用临时库时通过 `app.config["DATABASE"]` 覆盖。 |
| `--reset` | 先删除数据库文件再重建。仅在确认要清空重灌时使用。 |

示例：

```bash
# 导入到指定库
python init_db.py --db /tmp/quiz.db

# 清空重建
python init_db.py --reset
```

## 3. 幂等性

`init_db.py` 可重复执行：

- 章节 / 知识点 / 题目使用 `INSERT ... ON CONFLICT(code/ext_id) DO UPDATE`，
  同一份题库导入两次，题目数不变。
- 选项采用「先 `DELETE` 该题所有选项再重新插入」，避免改题后残留脏数据。

预期输出（连跑两次）：

```
ch01.json: 新增 3 题，更新 0 题        # 第一次
全库共 1 章 / 3 题
ch01.json: 新增 0 题，更新 3 题        # 第二次
全库共 1 章 / 3 题
```

## 4. 导入前校验

写入数据库前会对所有 `data/*.json` 做校验，**任一校验失败则打印全部错误并以退出码 1 结束，不写库**：

- 每道题 `ext_id` 全局唯一（跨文件也不能重复）。
- 每道题至少 2 个选项。
- 同一题内选项 `label` 不重复。
- 每道题正确答案恰好 1 个。
- 题目引用的 `knowledge_point.code` 必须在本文件 `knowledge_points` 中存在。

## 5. 题库文件格式（data/*.json）

按章节一个 JSON 文件，文件名建议与章节 `code` 对应（如 `ch01.json`）：

```json
{
  "chapter": {"code": "ch01", "title": "计算机系统基础", "order_no": 1},
  "knowledge_points": [
    {"code": "kp01-01", "title": "数制与编码", "summary": "..."}
  ],
  "questions": [
    {
      "ext_id": "ch01-q001",
      "stem": "题干",
      "options": [
        {"label": "A", "text": "..."},
        {"label": "C", "text": "...", "is_correct": true}
      ],
      "explanation": "解析",
      "knowledge_point": {"code": "kp01-01"},
      "source_page": "教材 第 2 章"
    }
  ]
}
```

说明：

- `chapter.code` 与 `knowledge_points[].code` 是占位编号，后续由成员 5 定稿后替换；
  **后端代码不硬编码任何章节号或知识点号**。
- `options[].is_correct` 为 `true` 的选项即正确答案，每题必须恰好 1 个。
- `label` 入库时会统一转大写并去空白，前端传参也按此规则比较。

## 6. 维护题库

- **新增章节**：在 `data/` 下新增 `chXX.json`，重新执行 `python init_db.py` 即可（幂等）。
- **修改题目**：直接编辑对应 JSON，重新执行 `python init_db.py`；选项会先删后插，不会残留。
- **删除题目**：从 JSON 中移除后重新导入——注意当前导入逻辑是「upsert」，
  已删除的题目不会自动从库中清除。如需彻底清掉，使用 `python init_db.py --reset` 全量重建。

## 7. 表结构概览

详见 `schema.sql`，共五张表：`chapters`、`knowledge_points`、`questions`、`options`、`submissions`，
并在 `options(question_id) WHERE is_correct = 1` 上建唯一索引保证每题最多一个正确答案。

---

## 可粘贴进 README 的片段

> 以下片段可直接复制到项目 README 中，供团队成员参考：

````markdown
## 刷题后端（成员 3）

### 初始化数据库

```bash
# 安装依赖
pip install -r requirements.txt

# 建库并导入题库（生成 quiz.db）
python init_db.py
```

`init_db.py` 幂等，可重复执行；支持 `--db <路径>` 指定库、`--reset` 清空重建。
题库放在 `data/` 下，按章节一个 JSON 文件，格式见 `docs/database-setup.md`。

### 接口（前缀 /quiz，请求响应均为 application/json）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/quiz/api/health` | 健康检查，返回 `{"ok": true, "questions": N}` |
| GET | `/quiz/api/chapters` | 章节列表（含每题数） |
| GET | `/quiz/api/chapters/<code>/questions` | 取某章题目（**不含答案**） |
| POST | `/quiz/api/submit` | 提交答案判分，返回对错 / 正确答案 / 解析 / 知识点 |

错误响应统一为 `{"error": {"code": "...", "message": "..."}}`，前端按 `code` 分支。
错误码：`bad_request` / `invalid_question` / `empty_answer` / `invalid_option` / `invalid_chapter`。
````
