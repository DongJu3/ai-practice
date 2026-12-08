"""PDF 요약 AI - PDF 글자 추출 모듈 (Flask 와 분리된 순수 함수).

extract(data: bytes) -> (text, page_count, page_limited)

보안 규칙
- 업로드 바이트는 메모리(BytesIO)로만 다룬다. 디스크에 저장하지 않는다.
- 예외의 user_message 는 화면에 그대로 보여도 안전한 고정 문구만 쓴다.
  pypdf 예외 문자열(파일 내용 일부가 섞일 수 있음)은 버린다.
- pypdf 경고 로그가 원문을 흘리지 않도록 pypdf 로거 레벨을 ERROR 로 올리고,
  상위(루트) 로거로 전파하지 않게 한다.
"""

import io
import logging
import re
import warnings

from pypdf import PdfReader

# pypdf 는 손상 PDF 를 읽을 때 객체 번호·바이트 조각이 담긴 경고를 남긴다.
_pypdf_logger = logging.getLogger("pypdf")
_pypdf_logger.setLevel(logging.CRITICAL)
_pypdf_logger.propagate = False
if not _pypdf_logger.handlers:
    _pypdf_logger.addHandler(logging.NullHandler())

MAX_PAGES = 200  # 앞 200쪽(기본값)까지만 읽는다
MIN_TEXT_CHARS = 20  # 공백 제외 글자가 이보다 적으면 스캔 PDF 로 본다

_SPACES_RE = re.compile(r"[ \t\f\v 　]+")
_BLANK_LINES_RE = re.compile(r"\n{3,}")


class PdfTextError(Exception):
    """글자 추출 실패의 부모. user_message 는 화면에 보여도 안전한 문구."""

    user_message = "PDF 파일을 읽지 못했어요. 파일이 손상되지 않았는지 확인해 주세요."

    def __init__(self, *_ignored):
        # 인자로 무엇이 들어와도(pypdf 오류 원문 등) 버리고 고정 문구만 담는다.
        super().__init__(self.user_message)


class PdfEncryptedError(PdfTextError):
    """암호가 걸린 PDF -> 422"""

    user_message = "암호가 걸린 PDF는 요약할 수 없어요. 암호를 푼 PDF를 올려 주세요."


class PdfCorruptError(PdfTextError):
    """pypdf 가 읽지 못한 손상 PDF -> 422"""

    user_message = "PDF 파일을 읽지 못했어요. 파일이 손상되지 않았는지 확인해 주세요."


class PdfNoTextError(PdfTextError):
    """글자가 거의 없는(스캔 이미지) PDF -> 422"""

    user_message = (
        "이 PDF에서 글자를 찾지 못했어요. 스캔한 이미지 PDF는 요약할 수 없어요. "
        "글자를 복사할 수 있는 PDF를 올려 주세요."
    )


def normalize_text(text):
    """연속 공백을 하나로, 줄 끝 공백 제거, 빈 줄은 최대 1줄로 정리."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_SPACES_RE.sub(" ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = _BLANK_LINES_RE.sub("\n\n", text)
    return text.strip()


def _open_reader(data):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            reader = PdfReader(io.BytesIO(data), strict=False)
    except Exception:  # noqa: BLE001 - pypdf 의 어떤 실패든 손상으로 본다
        raise PdfCorruptError() from None

    try:
        encrypted = reader.is_encrypted
    except Exception:  # noqa: BLE001
        raise PdfCorruptError() from None

    if encrypted:
        # 빈 사용자 암호(보기 제한 없음)인 PDF 는 뷰어처럼 그대로 연다.
        try:
            ok = reader.decrypt("")
        except Exception:  # noqa: BLE001 - 지원 안 되는 암호 방식 등
            raise PdfEncryptedError() from None
        if not ok:
            raise PdfEncryptedError()
    return reader


def extract(data, max_pages=MAX_PAGES, min_chars=MIN_TEXT_CHARS):
    """PDF 바이트에서 글자를 뽑아 (text, page_count, page_limited) 를 돌려준다.

    - page_count: 문서 전체 쪽수
    - page_limited: 앞 max_pages 쪽까지만 읽었으면 True
    실패 시 PdfEncryptedError / PdfCorruptError / PdfNoTextError.
    """
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise PdfCorruptError()

    reader = _open_reader(bytes(data))

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            pages = reader.pages
            page_count = len(pages)
            limit = min(page_count, max_pages)
            parts = []
            for index in range(limit):
                try:
                    parts.append(pages[index].extract_text() or "")
                except Exception:  # noqa: BLE001 - 한 쪽이 깨져도 나머지는 읽는다
                    parts.append("")
    except PdfTextError:
        raise
    except Exception:  # noqa: BLE001 - 쪽 목록 자체를 못 읽으면 손상
        raise PdfCorruptError() from None

    if page_count <= 0:
        raise PdfCorruptError()

    text = normalize_text("\n".join(parts))
    visible = len("".join(text.split()))
    if visible < min_chars:
        raise PdfNoTextError()

    return text, page_count, page_count > max_pages
