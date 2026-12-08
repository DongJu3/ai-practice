"""OpenRouter 연동 테스트: IMAGE_MODEL 과 TEXT_MODEL 을 각각 한 번씩 호출한다.

사용법 (fridge-recipe-app 폴더 또는 저장소 루트에서):
    python fridge-recipe-app/test_api.py

- 설정은 같은 폴더의 .env 에서 읽는다 (OPENROUTER_API_KEY, IMAGE_MODEL, TEXT_MODEL).
- API 키 값은 절대 출력하지 않는다. 응답·오류 메시지에 키가 섞여 있으면 *** 로 가린다.
- ⚠️ 진단용이라 모델 이름과 오류 원문 일부를 터미널에 출력한다 (화면 캡처·로그를 공유할 때 주의).
  앱(ai_client.py)은 이런 내용을 출력하지 않는다.
- 표준 라이브러리만 사용한다 (설치 필요 없음).
- 비용을 줄이기 위해 max_tokens 를 작게 잡는다.
"""

import base64
import json
import os
import struct
import sys
import time
import urllib.error
import urllib.request
import zlib

sys.stdout.reconfigure(encoding="utf-8")

API_URL = "https://openrouter.ai/api/v1/chat/completions"
ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
REQUIRED = ["OPENROUTER_API_KEY", "IMAGE_MODEL", "TEXT_MODEL"]
TIMEOUT = 90
# 추론(reasoning) 모델은 답을 쓰기 전에 생각에 토큰을 쓰므로 너무 작으면 답이 비어 버린다 (60 → 600)
TEXT_MAX_TOKENS = 600


def load_env(path):
    """KEY=VALUE 형식만 읽는다. 값은 화면에 출력하지 않는다."""
    if not os.path.isfile(path):
        sys.exit(f"FAIL: {path} 가 없습니다. .env.example 을 복사해 값을 채우세요.")
    env = {}
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def mask(text, secret):
    return text.replace(secret, "***") if secret else text


def red_square_png(size=64):
    """외부 파일 없이 빨간 정사각형 PNG 를 만든다 (이미지 입력 테스트용)."""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"\xff\x00\x00" * size for _ in range(size))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw))
            + chunk(b"IEND", b""))


NO_RETRY = "--no-retry" in sys.argv  # 지정하면 모델마다 정확히 한 번만 호출
RETRY_WAITS = [10, 30]  # 429(요청 한도 초과) 일 때 재시도 전 대기(초). Retry-After 가 있으면 그 값을 우선


def call(key, model, messages, max_tokens):
    """429 이면 최대 len(RETRY_WAITS)번 더 시도한다 (무료 모델은 공유 한도로 자주 429)."""
    waits = [] if NO_RETRY else RETRY_WAITS
    for attempt in range(len(waits) + 1):
        result = call_once(key, model, messages, max_tokens)
        ok, status, data, _ = result
        if ok or status != 429 or attempt == len(waits):
            return result
        wait = data.get("retry_after") or RETRY_WAITS[attempt]
        print(f"  ({model}: HTTP 429 요청 한도 초과 - {wait}s 후 재시도 {attempt + 1}/{len(RETRY_WAITS)})")
        time.sleep(wait)
    return result


def call_once(key, model, messages, max_tokens):
    body = json.dumps({"model": model, "messages": messages, "max_tokens": max_tokens}).encode("utf-8")
    req = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "X-Title": "fridge-recipe-app api test",
    })
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return True, resp.status, data, time.time() - start
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:500]
        retry_after = e.headers.get("Retry-After") if e.headers else None
        err = {"error": detail}
        if retry_after and retry_after.isdigit():
            err["retry_after"] = min(int(retry_after), 60)
        return False, e.code, err, time.time() - start
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return False, None, {"error": f"{type(e).__name__}: {e}"}, time.time() - start


