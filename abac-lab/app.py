import secrets
from datetime import timedelta

import psycopg
from flask import Flask, g, jsonify, redirect, render_template, request, session, url_for
from psycopg.rows import dict_row
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash

from policy import WORK_TYPES, DISTRICTS, STATUSES, can_access, allowed_statuses
from vault_client import database_config


def create_app(db_config=None):
    app = Flask(__name__)
    # shortcut: ключ живёт до перезапуска процесса; для нескольких серверов нужен общий постоянный ключ.
    app.secret_key = secrets.token_bytes(32)
    app.config.update(MAX_CONTENT_LENGTH=16 * 1024, SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_NAME="abac_session",
                      PERMANENT_SESSION_LIFETIME=timedelta(hours=2))
    connection_settings = database_config() if db_config is None else db_config

    def connect():
        return psycopg.connect(**connection_settings, row_factory=dict_row, connect_timeout=5)

    @app.before_request
    def check_identity_and_csrf():
        g.user = None
        g.rules = []
        if session.get("user_id") is not None:
            with connect() as db:
                g.user = db.execute(
                    "SELECT u.id, username, display_name, role, r.title AS role_label, work_type, district, attributes "
                    "FROM app_users u JOIN access_roles r ON r.code = u.role WHERE u.id = %s",
                    (session["user_id"],),
                ).fetchone()
                g.rules = db.execute("SELECT name, action, enabled, conditions FROM access_rules WHERE enabled ORDER BY id").fetchall()
            if g.user is None:
                session.clear()
        if not session.get("csrf_token"):
            session["csrf_token"] = secrets.token_hex(24)
        if request.path.startswith("/api/") and g.user is None:
            return {"error": "Сначала войди в систему"}, 401
        if request.method in ("POST", "PATCH", "PUT", "DELETE"):
            token = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
            if not token.isascii() or not secrets.compare_digest(token, session["csrf_token"]):
                return {"error": "Обнови страницу и повтори действие"}, 403

    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = None
        if request.method == "POST":
            username = request.form.get("username", "")
            password = request.form.get("password", "")
            if len(username) <= 60 and len(password) <= 200:
                with connect() as db:
                    user = db.execute("SELECT id, password_hash FROM app_users WHERE username = %s", (username,)).fetchone()
                if user and check_password_hash(user["password_hash"], password):
                    session.clear()
                    session.update(user_id=user["id"], csrf_token=secrets.token_hex(24))
                    session.permanent = True
                    return redirect(url_for("index"))
            error = "Неверный логин или пароль"
        return render_template("login.html", error=error), 401 if error else 200

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/")
    def index():
        if g.user is None:
            return redirect(url_for("login"))
        return render_template("index.html", work_types=WORK_TYPES, districts=DISTRICTS,
                               statuses=STATUSES)

    @app.get("/health")
    def health():
        with connect() as db:
            db.execute("SELECT 1 FROM app_users LIMIT 1")
        return {"status": "ok"}

    @app.get("/api/me")
    def current_user():
        return jsonify(g.user)

    @app.get("/api/requests")
    def list_requests():
        with connect() as db:
            rows = db.execute("SELECT * FROM work_requests ORDER BY id").fetchall()
        visible = []
        for row in rows:
            if can_access(g.user, row, "view", g.rules):
                row["allowed_statuses"] = allowed_statuses(g.user, row, g.rules)
                visible.append(row)
        return jsonify(visible)

    @app.get("/api/requests/<int:request_id>")
    def get_request(request_id):
        with connect() as db:
            row = db.execute("SELECT * FROM work_requests WHERE id = %s", (request_id,)).fetchone()
        if row is None:
            return {"error": "Заявка не найдена"}, 404
        if not can_access(g.user, row, "view", g.rules):
            return {"error": "Нет доступа к этой заявке"}, 403
        row["allowed_statuses"] = allowed_statuses(g.user, row, g.rules)
        return jsonify(row)

    @app.patch("/api/requests/<int:request_id>/status")
    def change_status(request_id):
        data = request.get_json()
        if (not isinstance(data, dict) or set(data) != {"status"}
                or not isinstance(data["status"], str)
                or data["status"] not in ("in_progress", "completed", "confirmed")):
            return {"error": "Укажи допустимый следующий статус"}, 400
        with connect() as db:
            # Блокировка не даёт двум запросам одновременно изменить проверенный статус.
            row = db.execute("SELECT * FROM work_requests WHERE id = %s FOR UPDATE", (request_id,)).fetchone()
            if row is None:
                return {"error": "Заявка не найдена"}, 404
            if (not can_access(g.user, row, "view", g.rules)
                    or not can_access(g.user, row, data["status"], g.rules)):
                return {"error": "Действие запрещено правилами доступа"}, 403
            result = db.execute("UPDATE work_requests SET status = %s WHERE id = %s RETURNING *",
                                (data["status"], request_id)).fetchone()
        return jsonify(result)

    @app.errorhandler(HTTPException)
    def http_error(error):
        response = error.get_response()
        response.data = app.json.dumps({"error": error.description})
        response.content_type = "application/json"
        return response

    @app.errorhandler(psycopg.Error)
    def database_error(_error):
        app.logger.error("Не удалось выполнить операцию с БД")
        return {"error": "База данных временно недоступна"}, 503

    return app
