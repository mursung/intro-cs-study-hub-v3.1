"""刷题后端蓝图。

主应用只需：
    from quiz import quiz_bp
    app.register_blueprint(quiz_bp)
即可，无需其它改动（连接关闭通过 record_once 自动注册 teardown）。
"""
from flask import Blueprint

from . import db

quiz_bp = Blueprint("quiz", __name__, url_prefix="/quiz")


@quiz_bp.record_once
def _on_load(state):
    # 蓝图注册到 app 时，把连接关闭挂到 appcontext teardown
    state.app.teardown_appcontext(db.close_db)


# 路由放在末尾导入，避免循环导入（routes 依赖 quiz_bp 已定义）
from . import routes  # noqa: E402,F401
