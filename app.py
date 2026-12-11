import os

from flask import Flask, redirect, render_template, url_for

from learning import learning
from portal import init_app as init_portal
from quiz import quiz_bp

app = Flask(__name__)
app.config.setdefault("ADMIN_PASSWORD", os.environ.get("ADMIN_PASSWORD", "admin12345"))
app.secret_key = os.environ.get("SECRET_KEY", "cs-study-local-dev-secret")

# 刷题后端
app.register_blueprint(quiz_bp)

# 章节知识点与课件模块
app.register_blueprint(learning)

# 站点页面、交流区、公告与考试节点、管理后台
init_portal(app)


# 保留原有端点名称，兼容首页已有链接
@app.get("/chapters-entry")
def chapters():
    return redirect(url_for("learning.chapters"))


@app.get("/slides-entry")
def slides():
    return redirect(url_for("learning.slides"))


@app.get("/quiz")
def quiz():
    return render_template("quiz.html")


if __name__ == "__main__":
    app.run(port=5000, debug=True)
