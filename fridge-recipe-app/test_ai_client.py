"""ai_client.py 오프라인 테스트 (네트워크·실제 키 사용 안 함).

    python -m unittest fridge-recipe-app/test_ai_client.py -v
    (또는 fridge-recipe-app 폴더에서 python -m unittest test_ai_client -v)

가짜 응답(urlopen)과 가짜 sleep 을 끼워 넣어 재시도 규칙, 사용자 안내 문구,
로그에 요청 본문·응답 원문·키가 남지 않는지, 모델 이름을 .env 에서만 읽는지 확인한다.
"""

import io
import json
import logging
import os
import re
import socket
import sys
import tempfile
import unittest
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ai_client  # noqa: E402

FAKE_KEY = "TEST-ONLY-NOT-A-REAL-KEY-0001"
FAKE_MODEL = "vendor/fake-vision-model:free"
SECRET_BODY = "RAW-RESPONSE-SECRET-TEXT"
IMAGE = b"\x89PNG-fake-image-bytes"


class FakeResp:
    def __init__(self, status, payload):
        self.status = status
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def ok_payload(text):
    return {"choices": [{"message": {"content": text}, "finish_reason": "stop"}]}


def http_error(code):
    return urllib.error.HTTPError(ai_client.API_URL, code, "err", {}, io.BytesIO(SECRET_BODY.encode()))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env_path = os.path.join(self.tmp.name, ".env")
        self.write_env(FAKE_KEY, FAKE_MODEL)
        self.orig = (ai_client.ENV_PATH, ai_client._urlopen, ai_client._sleep)
        ai_client.ENV_PATH = self.env_path
        self.sleeps, self.requests, self.script = [], [], []
        ai_client._sleep = self.sleeps.append
        ai_client._urlopen = self.fake_urlopen

    def tearDown(self):
        ai_client.ENV_PATH, ai_client._urlopen, ai_client._sleep = self.orig
        self.tmp.cleanup()

    def write_env(self, key, model):
        with open(self.env_path, "w", encoding="utf-8") as f:
            f.write(f"OPENROUTER_API_KEY={key}\nIMAGE_MODEL={model}\nTEXT_MODEL=\n")

    def fake_urlopen(self, req, timeout=None):
        self.requests.append(json.loads(req.data.decode("utf-8")))
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step

    def run_logged(self, fn):
        """함수를 실행하고 (결과 또는 예외, 로그 전체 문자열) 을 돌려준다."""
        with self.assertLogs("fridge.ai", level="DEBUG") as cm:
            logging.getLogger("fridge.ai").debug("start")
            try:
                result = fn()
            except Exception as e:  # noqa: BLE001
                result = e
        return result, "\n".join(cm.output)

    def assert_clean_log(self, logs):
        self.assertNotIn(FAKE_KEY, logs)
        self.assertNotIn(SECRET_BODY, logs)
        self.assertNotIn("base64", logs)
        self.assertNotIn(ai_client.PROMPT[:20], logs)  # 요청 본문(프롬프트) 없음


