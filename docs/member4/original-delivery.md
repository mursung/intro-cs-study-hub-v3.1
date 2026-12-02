# 成员 4｜题库整理与导入（首版交付）

本目录是「计算机科学导论学习站」中成员 4 的本地交付物，可直接并入仓库 `C14H22/intro-cs-study-hub`（建议放在仓库根目录，或保持 `data/`、`scripts/`、`docs/` 的相对位置）。

本批次只提供题库数据、导入脚本和说明，不含知识点正文、刷题页面或判分 API（那些分别由成员 5、2、3 负责）。

## 文件说明

```
data/questions.json            正式题库，30 道已复核单选题，含 sample 标记
data/questions.sample.json     上面 8 道样题的副本，供成员 2、3 首轮联调
data/chapters.json             章 1–3 的编号与中英文标题，供成员 5 对齐
data/knowledge_points.json     知识点编号与短标题（无长篇正文）
data/review-queue.json         整理时发现、未纳入正式题库的问题题
data/quiz.sqlite3              运行导入脚本后生成，不必提交到 Git
scripts/import_questions.py    读 JSON，按 question_id upsert 到 SQLite
docs/IMPORT.md                 建环境、导入、按章查看、验证去重的步骤
requirements-import.txt        说明导入脚本无第三方依赖
```

题目全部来自 J. Glenn Brookshear《Computer Science: An Overview》Test Bank（`brookshear-test-bank.pdf`）。完整试题库 PDF **不要**放进仓库。本目录也未附上该文件。

## 覆盖范围

| 项目 | 数量 |
| --- | --- |
| 正式题（`review_status=ok`） | 30 |
| 样题（`sample=true`，均为已复核） | 8，覆盖第 1、2、3 章 |
| 第 1 章 Data Representation | 10 |
| 第 2 章 Data Manipulation | 10 |
| 第 3 章 Operating Systems | 10 |
| 复核队列 | 10（选项重复、排版重叠或选项位数错误等） |

题干和选项保留英文原文，只整理了单选题。解析用简短中文写了 2–4 句，并对照 PDF 原页核对过官方 ANSWER。

## 编号规则

请成员 5 在写章节目录和知识点页时沿用下列编号；页面上的显示名称可以再商量，引用时请用稳定编号。

### 章节 `chapter_id`

与试题库章名一致，使用整数：

| chapter_id | title_en | title_zh |
| --- | --- | --- |
| 1 | Data Representation | 数据表示 |
| 2 | Data Manipulation | 数据操作 |
| 3 | Operating Systems | 操作系统 |

### 题目 `question_id`

格式：`q-ch{章号两位}-{序号三位}`，例如 `q-ch01-001`。序号是本批次正式题库内的顺序，**不是**试题库原题号。原题号记在 `source_question_number`，原页码记在 `source_page`（PDF 从 1 起的页码，不是 txt 行号）。

### 知识点 `knowledge_point_id`

格式：`kp-ch{章号两位}-{英文短名}`，例如 `kp-ch01-binary`。题目用 `knowledge_point_ids` 数组关联，一道题可以对应一个或多个知识点。

当前知识点清单见 `data/knowledge_points.json`，与正式 30 题的对应关系如下。

**第 1 章**

- `kp-ch01-boolean` 布尔运算
- `kp-ch01-binary` 二进制与十六进制表示
- `kp-ch01-twos-complement` 补码表示与溢出
- `kp-ch01-floating-point` 浮点表示
- `kp-ch01-storage` 主存与海量存储
- `kp-ch01-error-control` 奇偶校验与纠错码
- `kp-ch01-compression` 数据压缩
- `kp-ch01-encoding` 编码系统（ASCII、Unicode、MIDI 等）

**第 2 章**

- `kp-ch02-cpu` CPU 组成与寄存器
- `kp-ch02-machine-lang` 机器语言与指令格式
- `kp-ch02-data-transfer` 数据传送指令
- `kp-ch02-alu-ops` 算术与逻辑运算
- `kp-ch02-control-flow` 控制流指令
- `kp-ch02-architecture` 计算机结构与并行处理

第 2 章部分题目引用试题库中的 “language description table”（教材附录 C 的机器语言表）。刷题页如需展示该表，请与成员 2、5 商量是否另附一页说明，本题库未复制整张表。

**第 3 章**

- `kp-ch03-components` 操作系统组成与内核
- `kp-ch03-processes` 进程、时间片与上下文切换
- `kp-ch03-sync` 临界区、信号量与死锁
- `kp-ch03-bootstrap` 引导过程
- `kp-ch03-files` 文件与目录管理

