"""PDF 요약 AI - 로컬 Flask 서버.

실행: python server.py  ->  http://127.0.0.1:5001
- 127.0.0.1 에만 바인딩, debug=False
- 업로드 PDF 는 메모리로만 처리(디스크 저장 안 함). 캐시에는 요약 결과만 둔다.
- 키·모델 이름·외부 오류 원문·PDF 내용·파일 이름·해시 전체는 응답/로그에 남기지 않는다.
"""

import hashlib
import io
import logging
import os
import threading
from collections import OrderedDict

from flask import Flask, Request, jsonify, request, send_from_directory

import ai
import pdf_text

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INDEX_FILE = "index_pdf.html"

MODES = ("normal", "short")
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10MB (파일 자체)
MULTIPART_SLACK = 64 * 1024  # multipart 경계·헤더 여유분
MAX_CHARS = 12000  # AI 에 보낼 최대 글자 수(기본값)
CACHE_MAX = 50  # 서버 메모리 캐시 최대 개수(기본값)
SHORT_MAX_LINES = 3
PDF_SIGNATURE = b"%PDF-"

MSG_NO_FILE = "요약할 PDF 파일을 골라 주세요."
MSG_BAD_MODE = "요약 방식을 [일반 요약] 또는 [간단 요약] 중에서 골라 주세요."
MSG_NOT_PDF = "PDF 파일만 올릴 수 있어요."
MSG_EMPTY_FILE = "빈 파일이에요. 내용이 있는 PDF를 올려 주세요."
MSG_TOO_LARGE = "10MB 이하의 PDF만 올릴 수 있어요."
MSG_UNEXPECTED = "요약 중 문제가 생겼어요. 잠시 후 다시 시도해 주세요."
MSG_NOT_FOUND = "찾을 수 없는 주소예요."
MSG_METHOD = "허용되지 않은 요청이에요."
MSG_INDEX_MISSING = "화면 파일(index_pdf.html)이 아직 준비되지 않았어요."

# 예외 종류 -> HTTP 상태 코드
ERROR_STATUS = (
    (pdf_text.PdfTextError, 422),
    (ai.AIBusyError, 503),
    (ai.AIConfigError, 500),
    (ai.AIFormatError, 502),
    (ai.AIRequestError, 502),
)

logger = logging.getLogger("pdf_summary")


