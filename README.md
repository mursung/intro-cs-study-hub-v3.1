# intro-cs-study-hub

计算机科学导论课程复习网站，提供章节知识点、课程课件与在线刷题。

## 本地启动

先安装 Python 3.9 或更新版本，再用 VS Code 打开仓库文件夹，选择「终端 → 新建终端」。以下命令在包含 `app.py` 和 `requirements.txt` 的目录中执行。

### macOS / Linux

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m flask --app app run
```

### Windows（PowerShell）

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app run
```

如果 Windows 找不到 `py`，但 `python --version` 能显示 Python 3.9 或更新版本，把第一行改成 `python -m venv .venv`。

启动后，用浏览器打开终端显示的地址，默认是 [http://127.0.0.1:5000](http://127.0.0.1:5000)。在终端按 `Ctrl+C` 可以停止服务。

第一次启动时执行全部三行。以后日常启动只运行最后一行。`requirements.txt` 有更新时，重新运行安装依赖的那一行。

## 题库与数据库

完整题库包含 832 个练习条目：248 道单项选择、238 道填空／简答、212 道术语配对、134 道综合应用。另保留 3 道旧版演示题。界面先选择题型，再选择章节，也支持从知识点页直接进入相关练习。

项目统一使用仓库根目录的 `quiz.db`。拉取题库更新后，在仓库根目录执行以下命令；导入器先备份现有库，再按稳定题号更新，保留作答记录。

```text
.venv\Scripts\python.exe scripts/import_questions.py --dry-run
.venv\Scripts\python.exe scripts/import_questions.py --verify
```

macOS / Linux 将解释器路径换成 `./.venv/bin/python`。不要使用 `--reset` 更新已有数据库。

选择与术语配对自动判分；填空／简答、综合题和有答案争议的选择题提交后查看参考答案、自评，不混入自动正确率。每道题可单独点击“核对本题”，也可完成本组后提交汇总。原题图表可打开大图。

题库第十二章“计算理论”单列为 `tb12` 补充专题，不覆盖课程第十二章“从监督学习到强化学习”。第一章使用现有 7 个知识点的稳定锚点；其他章知识点尚未整理时返回对应章节，不生成虚构链接。

字段、接口、勘误和验收见 [完整题库接入说明](docs/full-question-bank.md)。
