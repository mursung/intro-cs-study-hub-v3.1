# 成员四题库审核与学习页接入

> 本文保留 2026-12-02 的首批交付审核记录。完整题库及多题型、知识点映射现状以 [完整题库接入说明](full-question-bank.md) 为准。

本次基于本地 main 快照 42713c1 检查，原始交付保存在 data/member4 和 docs/member4 中。正式导入采用网站已有 schema.sql、init_db.py 与根目录 quiz.db。

## 审核结果

- 原交付共 30 道单选题，3 章各 10 道，其中 8 道标记为联调样题。另有 10 道待复核题。
- 检查了题号唯一性、选项、答案引用、章节与知识点引用、解析、来源页码；原题文字与答案按本地 IntroCSTestBank.pdf 对照。
- q-ch01-009 的官方答案为 B，但原解析按预设短语替换说明，不能说明标准 LZW 的逐步词典构建。暂缓进入练习，记录于 data/member4/integration-review.json，交成员四复核教材约定。
- 第二章 5 道题依赖 language description table。根据原题库第二章附表，补充了本题所需的 8 位寄存器及 LOAD/STORE/MOVE/ROTATE 规则到题干，答案保持原样。
- 当前正式题 29 道，按章为 9、10、10。另保留旧版 3 道演示题于 demo 章节，沿用原题 ext_id，以保留既有作答记录。
- 原 10 道待复核题、暂缓题和样题副本都存于 data/member4，当前导入器只读取 data 目录第一层的章节文件，避免重复或误导入。

## 导入

在仓库根目录执行

```powershell
.\.venv\Scripts\python.exe scripts/import_questions.py --dry-run
.\.venv\Scripts\python.exe scripts/import_questions.py --verify
```

默认写入现有 quiz.db，复用现有后端导入函数及表结构。写入前在 .backups 中保存 SQLite 备份，按 ext_id 更新。无需 --reset。测试重复导入可运行 --self-test，它只使用临时数据库。

后续维护 data/ch01.json、data/ch02.json、data/ch03.json。data/member4 保存交付原件用于回查，不直接作为现有应用的导入输入。

原脚本使用的 data/quiz.sqlite3 及独立表结构未接入。原文档保存在 docs/member4 供对照，实际启动和导入以本说明为准。

## 编号与知识点

当前数据库一个题目支持一个知识点，导入采用成员四 knowledge_point_ids 的第一项作为主知识点，完整列表保留在章节 JSON 与原件中，待成员三扩展多对多关系。

成员四的 kp-ch01-* 与成员五的 ch01-k01 等仍为不同体系。本次保留原编号，没有推测或改写学习页的稳定锚点；知识点精确筛选和逐题回跳需三方确认映射后实现。

## 学习页

学习页继承 templates/base.html，接入公共导航、背景、颜色与响应式排版，保留 13 章、第一章 7 个知识点正文与锚点。搜索添加标签，章节页添加知识点目录，公共导航正确标出当前模块。

缺失 PDF 时列表显示“课件 PDF 待配置”；直接访问缺失 PDF 返回带导航与章节内容的 404 提示。已有 PDF 可正常打开，知识点可跳至物理页码。原始课件仍需资料负责人补充到 learning/slides，文件名与 learning/content.json 保持一致。