def report(name, model, ok, status, data, elapsed, key, check=None):
    print(f"\n[{name}] model={model}")
    if not ok:
        print(f"  결과: FAIL (HTTP {status}, {elapsed:.1f}s)")
        print("  오류: " + mask(str(data.get("error")), key))
        return False
    if "error" in data:  # 200 이지만 본문에 오류가 있는 경우
        print(f"  결과: FAIL (HTTP {status}, 응답 본문 오류)")
        print("  오류: " + mask(json.dumps(data["error"], ensure_ascii=False)[:500], key))
        return False
    choice = (data.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    text = (msg.get("content") or "").strip()
    images = msg.get("images") or []
    usage = data.get("usage") or {}
    print(f"  결과: HTTP {status}, {elapsed:.1f}s, 실제 모델={data.get('model')}, finish={choice.get('finish_reason')}")
    print(f"  토큰: 입력 {usage.get('prompt_tokens')} / 출력 {usage.get('completion_tokens')}")
    if images:
        print(f"  이미지 응답: {len(images)}개")
    print("  응답: " + mask(text[:300], key) if text else "  응답: (텍스트 없음)")
    if not text and not images:
        if choice.get("finish_reason") == "length":
            print("  참고: finish=length - 추론 모델이 max_tokens 를 생각에 모두 써서 답이 비었을 수 있음 (max_tokens 를 늘릴 것)")
        print("  판정: FAIL (응답 내용이 비어 있음)")
        return False
    if check:
        ok_check, why = check(text)
        print(f"  내용 확인: {'OK' if ok_check else '주의'} - {why}")
    print("  판정: PASS")
    return True


def main():
    env = load_env(ENV_PATH)
    print(f".env: {ENV_PATH}")
    missing = [k for k in REQUIRED if not env.get(k)]
    for k in REQUIRED:
        print(f"  {k}: {'설정됨' if env.get(k) else '비어 있음'}")
    if missing:
        sys.exit(f"FAIL: 비어 있는 항목 {missing} - .env 를 채운 뒤 다시 실행하세요.")
    key = env["OPENROUTER_API_KEY"]

    # --only text / --only image 로 한쪽만 테스트할 수 있다 (기본: 둘 다)
    # --no-retry 를 주면 429 가 나도 다시 시도하지 않는다 (모델마다 호출 1번)
    args = sys.argv[1:]
    only = None
    if "--only" in args:
        i = args.index("--only")
        only = args[i + 1] if i + 1 < len(args) else ""
    if only not in (None, "text", "image") or any(a not in ("--only", "--no-retry", only) for a in args):
        sys.exit("사용법: python test_api.py [--only text|image] [--no-retry]")
    if NO_RETRY:
        print("재시도 없음(--no-retry): 모델마다 한 번만 호출")

    results = {}

    # 1) TEXT_MODEL: 짧은 텍스트 응답
    if only in (None, "text"):
        ok, status, data, t = call(key, env["TEXT_MODEL"], [
            {"role": "user", "content": "달걀과 양파로 만들 수 있는 요리 이름 하나만 한국어로 짧게 답해 주세요."}], TEXT_MAX_TOKENS)
        results["TEXT_MODEL"] = report("TEXT_MODEL", env["TEXT_MODEL"], ok, status, data, t, key)

    if only == "text":
        print(f"\n요약: TEXT_MODEL {'PASS' if results['TEXT_MODEL'] else 'FAIL'}")
        sys.exit(0 if results["TEXT_MODEL"] else 1)

    # 2) IMAGE_MODEL: 이미지 입력(빨간 정사각형) 인식
    png = base64.b64encode(red_square_png()).decode("ascii")
    ok, status, data, t = call(key, env["IMAGE_MODEL"], [{"role": "user", "content": [
        {"type": "text", "text": "What single color fills this image? Answer with one word."},
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{png}"}}]}], 30)

    def red_check(text):
        hit = any(w in text.lower() for w in ("red", "빨강", "빨간", "적색"))
        return hit, ("빨간색을 인식함" if hit else "빨간색이라는 답이 없음 - 이미지 입력을 지원하는 모델인지 확인")

    results["IMAGE_MODEL"] = report("IMAGE_MODEL", env["IMAGE_MODEL"], ok, status, data, t, key, red_check)

    print("\n요약: " + ", ".join(f"{k} {'PASS' if v else 'FAIL'}" for k, v in results.items()))
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
