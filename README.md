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