class RetryRules(Base):
    def test_success_first_try_no_sleep(self):
        self.script = [FakeResp(200, ok_payload("달걀, 양파, 우유"))]
        result, logs = self.run_logged(lambda: ai_client.recognize_ingredients(IMAGE))
        self.assertEqual(result, ["달걀", "양파", "우유"])
        self.assertEqual(self.sleeps, [])
        self.assertEqual(len(self.requests), 1)
        self.assert_clean_log(logs)

    def test_429_then_success_waits_20s_once(self):
        self.script = [http_error(429), FakeResp(200, ok_payload("두부"))]
        result, logs = self.run_logged(lambda: ai_client.recognize_ingredients(IMAGE))
        self.assertEqual(result, ["두부"])
        self.assertEqual(self.sleeps, [20])
        self.assertEqual(len(self.requests), 2)
        self.assert_clean_log(logs)

    def test_429_twice_gives_busy_message(self):
        self.script = [http_error(429), http_error(429)]
        result, logs = self.run_logged(lambda: ai_client.recognize_ingredients(IMAGE))
        self.assertIsInstance(result, ai_client.AIBusyError)
        self.assertEqual(result.user_message, "지금 AI가 바빠요. 잠시 후 다시 시도해 주세요.")
        self.assertEqual(self.sleeps, [20])
        self.assertEqual(len(self.requests), 2)  # 딱 한 번만 다시 시도
        self.assertNotIn(SECRET_BODY, str(result))
        self.assert_clean_log(logs)

    def test_temporary_errors_are_retried(self):
        for first in (http_error(500), http_error(502), http_error(503), http_error(504), http_error(408),
                      socket.timeout("timed out"), urllib.error.URLError(ConnectionResetError()),
                      FakeResp(200, {"error": {"code": 429, "message": SECRET_BODY}})):
            with self.subTest(first=repr(first)[:40]):
                self.sleeps.clear(); self.requests.clear()
                self.script = [first, FakeResp(200, ok_payload("김치"))]
                result, logs = self.run_logged(lambda: ai_client.recognize_ingredients(IMAGE))
                self.assertEqual(result, ["김치"])
                self.assertEqual(self.sleeps, [20])
                self.assert_clean_log(logs)

    def test_non_temporary_errors_not_retried(self):
        for code in (400, 401, 403, 404):
            with self.subTest(code=code):
                self.sleeps.clear(); self.requests.clear()
                self.script = [http_error(code)]
                result, logs = self.run_logged(lambda: ai_client.recognize_ingredients(IMAGE))
                self.assertIsInstance(result, ai_client.AIRequestError)
                self.assertEqual(self.sleeps, [])
                self.assertEqual(len(self.requests), 1)
                self.assert_clean_log(logs)

    def test_empty_content_is_error_with_friendly_message(self):
        self.script = [FakeResp(200, ok_payload(""))]
        result, logs = self.run_logged(lambda: ai_client.recognize_ingredients(IMAGE))
        self.assertIsInstance(result, ai_client.AIRequestError)
        self.assertTrue(result.user_message)
        self.assert_clean_log(logs)

    def test_none_answer_returns_empty_list(self):
        self.script = [FakeResp(200, ok_payload("없음"))]
        self.assertEqual(ai_client.recognize_ingredients(IMAGE), [])


class ConfigRules(Base):
    def test_model_comes_from_env(self):
        self.script = [FakeResp(200, ok_payload("파"))]
        ai_client.recognize_ingredients(IMAGE)
        self.assertEqual(self.requests[0]["model"], FAKE_MODEL)
        self.write_env(FAKE_KEY, "other/model-b")
        self.script = [FakeResp(200, ok_payload("파"))]
        ai_client.recognize_ingredients(IMAGE)
        self.assertEqual(self.requests[1]["model"], "other/model-b")

    def test_missing_config_message_without_values(self):
        self.write_env(FAKE_KEY, "")
        result, logs = self.run_logged(lambda: ai_client.recognize_ingredients(IMAGE))
        self.assertIsInstance(result, ai_client.AIConfigError)
        self.assertIn("IMAGE_MODEL", logs)
        self.assert_clean_log(logs)
        self.assertEqual(self.requests, [])  # 설정이 없으면 호출하지 않음

    def test_no_model_name_hardcoded_in_source(self):
        with open(ai_client.__file__, encoding="utf-8") as f:
            src = f.read()
        # 'vendor/model' 또는 ':free' 형태의 모델 ID 문자열이 소스에 없어야 함
        # (API 주소와 MIME 형식 'image/…', 'application/…' 은 모델 이름이 아니므로 제외)
        found = [m for m in re.findall(r"[\"']([a-z0-9_.-]+/[a-z0-9_.:-]+)[\"']", src.replace(ai_client.API_URL, ""))
                 if not m.startswith(("image/", "application/"))]
        self.assertEqual(found, [])
        self.assertNotIn(":free", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
