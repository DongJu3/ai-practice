"""Step 1 화면 로직: 사진 검사 → (버튼을 눌렀을 때만) 재료 인식 → 결과 보관.

Streamlit 없이 테스트할 수 있도록 화면(app.py)과 분리했다.
state 는 st.session_state 또는 일반 dict 를 받는다.

- 재료 인식은 ai_client.recognize_ingredients() 만 쓴다 (새 AI 호출 코드 없음).
- 같은 사진의 결과는 사진 지문(sha256)으로 보관해, 화면을 다시 그려도 API 를 다시 부르지 않는다.
- 사진이 바뀌면 이전 결과를 지운다.
- 실패(AI가 바쁨 등)는 결과로 고정하지 않으므로 사용자가 다시 시도할 수 있다.
"""

import hashlib
import logging
import re

import ai_client

MAX_UPLOAD_MB = 5
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
ALLOWED_EXTENSIONS = ("jpg", "jpeg", "png")

MSG_BAD_FILE = f"JPG나 PNG 사진({MAX_UPLOAD_MB}MB 이하)만 올릴 수 있어요. 다른 사진을 골라 주세요."
MSG_EMPTY = "사진에서 재료를 찾지 못했어요. 냉장고 안이 잘 보이게 다시 찍어 주세요."
MSG_UNKNOWN = ai_client.FAILED_MESSAGE
SPINNER_TEXT = "AI가 재료를 찾고 있어요… (최대 1~2분 걸릴 수 있어요)"

# 재료 목록 규칙 (사진 인식 결과와 직접 입력이 같은 형식으로 다음 단계에 넘어가도록 한 곳에서 정의)
MAX_ITEMS = 20
MAX_NAME_LEN = 20
MSG_NO_ITEMS = "재료를 하나 이상 적어 주세요. 예: 달걀, 양파, 김치"
MSG_ITEM_LIMIT = f"재료는 1~{MAX_ITEMS}개, 이름은 {MAX_NAME_LEN}자 이내로 적어 주세요."
SOURCE_LABEL = {"photo": "사진에서 찾은 재료", "manual": "직접 입력한 재료"}
_SPLIT = re.compile(r"[,，、;\n]+")

log = logging.getLogger("fridge.app")

# 마크다운으로 해석될 수 있는 문자 (AI 가 돌려준 재료 이름을 화면에 그대로 보여 주기 위해 이스케이프)
_MD_SPECIAL = set("\\`*_{}[]()#+-.!|>~<")


# ---------- 업로드 검사 ----------

def check_upload(filename, data):
    """(mime_type, None) 또는 (None, 안내 문구). 확장자와 파일 앞부분(시그니처)을 함께 확인한다."""
    ext = filename.rsplit(".", 1)[-1].lower() if filename and "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS or not data or len(data) > MAX_UPLOAD_BYTES:
        return None, MSG_BAD_FILE
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", None
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", None
    return None, MSG_BAD_FILE  # 확장자만 바꾼 다른 파일


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def check_upload_cached(state, file_id, filename, data):
    """check_upload + fingerprint 를 업로드 1건(file_id)마다 한 번만 한다 → (photo_id, mime_type, 안내).

    화면을 다시 그릴 때마다 큰 사진의 sha256 을 다시 계산하지 않기 위함. file_id 가 없으면 매번 계산한다.
    """
    key = (file_id, filename, len(data or b""))
    cached = state.get("upload_check")
    if file_id is not None and cached is not None and cached[0] == key:
        return cached[1]
    mime_type, error = check_upload(filename, data)
    outcome = (None if error else fingerprint(data), mime_type, error)
    if file_id is not None:
        state["upload_check"] = (key, outcome)
    return outcome


# ---------- 상태 ----------

def init_state(state):
    state.setdefault("photo_id", None)   # 지금 화면에 있는 사진의 지문
    state.setdefault("results", {})      # 지문 → 성공/빈 결과 (다시 부르지 않기 위한 보관)
    state.setdefault("pending", None)    # 버튼을 눌러 인식을 기다리는 사진 지문
    state.setdefault("error", None)      # {"photo_id", "message"} - 마지막 실패 (재시도 가능)
    state.setdefault("calls", 0)         # 이번 세션의 실제 인식 호출 수 (확인용)
    state.setdefault("ingredients", [])          # 다음 단계로 넘길 재료 목록 (형식: 문자열 리스트)
    state.setdefault("ingredients_source", None) # "photo" | "manual"
    state.setdefault("ingredients_version", 0)   # 목록이 바뀔 때마다 1씩 (편집 칸 초기화용)


