from flask import Flask, render_template

app = Flask(__name__)

# 挂载刷题后端蓝图：/quiz/api/* 接口由它提供
from quiz import quiz_bp
app.register_blueprint(quiz_bp)


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/chapters")
def chapters():
    return render_template("chapters.html")


@app.get("/slides")
def slides():
    return render_template("slides.html")


@app.get("/quiz")
def quiz():
    return render_template("quiz.html")
