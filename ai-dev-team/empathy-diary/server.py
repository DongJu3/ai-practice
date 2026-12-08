"""AI 공감 다이어리 - 로컬 Flask 서버.

실행: python server.py  ->  http://127.0.0.1:5000
- 127.0.0.1 에만 바인딩, debug=False
- 일기 원문·키·모델 이름·외부 오류 원문은 응답/로그에 남기지 않는다.
"""

import logging
import os

from flask import Flask, jsonify, request, send_from_directory

import ai

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INDEX_FILE = "index.html"

MAX_TEXT_LENGTH = 500
MAX_BODY_BYTES = 16 * 1024  # 16KB

MSG_EMPTY = "오늘 있었던 일을 한 줄 적어 주세요."
MSG_TOO_LONG = "500자 이하로 적어 주세요."
MSG_UNEXPECTED = "잠시 문제가 생겼어요. 다시 시도해 주세요."
MSG_NOT_FOUND = "찾을 수 없는 주소예요."
MSG_METHOD = "허용되지 않은 요청이에요."
MSG_INDEX_MISSING = "화면 파일(index.html)이 아직 준비되지 않았어요."

# 예외 종류 -> HTTP 상태 코드
ERROR_STATUS = (
    (ai.AIBusyError, 503),
    (ai.AIConfigError, 500),
    (ai.AIFormatError, 502),
    (ai.AIRequestError, 502),
)

logger = logging.getLogger("empathy_diary")


class InputError(ValueError):
    """입력 검증 실패. message 는 화면에 그대로 보여도 안전한 문구."""

    def __init__(self, message):
        super().__init__(message)
        self.message = message


# ---------------------------------------------------------------------------
# 프레임워크와 분리된 핵심 로직(단위 테스트용)
# ---------------------------------------------------------------------------
def validate_text(payload):
    """요청 JSON(payload)에서 text 를 꺼내 검증하고 앞뒤 공백을 제거해 돌려준다.

    실패하면 InputError(사용자 안내 문구).
    """
    if not isinstance(payload, dict):
        raise InputError(MSG_EMPTY)
    text = payload.get("text")
    if not isinstance(text, str):
        raise InputError(MSG_EMPTY)
    text = text.strip()
    if not text:
        raise InputError(MSG_EMPTY)
    if len(text) > MAX_TEXT_LENGTH:
        raise InputError(MSG_TOO_LONG)
    return text


def status_for_error(exc):
    """ai 예외를 (상태 코드, 안전한 문구) 로 바꾼다."""
    for cls, status in ERROR_STATUS:
        if isinstance(exc, cls):
            return status, exc.user_message
    if isinstance(exc, ai.AIError):
        return 500, exc.user_message
    return 500, MSG_UNEXPECTED


def is_valid_result(result):
    """analyze() 결과가 계약 형식인지 검사한다."""
    if not isinstance(result, dict):
        return False
    emotion = result.get("emotion")
    message = result.get("message")
    return (
        isinstance(emotion, str)
        and isinstance(message, str)
        and 1 <= len(emotion) <= 10
        and 1 <= len(message) <= 400
    )


# ---------------------------------------------------------------------------
# Flask 앱
# ---------------------------------------------------------------------------
def _error(message, status):
    return jsonify({"error": message}), status


def create_app():
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = MAX_BODY_BYTES
    app.config["JSON_AS_ASCII"] = False
    app.json.ensure_ascii = False

    @app.after_request
    def add_security_headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/")
    def index():
        if not os.path.isfile(os.path.join(BASE_DIR, INDEX_FILE)):
            return (
                MSG_INDEX_MISSING,
                404,
                {"Content-Type": "text/plain; charset=utf-8"},
            )
        return send_from_directory(BASE_DIR, INDEX_FILE, max_age=0)

    @app.post("/api/analyze")
    def analyze_route():
        payload = request.get_json(silent=True)
        try:
            text = validate_text(payload)
        except InputError as exc:
            return _error(exc.message, 400)

        try:
            result = ai.analyze(text)
        except Exception as exc:  # noqa: BLE001 - 모든 예외를 안전한 문구로 변환
            status, message = status_for_error(exc)
            # 예외 종류 이름만 남긴다(원문·일기·키·모델 이름 없음).
            logger.warning(
                "analyze failed status=%s kind=%s", status, type(exc).__name__
            )
            return _error(message, status)

        if not is_valid_result(result):
            logger.warning("analyze failed status=502 kind=bad_result")
            return _error(ai.AIFormatError.user_message, 502)

        return jsonify({"emotion": result["emotion"], "message": result["message"]})

    @app.errorhandler(400)
    def bad_request(_exc):
        return _error(MSG_EMPTY, 400)

    @app.errorhandler(404)
    def not_found(_exc):
        return _error(MSG_NOT_FOUND, 404)

    @app.errorhandler(405)
    def method_not_allowed(_exc):
        return _error(MSG_METHOD, 405)

    @app.errorhandler(413)
    def too_large(_exc):
        return _error(MSG_TOO_LONG, 413)

    @app.errorhandler(500)
    def internal_error(_exc):
        return _error(MSG_UNEXPECTED, 500)

    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    create_app().run(host="127.0.0.1", port=5000, debug=False)
