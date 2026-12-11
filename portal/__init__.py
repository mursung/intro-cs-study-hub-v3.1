"""portal 包：站点内容（交流区、公告、考试节点）与页面聚合。

使用方式：
    from portal import init_app
    init_app(app)

蓝图以顶层名字注册（site / auth / community / admin），
这样模板里可以直接写 url_for('site.home')。
"""
from __future__ import annotations

from . import stats
from .admin import admin
from .auth import auth, current_user, is_admin
from .community import community
from .db import close_db, ensure_ready
from .site import NAV, site

BLUEPRINTS = (site, auth, community, admin)


def init_app(app) -> None:
    for blueprint in BLUEPRINTS:
        app.register_blueprint(blueprint)

    app.teardown_appcontext(close_db)

    @app.context_processor
    def _inject():
        return {"current_user": current_user(), "is_admin": is_admin(), "NAV": NAV}

    @app.before_request
    def _ensure():
        ensure_ready()

    @app.errorhandler(404)
    def _not_found(error):
        from flask import render_template, request
        if request.path.startswith("/quiz/api/"):
            from flask import jsonify
            return jsonify({"error": {"message": "接口不存在。"}}), 404
        return render_template("404.html"), 404

    @app.errorhandler(500)
    def _server_error(error):
        from flask import render_template
        return render_template("500.html"), 500


__all__ = ["init_app", "stats", "NAV"]