def sync_photo(state, photo_id):
    """사진이 바뀌었으면(또는 없어졌으면) 이전 결과·대기·오류를 지운다.
    사진에서 온 재료 목록도 함께 지운다 (직접 입력한 목록은 유지)."""
    if state["photo_id"] != photo_id:
        state["photo_id"] = photo_id
        state["results"] = {}
        state["pending"] = None
        state["error"] = None
        if state.get("ingredients_source") == "photo":
            clear_ingredients(state)


def result_for(state, photo_id):
    return state["results"].get(photo_id) if photo_id else None


def button_disabled(state, photo_id):
    """결과가 이미 있거나 인식 중이면 버튼을 막는다 (같은 사진 중복 호출 방지)."""
    return photo_id is None or photo_id in state["results"] or state["pending"] == photo_id


def request_recognition(state, photo_id):
    """[재료 찾기] 버튼 콜백. 결과가 이미 있으면 아무것도 하지 않는다."""
    if photo_id and photo_id == state["photo_id"] and photo_id not in state["results"]:
        state["pending"] = photo_id
        state["error"] = None


def needs_call(state):
    p = state["pending"]
    return bool(p) and p == state["photo_id"] and p not in state["results"]


def run_pending(state, image_bytes, mime_type, recognize):
    """대기 중인 인식이 있을 때만 recognize 를 한 번 부른다. 부르지 않았으면 None."""
    if not needs_call(state):
        return None
    photo_id = state["pending"]
    state["calls"] += 1
    try:
        items = recognize(image_bytes, mime_type)
    except ai_client.AIError as e:
        state["error"] = {"photo_id": photo_id, "message": e.user_message}
        return state["error"]
    except Exception as e:  # noqa: BLE001 - 예상 못 한 오류도 화면에는 쉬운 문장만
        log.error("재료 인식 중 예상하지 못한 오류: %s", type(e).__name__)  # 메시지 원문은 남기지 않음
        state["error"] = {"photo_id": photo_id, "message": MSG_UNKNOWN}
        return state["error"]
    finally:
        state["pending"] = None
    items = clean_items(items)
    result = {"ingredients": items, "message": None if items else MSG_EMPTY}
    state["results"][photo_id] = result
    if items:
        set_ingredients(state, items, "photo")  # 사진 결과를 다음 단계 목록으로
    return result


# ---------- 재료 목록 (사진·직접 입력 공통) ----------

def clean_items(items):
    """공백 제거, 빈 값·중복 제거(순서 유지), 너무 긴 이름 제외, 최대 개수까지."""
    out, seen = [], set()
    for raw in items:
        name = " ".join(str(raw).split())
        key = name.lower()
        if name and len(name) <= MAX_NAME_LEN and key not in seen:
            seen.add(key)
            out.append(name)
    return out[:MAX_ITEMS]


def parse_ingredients_text(text):
    """쉼표(또는 줄바꿈)로 구분한 입력 → (목록, None) 또는 (None, 안내 문구). 규칙을 어기면 잘라 내지 않고 알려 준다."""
    parts = [" ".join(p.split()) for p in _SPLIT.split(text or "")]
    parts = [p for p in parts if p]
    if not parts:
        return None, MSG_NO_ITEMS
    if any(len(p) > MAX_NAME_LEN for p in parts):
        return None, MSG_ITEM_LIMIT
    items = clean_items(parts)
    if len(items) > MAX_ITEMS or len({p.lower() for p in parts}) > MAX_ITEMS:
        return None, MSG_ITEM_LIMIT
    return items, None


def set_ingredients(state, items, source):
    state["ingredients"] = list(items)
    state["ingredients_source"] = source
    state["ingredients_version"] = state.get("ingredients_version", 0) + 1


def clear_ingredients(state):
    if state.get("ingredients"):
        state["ingredients_version"] = state.get("ingredients_version", 0) + 1
    state["ingredients"] = []
    state["ingredients_source"] = None


def recognition_failed(state, photo_id):
    """이 사진의 인식이 실패했거나 재료를 못 찾았는지 (직접 입력 칸을 바로 보여 줄 조건)."""
    err = state.get("error")
    if err and err["photo_id"] == photo_id:
        return True
    result = result_for(state, photo_id)
    return result is not None and not result["ingredients"]


# ---------- 표시용 ----------

def escape_md(text):
    return "".join("\\" + ch if ch in _MD_SPECIAL else ch for ch in str(text))


def summary_text(ingredients):
    return f"재료 {len(ingredients)}개를 찾았어요"