### 选项 `option_id`

沿用原题标签，一般为 `A`、`B`、`C`，部分题有 `D`。原题只有三个选项的，这里也只保留三个，不补造选项。

## 8 道样题（首轮联调）

| question_id | 章 | 原题号 | 正确答案 |
| --- | --- | --- | --- |
| q-ch01-001 | 1 | 1 | A |
| q-ch01-002 | 1 | 4 | D |
| q-ch01-005 | 1 | 10 | B |
| q-ch02-001 | 2 | 1 | D |
| q-ch02-002 | 2 | 2 | C |
| q-ch02-006 | 2 | 8 | A |
| q-ch03-001 | 3 | 1 | B |
| q-ch03-003 | 3 | 4 | C |

联调建议先导入 `data/questions.sample.json`，按 `chapter_id` 取题，分别提交正确答案、错误答案和空答案。

## 如何导入

详见 [docs/IMPORT.md](docs/IMPORT.md)。最短路径：

```bash
python3 scripts/import_questions.py --dry-run
python3 scripts/import_questions.py
python3 scripts/import_questions.py          # 再跑一次，题目数应不变
python3 scripts/import_questions.py --verify # 按章打印题干、选项、答案
```

或一次验收：

```bash
python3 scripts/import_questions.py --self-test
```

导入脚本无额外依赖，不需要改项目的 `requirements.txt`，除非整站其他模块另有需要。

## 待队友确认的事项

请成员 5（以及共同维护目录的同学）确认：

1. 三个章节的中文译名是否采用「数据表示 / 数据操作 / 操作系统」。若课程课件或中译本有固定译法（例如把 Data Manipulation 译成「数据操纵」），告诉成员 4，以便同步 `chapters.json`。
2. 上述知识点编号和短标题是否可直接用于知识点页和「从解析返回知识点」的链接。若要增删或改名，请保持 `knowledge_point_id` 稳定，或列出对照表。
3. 第 2 章机器语言题是否需要在知识点页或刷题页附上 language description table。
4. 首版是否只覆盖这三章；后续扩章时继续用 `chapter_id = 4, 5, …` 和 `q-ch04-001` 这样的规则。

请成员 3 确认：

1. 本目录的 JSON 字段和 SQLite 表结构是否足够支撑 `GET /api/questions` 与 `POST /api/answers`（交接说明第 6 节草案）。
2. 重复导入按 `question_id` upsert 这一约定是否采用；若后端改用别的库（不是 SQLite），仍建议按同一 `question_id` 更新而非插入。

请成员 2 确认：样题数量和三章覆盖是否够做页面联调。选项数量不统一（有的题只有 A–C），页面不要写死四个选项。

## 试题库质量问题（摘要）

试题库部分页面选项挤在一起或印错，已对照 PDF 原页核过。这类题**没有**放进正式 30 题，而写入 `data/review-queue.json`，并在 `review_notes` 里说明原因。主要问题包括：

- 第 1 章第 2 题：出现两个 C 选项，没有 D。
- 第 1 章第 5、6 题：B 和 D 都是 `11111011`。
- 第 1 章第 11 题：A、B 印成「A. 2 1/2B. 3/16」。
- 第 1 章第 12 题：题号印成「121」，选项和答案其实完整，复核后可升入正式题库。
- 第 2 章第 4 题：选项印成「A. 25FFB. 9555」「C. 15FFD. 8555」，看不到独立的 B、D，但官方答案是 B。
- 第 2 章第 9 题：B、C 印成「B. Main memoryC. Mass storage」。
- 第 2 章第 15、16 题：选项 D 印成 9 位的 `011111111`（第 15 题的官方答案恰好是 D）。
- 第 2 章第 20 题：B、C、D 印成「B. B133C. B233D. B333」。

另外还有一些不影响选项完整性的原文笔误，未改原文，也未收入正式 30 题，例如第 3 章第 6 题 stem 中的 `indicted`（似为 indicated）、第 16 题选项 `Pipeling`（似为 Pipelining）、第 19 题 `word-wide` / `a airline`、第 20 题 `Neither A not B`。复核队列里只收了结构残缺或答案无法唯一对应的题目，没有擅自改官方答案。

## 不在本交付范围内的事项

- 不接管首页、刷题前端、判分 API、知识点正文或课件。
- 不把 12 章全部试题抄入库。
- 在拿到 GitHub 账号并确认可以推送到私有仓库之前，不向远程仓库推送。
