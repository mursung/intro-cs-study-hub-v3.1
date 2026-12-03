# 完整题库接入

## 内容与来源

来源为用户提供的 IntroCSTestBank.pdf，124 页，SHA-256 为 `f53dc5135140e60754847e4a818917188355420ecdc9c7d631f2ecad04f3bbf0`。

共 620 道编号题（248 单项选择、238 填空／简答、134 综合应用）以及 212 条术语配对，共 832 个练习条目。术语表的每一行拆为一道配对题，候选项为同章术语，按字母序展示。另保留原 3 道演示题，数据库总计 835 题。

已有成员四的 30 个 question_id 全部沿用，其中此前暂缓的 LZW 题以“自行核对”方式接入。其他题号使用 `q-chNN-题型-原题号`，配对题以原术语表行号编号。原题号不是数据库数值 id。第一章选择题 12 在原 PDF 误印为 121，保留原编号以便查找。

`data/full-bank/questions.json` 保留成员四约定的 question_id、chapter_id、knowledge_point_ids、type、stem、options(option_id/text)、correct_option_id、explanation、source_file、source_page、source_question_number、review_status、review_notes、sample。

扩展字段：

| 字段 | 用途 |
| --- | --- |
| qtype | single / short_answer / matching / essay |
| reference_answer | 原题库参考答案；图示答案保留图片 |
| grading_mode | automatic / self_review |
| chapter_code | 站内章节代码；原题库第十二章为 tb12 |
| knowledge_ids | 成员五学习页的稳定锚点，区别于成员四数据库知识点编号 |
| prompt_images / answer_images | 原题与参考答案的清晰裁图，保留图表、代码、数学符号和跨页内容 |
| context_images | 第二章机器语言参考表 |
| show_original | 复杂图表题默认展开原题 |

实际导入仍读取 `data/*.json` 第一层的章节文件。其 options 转为 label/text/is_correct，ext_id 对应 question_id；source_pdf_page 是 PDF 物理页码，source_page 是可读的来源说明。归档子目录不重复导入。

原图裁切坐标保存在 `data/full-bank/source-regions.json`，图片保存在 `static/bank`；运行网站不需要 PDF 解析依赖或原 PDF 文件。源 PDF 没有自动上传到仓库。

图片已按展示内容去重：删除 1115 张与网页题干、选项或参考答案重复的纯文字图片；保留 178 张电路/树图、表格、竖式、数字方格、上下标数学排版及代码排版图。含有效图表的图片保留完整上下文。机器指令表独立保留，普通题干没有图片时不显示空图表框。33 道此前依赖图片展示的普通选择题已补回真实文字选项。

代码排版图暂时保留，等待用户对代码类的单独选择；不自动删除可能依赖缩进或多列结构的信息。逐文件保留依据和删除清单见 `data/full-bank/asset-policy.json`。

图片需要重建时可安装可选依赖 pypdfium2、Pillow，并运行 `python scripts/render_bank_assets.py --pdf 原文件路径`；工具先检查源文件哈希，防止拿不同版 PDF 错位裁图，并且仅重建保留清单中的图片，不重新生成已删除的重复文字图片。

## 共用数据库与升级

继续使用 schema.sql 和根目录 quiz.db，不新建另一套生产数据库。新增 question_details 保存原参考答案及来源元数据，question_knowledge_points 保存原数据库知识点的多对多关系，submission_reviews 保存主观题自评。保留原 questions、options、submissions 及稳定题号。

`scripts/import_questions.py --verify` 在 `.backups` 先备份，再按 ext_id 更新。重复执行不增加题目，不删除题目作答历史；没有使用 --reset。submissions.correct 的 1/0 分别表示自动判分对/错，-1 表示未自动判分，不应作为错题或计入自动正确率。主观题原始大小写和换行保留。

## 前后端协议

- `GET /quiz/api/chapters` 保留 chapters，新增每章 type_counts 与总题型 types。
- `GET /quiz/api/chapters/<code>/questions?type=single&knowledge_id=ch01-k04` 支持题型、知识点筛选。省略参数保持原取题行为。返回 qtype、options、题干图片和作答方式；不返回正确选项、参考答案、答案图片或解析。
- `POST /quiz/api/submit` 保留 question_id + option，同时接受 answer。选择/配对验证选项归属；填空和综合保存文本。返回 correct（自动判分为布尔值，自评为 null）、grading_mode、reference_answer、answer_images、knowledge_links 和 submission_id。旧 correct_option、explanation、knowledge_point、source_page 字段继续保留。
- `POST /quiz/api/self-review` 接受 submission_id 和 assessment（mastered / revisit），可更新自评；不修改自动判分结果。

每题可单独核对，核对后锁定该题答案；整组提交会跳过已经成功保存的题。网络失败时保留当前答案和已返回的结果，可重试。进入知识点使用新标签页，以保留本次练习与结果。

## 知识点回跳

第一章按题意对接已有 ch01-k01 至 ch01-k07，并保留成员四 kp-ch01-* 编号。允许一道题对应多个学习知识点。学习页传入 chapter_id、knowledge_id 后实际按知识点筛选。

后端仅为 learning/content.json 中存在的知识点生成锚点。没有细分映射时返回对应章节；演示题返回章节目录。其他章节的知识点正文仍由内容成员补齐，不伪造锚点。第十二章题库使用独立 /chapters/tb12；课程 /chapters/ch12 保留原内容。

## 原题勘误

完整清单见 `data/full-bank/manifest.json` 的 review_required。原答案保留，以便老师和题库成员复核。已发现的重复正确选项、十六进制题的错误前提、LZW 编码约定缺失、旧 Unicode 模型、9 位机器掩码、二叉树题措辞矛盾、缺失语境，以及计算理论参考答案问题，均有提示；有歧义的选择题不自动判分。

第六、七、十、十二章术语表的部分描述列在 PDF 中没有对齐，已对照原行修正拆列。只有图片的三道参考解答显示“参考解答为图示”，不编造文字答案。

其余参考答案已与文件提取结果对照，不代表全部教材答案已经由教师逐题复核。保持英文原题，不自动翻译或编造中文解析；成员四已有中文解析保留。

## 验收

```text
.venv\Scripts\python.exe scripts/import_questions.py --dry-run
.venv\Scripts\python.exe scripts/import_questions.py --self-test
.venv\Scripts\python.exe -m pytest -q
npm --prefix tests/ui ci --ignore-scripts
npm --prefix tests/ui test
```

自测在临时数据库执行，覆盖完整数量与题型、来源/图片、重复导入、保留旧记录、答案不提前泄露、选择判分、主观答案与自评持久化、知识点筛选/回跳和第十二章隔离。UI 的 Node.js + jsdom 测试验证题型导航、答案保留、单题核对、主观题自评、断线重试与整组汇总，不替代真实浏览器的布局验收。普通网站运行只需 Python 依赖。

人工验收：打开 /quiz，切换四类导航；第一章补码题核对后回到 #ch01-k04；简答填入文本后核对并自评；查看第一章电路图、第八章跨页树图、第二章机器语言指令表；确认手机端无横向溢出。
