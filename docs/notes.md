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


============
个人说明部分

本后端+数据库内容在文件夹 intro-cs-study-hub内

第一个：看data/ch01.json
    如果我没猜错的话，这个地方是存放题库的地方。现在TRAE往里面放了几道例题用做demo
    嗯呢，似乎全是选择题
第二个：看docs/database-setup.md
    这个是ai写的md说明
    它使用SQLite单文件数据库，建表语句集中在schema.sql，通过init_db.py导入数据
    启动方法：  在仓库根目录 python init_db.py
                读取schema.sql建表
                读取data/*.json，把题库导入quiz.db

晕了，我先看schema.sql，看看建表语句

===
schema.sql:CREATE TABLE IF NOT EXISTS:仅在表不存在时创建表

总共有5张表+3个索引

5张表：
chapter：章节  code是占位编号 title是章节名  order_no控制显示顺序  id用了AUTOINCREMENT 自动增长
knowledge_point：知识点  summary是知识点简介
question：题目  核心表。
    ext_id是题目编号  stem是题干  explanation是解析  source_page是来源页面
option：选项
answer：答案

三个索引
ux_options_one_correct_per_question：选项表 唯一索引 每题最多一个正确答案
ix_chapters_order_no：章节表 索引 按order_no排序
ix_options_is_correct：选项表 索引 按is_correct排序

这个似乎还有缺陷。接下来需要改。
接下来看init_db.py
===
init_db.py:
函数功能解释：
connect:打开数据库文件
init_schema:执行建表语句
load_all_files+validate:导入题库
import_file:导入单个文件
commit:统一提交

剩下的文件也顺手过一遍：

===
app.py:
网站的总入口，文件很短。
from flask import Flask, render_template: 引入 Flask 和渲染页面的函数
app = Flask(__name__): 创建应用
from quiz import quiz_bp + app.register_blueprint(quiz_bp): 把刷题模块（蓝图）挂到应用上
@app.get("/") + home(): 访问根路径时渲染 templates/index.html

嗯呢，它基本不干活，就是"组装"：建应用、挂蓝图、给个首页。真正干活的在 quiz/ 里。

===
quiz/__init__.py:
刷题模块的门面。
quiz_bp = Blueprint("quiz", __name__, url_prefix="/quiz"): 建蓝图，接口统一加 /quiz 前缀
@quiz_bp.record_once → _on_load: 蓝图注册时，把 close_db 挂到 appcontext teardown，请求结束自动关库
from . import routes 放最后: 避免循环导入（routes 要用 quiz_bp）

===
quiz/db.py:
管数据库连接，原则是"一个请求一个连接"。
DEFAULT_DB: 默认指向应用根目录下的 quiz.db
get_db(): 第一次调用时连库并存在 g 上，同一请求后面复用；路径优先取 app.config["DATABASE"]（测试时换成临时库）；顺手设 row_factory = sqlite3.Row（能按列名取值）和 PRAGMA foreign_keys = ON（开外键）
close_db(): 从 g 里取出连接关掉，由上面注册的 teardown 自动调用

===
quiz/routes.py:
接口全在这儿。
error_response(): 统一错误格式 {"error": {"code": ..., "message": ...}}
GET /quiz/api/health: 健康检查，返回题数
GET /quiz/api/chapters: 章节列表，带每章题目数
GET /quiz/api/chapters/<code>/questions: 取某章题目+选项；注意不返回 is_correct 和解析，防止提前泄题
_normalize_label(): 选项字母统一转大写、去空格
POST /quiz/api/submit: 提交判分。校验 JSON → 题号 → 答案非空 → 选项属于该题 → 查正确答案 → 比对 → 写一条 submissions → 返回对错/正确答案/解析/知识点/来源页

===
templates/index.html:
最简单的首页，只有标题和一句"章节知识点 · 课程课件 · 在线刷题"。app.py 的 home() 渲染的就是它。目前还没接接口，算个占位页面。

===
tests/conftest.py:
pytest 的公共夹具。
REPO_ROOT + sys.path: 把仓库根目录加进导入路径，才能 import quiz 和 init_db
app 夹具: 自己建一个 Flask，注册 quiz_bp，config["DATABASE"] 指向 tmp_path 下的临时库，再复用 init_db 的函数把题库灌进去
client 夹具: app.test_client()，用来模拟发请求
注意它故意不 from app import app，测试和正式入口分开。

===
tests/test_quiz.py:
后端接口测试，A1~A10：
A1 空目录能建库；A2 跑两次第二次"新增 0"（幂等）；A3 章节列表有 ch01、题数 3；A4 取题不含 is_correct/explanation；A5 答对返回 correct=true 和解析/知识点；A6 答错返回正确答案；A7 五种空答案都 400 empty_answer；A8 题号不存在 404、选项不存在 400；A9 非法 JSON 400 bad_request；A10 章节不存在 404 invalid_chapter。

===
requirements.txt:
两行：Flask==3.1.3 和 pytest==9.2.0。一个跑网站，一个跑测试，README 开头 pip install 装的就是它。

===
quiz.db:
SQLite 单文件数据库，init_db.py 跑出来的成品。表和数据都在这一个文件里，用 SQLite 工具打开能看到 chapters / knowledge_points / questions / options / submissions 五张表。属于生成物，一般不用手写。

===
.gitignore:
告诉 git 哪些文件别提交：__pycache__/、.venv/、.pytest_cache/、tempCodeRunnerFile.py 等等。基本是 Python 通用模板，主要是别把虚拟环境和缓存传上去。

===
.screenshots/:
空目录，看名字是放截图的，现在还没内容。

===
README.md:
你现在看的这份。上半段是项目说明和启动步骤，下半段是个人学习笔记。