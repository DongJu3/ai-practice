"""app.py 화면 테스트 (Streamlit AppTest, 서버·네트워크·실제 키 없이 실행).

    .venv\\Scripts\\python -m unittest test_app -v

- 실제 .env 대신 임시 .env(가짜 값)를 쓴다.
- recognize_ingredients 는 호출 횟수를 세는 가짜로 바꾼다.
- 혹시라도 실제 HTTP 호출로 가면 테스트가 실패하도록 ai_client._urlopen 을 막아 둔다.
Streamlit 이 설치되어 있지 않으면 건너뛴다.
"""

import os
import struct
import sys
import tempfile
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ai_client  # noqa: E402
import recognition as rec  # noqa: E402

try:
    from streamlit.testing.v1 import AppTest
except ImportError:  # pragma: no cover
    AppTest = None


def png(color=(255, 0, 0), size=8):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + bytes(color) * size for _ in range(size))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class FakeRecognize:
    def __init__(self):
        self.outcomes, self.calls = [], 0

    def __call__(self, image_bytes, mime_type):
        self.calls += 1
        out = self.outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


def no_network(*a, **k):
    raise AssertionError("테스트 중 실제 API 호출이 시도됨")


@unittest.skipIf(AppTest is None, "streamlit 이 설치되어 있지 않음")
class AppScreen(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env_path = os.path.join(self.tmp.name, ".env")
        self.write_env("TEST-ONLY-NOT-A-REAL-KEY", "test/fake-image-model")
        self.fake = FakeRecognize()
        self.saved = (ai_client.ENV_PATH, ai_client.recognize_ingredients, ai_client._urlopen)
        ai_client.ENV_PATH = self.env_path
        ai_client.recognize_ingredients = self.fake
        ai_client._urlopen = no_network
        self.at = AppTest.from_file(os.path.join(HERE, "app.py"), default_timeout=10)

    def tearDown(self):
        ai_client.ENV_PATH, ai_client.recognize_ingredients, ai_client._urlopen = self.saved
        self.tmp.cleanup()

    def write_env(self, key, model):
        with open(self.env_path, "w", encoding="utf-8") as f:
            f.write(f"OPENROUTER_API_KEY={key}\nIMAGE_MODEL={model}\n")

    def upload(self, name="fridge.png", data=None, mime="image/png"):
        self.at.file_uploader[0].upload(name, data if data is not None else png(), mime).run()

    def texts(self, kind):
        return [e.value for e in getattr(self.at, kind)]

    def button(self):
        return self.at.button(key="recognize_btn")

    def submit(self, label="이 재료로 정하기"):
        return next(b for b in self.at.button if b.label == label)

    def manual_text(self):
        return next(t for t in self.at.text_input if t.key.startswith("manual_"))

    # ---- 시나리오 ----

    def test_config_missing_shows_notice_only(self):
        self.write_env("", "")
        self.at.run()
        self.assertIn(ai_client.CONFIG_MESSAGE, self.texts("warning"))
        self.assertEqual(len(self.at.file_uploader), 0)
        self.assertEqual(self.fake.calls, 0)

    def test_first_screen(self):
        self.at.run()
        self.assertFalse(self.at.exception)
        self.assertEqual(self.at.title[0].value, "🧊 냉장고를 부탁해")
        self.assertEqual(len(self.at.file_uploader), 1)
        self.assertEqual(len(self.at.button), 0)
        self.assertEqual(self.fake.calls, 0)

    def test_upload_shows_preview_and_enabled_button_without_calling(self):
        self.at.run()
        self.upload()
        self.assertFalse(self.at.exception)
        self.assertEqual(len(self.at.get("image")), 1)
        self.assertFalse(self.button().disabled)
        self.assertEqual(self.fake.calls, 0)

    def test_recognize_once_then_reruns_do_not_call_again(self):
        self.fake.outcomes = [["달걀", "양파", "*우유*"]]
        self.at.run()
        self.upload()
        self.button().click().run()
        self.assertFalse(self.at.exception)
        self.assertEqual(self.fake.calls, 1)
        self.assertIn("재료 3개를 찾았어요", self.texts("success"))
        listing = "\n".join(self.texts("markdown"))
        self.assertIn("1. 달걀", listing)
        self.assertIn("3. \\*우유\\*", listing)  # AI 응답의 마크다운 문자는 이스케이프
        self.assertTrue(self.button().disabled)
        for _ in range(3):  # 화면 다시 그리기
            self.at.run()
        self.assertEqual(self.fake.calls, 1)
        self.assertIn("재료 3개를 찾았어요", self.texts("success"))

    def test_busy_shows_friendly_message_and_retry_works(self):
        self.fake.outcomes = [ai_client.AIBusyError("HTTP 429"), ["김치"]]
        self.at.run()
        self.upload()
        self.button().click().run()
        self.assertIn("지금 AI가 바빠요. 잠시 후 다시 시도해 주세요.", self.texts("warning"))
        self.assertFalse(self.button().disabled)  # 다시 시도 가능
        self.at.run()
        self.assertEqual(self.fake.calls, 1)       # 다시 그려도 자동 재호출 없음
        self.button().click().run()
        self.assertEqual(self.fake.calls, 2)
        self.assertIn("재료 1개를 찾았어요", self.texts("success"))
        self.assertEqual(self.texts("warning"), [])

    def test_empty_result_message(self):
        self.fake.outcomes = [[]]
        self.at.run()
        self.upload()
        self.button().click().run()
        self.assertIn(rec.MSG_EMPTY, self.texts("info"))

    def test_new_photo_resets_result_without_calling(self):
        self.fake.outcomes = [["달걀"]]
        self.at.run()
        self.upload()
        self.button().click().run()
        self.upload("other.png", png((0, 0, 255)))
        self.assertEqual(self.texts("success"), [])
        self.assertFalse(self.button().disabled)
        self.assertEqual(self.fake.calls, 1)

    def test_fake_image_rejected(self):
        self.at.run()
        self.upload("fake.png", b"this is not an image")
        self.assertIn(rec.MSG_BAD_FILE, self.texts("warning"))
        self.assertEqual(len(self.at.button), 0)
        self.assertEqual(self.fake.calls, 0)

    def test_screen_never_shows_key_or_model(self):
        self.fake.outcomes = [ai_client.AIRequestError("HTTP 401")]
        self.at.run()
        self.upload()
        self.button().click().run()
        shown = "\n".join(str(e.value) for kind in ("warning", "info", "success", "markdown", "caption", "title")
                          for e in getattr(self.at, kind))
        self.assertNotIn("TEST-ONLY-NOT-A-REAL-KEY", shown)
        self.assertNotIn("test/fake-image-model", shown)
        self.assertNotIn("HTTP 401", shown)
        self.assertIn(ai_client.FAILED_MESSAGE, shown)


    # ---- 단계 A: 직접 입력 대체 경로 ----

    def test_manual_mode_from_start_without_photo(self):
        self.at.run()
        self.at.radio(key="input_mode").set_value("⌨️ 사진 없이 직접 입력").run()
        self.assertEqual(len(self.at.file_uploader), 0)
        self.manual_text().input("달걀, 양파 ,달걀")
        self.submit().click().run()
        self.assertFalse(self.at.exception)
        self.assertIn("🧺 직접 입력한 재료 (2개)", [h.value for h in self.at.subheader])
        listing = "\n".join(self.texts("markdown"))
        self.assertIn("1. 달걀", listing)
        self.assertIn("2. 양파", listing)
        self.assertEqual(self.fake.calls, 0)

    def test_manual_invalid_input_warns(self):
        self.at.run()
        self.at.radio(key="input_mode").set_value("⌨️ 사진 없이 직접 입력").run()
        self.manual_text().input(" , ")
        self.submit().click().run()
        self.assertIn(rec.MSG_NO_ITEMS, self.texts("warning"))
        self.assertEqual(len(self.at.subheader), 0)

    def test_fallback_input_appears_after_busy_error(self):
        self.fake.outcomes = [ai_client.AIBusyError("HTTP 429")]
        self.at.run()
        self.upload()
        self.assertFalse(any(b.label == "이 재료로 정하기" for b in self.at.button))  # 실패 전에는 없음
        self.button().click().run()
        self.manual_text().input("김치, 두부")
        self.submit().click().run()
        self.assertIn("🧺 직접 입력한 재료 (2개)", [h.value for h in self.at.subheader])
        self.assertFalse(self.button().disabled)  # 사진 인식도 다시 시도 가능
        self.assertEqual(self.fake.calls, 1)

    def test_fallback_input_appears_after_empty_result(self):
        self.fake.outcomes = [[]]
        self.at.run()
        self.upload()
        self.button().click().run()
        self.assertTrue(any(b.label == "이 재료로 정하기" for b in self.at.button))

    def test_photo_result_is_handed_off_as_list(self):
        self.fake.outcomes = [["달걀", "양파"]]
        self.at.run()
        self.upload()
        self.button().click().run()
        self.assertIn("🧺 사진에서 찾은 재료 (2개)", [h.value for h in self.at.subheader])


if __name__ == "__main__":
    unittest.main(verbosity=2)
