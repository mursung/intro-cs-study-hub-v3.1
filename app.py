from flask import Flask, render_template, redirect, url_for
from quiz import quiz_bp
from learning import learning

app = Flask(__name__)

# 刷题后端
app.register_blueprint(quiz_bp)

# 章节知识点与课件模块
app.register_blueprint(learning)


@app.get("/")
def home():
    return render_template("index.html")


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
    app.run(port=5000)