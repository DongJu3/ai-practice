"""냉장고 사진 → 재료 인식용 OpenRouter 호출 모듈.

규칙
- 모델 이름은 코드에 쓰지 않는다. 같은 폴더 .env 의 IMAGE_MODEL 로만 읽는다.
- 429(요청 한도)나 일시적 오류(408/5xx/시간 초과/네트워크)는 20초 뒤 **한 번만** 다시 시도한다.
  그래도 실패하면 AIBusyError 를 내고, 사용자에게는 BUSY_MESSAGE 를 보여 준다.
- 로그에는 요청 본문, 응답 원문, API 키를 남기지 않는다.
  남기는 것: 시도 번호, HTTP 상태 코드, 걸린 시간, 오류 종류 이름 정도.
- 예외 메시지에도 응답 원문을 넣지 않는다 (호출하는 쪽에서 예외를 로그로 남겨도 안전하도록).

사용 예
    from ai_client import recognize_ingredients, AIError
    try:
        ingredients = recognize_ingredients(image_bytes, "image/jpeg")
    except AIError as e:
        show_to_user(e.user_message)
"""

import base64
import json
import logging
import os
import socket
import time
import urllib.error
import urllib.request

API_URL = "https://openrouter.ai/api/v1/chat/completions"
ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")

RETRY_DELAY_SECONDS = 20
RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}
REQUEST_TIMEOUT_SECONDS = 60
IMAGE_MAX_TOKENS = 600  # 추론 모델이어도 답이 잘리지 않도록 넉넉히

BUSY_MESSAGE = "지금 AI가 바빠요. 잠시 후 다시 시도해 주세요."
CONFIG_MESSAGE = "AI 설정이 아직 준비되지 않았어요. 관리자에게 알려 주세요."
FAILED_MESSAGE = "사진에서 재료를 알아보지 못했어요. 다른 사진으로 다시 시도해 주세요."

log = logging.getLogger("fridge.ai")

# 테스트에서 바꿔 끼울 수 있도록 모듈 변수로 둔다
_sleep = time.sleep
_urlopen = urllib.request.urlopen


class AIError(Exception):
    """사용자에게 보여 줄 문장(user_message)을 가진 오류의 공통 부모."""

    user_message = FAILED_MESSAGE

    def __init__(self, detail=""):
        # detail 에는 응답 원문이나 키를 넣지 않는다 (상태 코드·오류 종류만)
        super().__init__(detail or self.user_message)


class AIBusyError(AIError):
    """429/일시적 오류가 재시도 후에도 계속될 때."""

    user_message = BUSY_MESSAGE


class AIConfigError(AIError):
    """.env 의 키나 모델 이름이 비어 있을 때."""

    user_message = CONFIG_MESSAGE


class AIRequestError(AIError):
    """재시도해도 소용없는 오류 (400/401/403 등) 또는 빈 응답."""

    user_message = FAILED_MESSAGE


# ---------- 설정 ----------

def _load_env(path=None):
    path = path or ENV_PATH
    env = {}
    if os.path.isfile(path):
        with open(path, encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def missing_config(names=("OPENROUTER_API_KEY", "IMAGE_MODEL")):
    """비어 있는 설정 이름 목록 (값은 돌려주지 않는다). API 를 호출하지 않는다."""
    env = _load_env()
    return [n for n in names if not env.get(n)]


def _config(path=None):
    env = _load_env(path)
    key, model = env.get("OPENROUTER_API_KEY"), env.get("IMAGE_MODEL")
    if not key or not model:
        missing = [n for n, v in (("OPENROUTER_API_KEY", key), ("IMAGE_MODEL", model)) if not v]
        log.error("AI 설정 누락: %s", ", ".join(missing))  # 이름만 남기고 값은 남기지 않음
        raise AIConfigError("missing: " + ", ".join(missing))
    return key, model


# ---------- 호출 ----------

class _Retryable(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _post_once(key, payload):
    """한 번 호출. 성공하면 응답 JSON, 다시 시도할 만한 오류면 _Retryable, 아니면 AIRequestError."""
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "X-Title": "fridge-recipe-app",
    })
    try:
        with _urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            status = resp.status
            raw = resp.read()
    except urllib.error.HTTPError as e:
        e.close()  # 본문은 읽지 않고 버린다 (로그·예외에 원문이 섞이지 않도록)
        if e.code in RETRYABLE_STATUS:
            raise _Retryable(f"HTTP {e.code}")
        raise AIRequestError(f"HTTP {e.code}")
    except (socket.timeout, TimeoutError):
        raise _Retryable("timeout")
    except urllib.error.URLError as e:
        raise _Retryable(f"network:{type(e.reason).__name__}")

    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise _Retryable(f"HTTP {status} bad-json")

    # OpenRouter 는 200 이어도 본문에 error 를 담아 보낼 수 있다
    err = data.get("error") if isinstance(data, dict) else None
    if isinstance(err, dict):
        code = err.get("code")
        if code in RETRYABLE_STATUS:
            raise _Retryable(f"body-error {code}")
        raise AIRequestError(f"body-error {code}")
    return data


def _chat(payload):
    key, model = _config()
    payload = dict(payload, model=model)
    for attempt in (1, 2):
        start = time.time()
        try:
            data = _post_once(key, payload)
            log.info("AI 호출 성공: 시도 %d, %.1fs", attempt, time.time() - start)
            return data
        except _Retryable as e:
            log.warning("AI 일시적 오류: 시도 %d, %s, %.1fs", attempt, e.reason, time.time() - start)
            if attempt == 2:
                raise AIBusyError(e.reason)
            log.info("%d초 뒤 한 번 다시 시도", RETRY_DELAY_SECONDS)
            _sleep(RETRY_DELAY_SECONDS)
        except AIRequestError as e:
            log.error("AI 요청 실패(재시도 안 함): 시도 %d, %s", attempt, e)
            raise


# ---------- 앱에서 쓰는 함수 ----------

PROMPT = (
    "이 사진은 냉장고 안 또는 식재료 사진입니다. 보이는 식재료 이름만 한국어로, "
    "쉼표로 구분해 나열해 주세요. 확실하지 않은 것은 빼고, 설명은 쓰지 마세요. "
    "식재료가 보이지 않으면 '없음'이라고만 답하세요."
)


def recognize_ingredients(image_bytes, mime_type="image/jpeg"):
    """사진에서 식재료 이름 목록을 얻는다. 실패하면 AIError(user_message 포함)를 낸다."""
    if not image_bytes:
        raise AIRequestError("empty image")
    data_url = f"data:{mime_type};base64,{base64.b64encode(image_bytes).decode('ascii')}"
    data = _chat({
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": PROMPT},
            {"type": "image_url", "image_url": {"url": data_url}},
        ]}],
        "max_tokens": IMAGE_MAX_TOKENS,
    })
    try:
        text = (data["choices"][0]["message"].get("content") or "").strip()
    except (KeyError, IndexError, TypeError, AttributeError):
        text = ""
    if not text:
        log.error("AI 응답이 비어 있음")
        raise AIRequestError("empty content")
    if text in ("없음", "없음."):
        return []
    items = [s.strip(" .·-\n") for s in text.replace("\n", ",").replace("、", ",").split(",")]
    return [s for s in dict.fromkeys(items) if s]  # 빈 값 제거, 순서 유지 중복 제거
