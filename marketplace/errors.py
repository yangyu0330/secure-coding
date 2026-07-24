"""내부 정보를 노출하지 않는 일반 HTTP 오류 응답."""

from flask import Flask, Response, jsonify
from werkzeug.exceptions import HTTPException


def register_error_handlers(app: Flask) -> None:
    """Register generic client and server error boundaries."""

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException) -> tuple[Response, int]:
        return jsonify(error="request_failed"), error.code or 500

    @app.errorhandler(500)
    def handle_internal_error(_error: HTTPException) -> tuple[Response, int]:
        return jsonify(error="internal_server_error"), 500