class InputError(ValueError):
    """입력 검증 실패. message 는 화면에 그대로 보여도 안전한 문구."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


class InMemoryRequest(Request):
    """업로드 파일을 항상 메모리(BytesIO)로 받는다.

    Werkzeug 기본값은 500KB 넘는 파일을 임시 파일(디스크)로 내보내므로 바꾼다.
    크기 상한은 MAX_CONTENT_LENGTH 가 먼저 막는다.
    """

    def _get_file_stream(
        self, total_content_length, content_type, filename=None, content_length=None
    ):
        return io.BytesIO()


# ---------------------------------------------------------------------------
# 서버 메모리 LRU 캐시 (요약 결과만 저장)
# ---------------------------------------------------------------------------
class ResultCache:
    """키 = sha256(파일 바이트) + ":" + mode. 스레드 안전 LRU."""

    def __init__(self, max_items=CACHE_MAX):
        self.max_items = max_items
        self._items = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def make_key(data, mode):
        return hashlib.sha256(data).hexdigest() + ":" + mode

    def get(self, key):
        with self._lock:
            value = self._items.get(key)
            if value is None:
                return None
            self._items.move_to_end(key)
            return dict(value)

    def put(self, key, value):
        with self._lock:
            self._items[key] = dict(value)
            self._items.move_to_end(key)
            while len(self._items) > self.max_items:
                self._items.popitem(last=False)

    def clear(self):
        with self._lock:
            self._items.clear()

    def __len__(self):
        with self._lock:
            return len(self._items)


# ---------------------------------------------------------------------------
# 프레임워크와 분리된 핵심 로직(단위 테스트용)
# ---------------------------------------------------------------------------
def validate_mode(mode):
    if not isinstance(mode, str) or mode.strip() not in MODES:
        raise InputError(MSG_BAD_MODE)
    return mode.strip()


def has_pdf_extension(filename):
    return isinstance(filename, str) and filename.strip().lower().endswith(".pdf")


def validate_upload(filename, data, mode):
    """파일 유무 -> 모드 -> 빈 파일 -> 크기 -> 확장자·시그니처 순서로 검증.

    filename 이 None 이면 file 필드가 없는 것. 성공하면 정리된 mode 를 돌려준다.
    """
    if filename is None or not str(filename).strip():
        raise InputError(MSG_NO_FILE)
    mode = validate_mode(mode)
    if not data:
        raise InputError(MSG_EMPTY_FILE)
    if len(data) > MAX_FILE_BYTES:
        raise InputError(MSG_TOO_LARGE, 413)
    if not has_pdf_extension(filename) or not data.startswith(PDF_SIGNATURE):
        raise InputError(MSG_NOT_PDF)
    return mode


def truncate_text(text, max_chars=MAX_CHARS):
    """(보낼 글, used_chars, total_chars, truncated)"""
    total = len(text)
    used = text[:max_chars]
    return used, len(used), total, total > max_chars


def clean_summary(summary, mode):
    """ai.summarize 결과를 한 번 더 확인한다(빈 값이면 AIFormatError).

    short 는 3줄이 넘으면 앞 3줄만 쓴다(오류 아님).
    """
    if not isinstance(summary, str) or not summary.strip():
        raise ai.AIFormatError()
    summary = summary.strip()
    if mode == "short":
        lines = [line for line in summary.splitlines() if line.strip()]
        if len(lines) > SHORT_MAX_LINES:
            summary = "\n".join(lines[:SHORT_MAX_LINES])
    return summary


def status_for_error(exc):
    """예외를 (상태 코드, 안전한 문구) 로 바꾼다."""
    if isinstance(exc, InputError):
        return exc.status, exc.message
    for cls, status in ERROR_STATUS:
        if isinstance(exc, cls):
            return status, exc.user_message
    if isinstance(exc, ai.AIError):
        return 500, exc.user_message
    return 500, MSG_UNEXPECTED


def summarize_pdf(data, mode, cache):
    """검증된 PDF 바이트와 mode 로 응답 dict 를 만든다.

    캐시 조회 -> 추출(암호/손상/스캔) -> 설정 확인 -> AI 호출 순서.
    성공한 결과만 캐시에 넣는다.
    """
    key = cache.make_key(data, mode)
    hit = cache.get(key)
    if hit is not None:
        hit["cached"] = True
        _log_result(hit)
        return hit

    text, page_count, page_limited = pdf_text.extract(data)
    used_text, used_chars, total_chars, truncated = truncate_text(text)

    # 설정 확인: 누락이면 AI 호출 없이 AIConfigError(500).
    ai.get_config()
    summary = clean_summary(ai.summarize(used_text, mode), mode)

    result = {
        "summary": summary,
        "mode": mode,
        "pages": page_count,
        "truncated": truncated,
        "used_chars": used_chars,
        "total_chars": total_chars,
        "page_limited": page_limited,
    }
    cache.put(key, result)
    result = dict(result, cached=False)
    _log_result(result)
    return result


def _log_result(result):
    # 모드·쪽수·글자 수·잘림·캐시 여부만 남긴다(내용·파일 이름·해시 없음).
    logger.info(
        "summarize mode=%s pages=%s chars=%s truncated=%s cached=%s",
        result["mode"],
        result["pages"],
        result["used_chars"],
        "true" if result["truncated"] else "false",
        "true" if result.get("cached") else "false",
    )


# ---------------------------------------------------------------------------
# Flask 앱
# ---------------------------------------------------------------------------
def _error(message, status):
    return jsonify({"error": message}), status


def create_app(cache=None):
    app = Flask(__name__, static_folder=None)
    app.request_class = InMemoryRequest
    app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_BYTES + MULTIPART_SLACK
    app.config["JSON_AS_ASCII"] = False
    app.json.ensure_ascii = False
    app.extensions["pdf_summary_cache"] = cache if cache is not None else ResultCache()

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

    @app.post("/api/summarize")
    def summarize_route():
        # request.files 접근 시 MAX_CONTENT_LENGTH 초과면 413 핸들러로 간다.
        upload = request.files.get("file")
        mode = request.form.get("mode")
        try:
            filename = upload.filename if upload is not None else None
            data = b""
            if filename:
                data = upload.stream.read(MAX_FILE_BYTES + 1)
            mode = validate_upload(filename, data, mode)
            result = summarize_pdf(data, mode, app.extensions["pdf_summary_cache"])
        except Exception as exc:  # noqa: BLE001 - 모든 예외를 안전한 문구로 변환
            status, message = status_for_error(exc)
            # 예외 종류 이름만 남긴다(원문·문서·파일 이름·키·모델 이름 없음).
            logger.warning(
                "summarize failed status=%s kind=%s", status, type(exc).__name__
            )
            return _error(message, status)
        finally:
            if upload is not None:
                upload.close()

        return jsonify(result)

    @app.errorhandler(400)
    def bad_request(_exc):
        return _error(MSG_NO_FILE, 400)

    @app.errorhandler(404)
    def not_found(_exc):
        return _error(MSG_NOT_FOUND, 404)

    @app.errorhandler(405)
    def method_not_allowed(_exc):
        return _error(MSG_METHOD, 405)

    @app.errorhandler(413)
    def too_large(_exc):
        return _error(MSG_TOO_LARGE, 413)

    @app.errorhandler(500)
    def internal_error(_exc):
        return _error(MSG_UNEXPECTED, 500)

    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    create_app().run(host="127.0.0.1", port=5001, debug=False)
