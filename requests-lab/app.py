import psycopg
from flask import Flask, jsonify, render_template, request
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from werkzeug.exceptions import HTTPException

from vault_client import database_config
from messaging import make_event


WORK_TYPES = {"plumbing": "Сантехника", "electrical": "Электрика"}
DISTRICTS = {"central": "Центральный", "north": "Северный", "south": "Южный"}
STATUSES = {"created": "Создана", "in_progress": "В работе",
            "completed": "Выполнена", "confirmed": "Подтверждена"}
PREVIOUS_STATUS = {"in_progress": "created", "completed": "in_progress", "confirmed": "completed"}


def validate_request(data):
    if not isinstance(data, dict) or set(data) != {"title", "work_type", "district"}:
        raise ValueError("Передай название, вид работ и район")
    title = data["title"]
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120:
        raise ValueError("Название должно содержать от 1 до 120 символов")
    if not isinstance(data["work_type"], str) or data["work_type"] not in WORK_TYPES:
        raise ValueError("Выбери вид работ из списка")
    if not isinstance(data["district"], str) or data["district"] not in DISTRICTS:
        raise ValueError("Выбери район из списка")
    return title.strip(), data["work_type"], data["district"]


def create_app(db_config=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    connection_settings = database_config() if db_config is None else db_config

    def connect():
        return psycopg.connect(**connection_settings, row_factory=dict_row, connect_timeout=5)

    @app.get("/")
    def index():
        return render_template("index.html", work_types=WORK_TYPES, districts=DISTRICTS,
                               statuses=STATUSES)

    @app.get("/health")
    def health():
        with connect() as db:
            db.execute("SELECT 1 FROM work_requests LIMIT 1")
        return {"status": "ok"}

    @app.get("/api/requests")
    def list_requests():
        with connect() as db:
            rows = db.execute("SELECT * FROM work_requests ORDER BY id DESC").fetchall()
        return jsonify(rows)

    @app.post("/api/requests")
    def add_request():
        title, work_type, district = validate_request(request.get_json())
        with connect() as db:
            row = db.execute(
                "INSERT INTO work_requests (title, work_type, district) VALUES (%s, %s, %s) RETURNING *",
                (title, work_type, district),
            ).fetchone()
            event = make_event(row)
            db.execute("INSERT INTO request_outbox (event_id, payload) VALUES (%s, %s)",
                       (event["event_id"], Jsonb(event)))
        return jsonify(row), 201

    @app.patch("/api/requests/<int:request_id>/status")
    def change_status(request_id):
        data = request.get_json()
        if (not isinstance(data, dict) or set(data) != {"status"}
                or not isinstance(data["status"], str) or data["status"] not in PREVIOUS_STATUS):
            raise ValueError("Укажи следующий статус заявки")
        with connect() as db:
            row = db.execute(
                "UPDATE work_requests SET status = %s WHERE id = %s AND status = %s RETURNING *",
                (data["status"], request_id, PREVIOUS_STATUS[data["status"]]),
            ).fetchone()
            if row is None:
                exists = db.execute("SELECT id FROM work_requests WHERE id = %s", (request_id,)).fetchone()
                return {"error": "Нельзя пропускать этапы" if exists else "Заявка не найдена"}, 409 if exists else 404
        return jsonify(row)

    @app.errorhandler(ValueError)
    def invalid_data(error):
        return {"error": str(error)}, 400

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
