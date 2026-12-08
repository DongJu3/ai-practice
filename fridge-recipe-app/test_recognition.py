"""recognition.py 오프라인 테스트 (Streamlit·네트워크 불필요).

    python -m unittest test_recognition -v
"""

import logging
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ai_client  # noqa: E402
import recognition as rec  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


class FakeRecognize:
    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def __call__(self, image_bytes, mime_type):
        self.calls += 1
        out = self.outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


def fresh_state(photo_id="p1"):
    state = {}
    rec.init_state(state)
    rec.sync_photo(state, photo_id)
    return state


class UploadCheck(unittest.TestCase):
    def test_accepts_png_and_jpeg_by_signature(self):
        self.assertEqual(rec.check_upload("a.png", PNG), ("image/png", None))
        self.assertEqual(rec.check_upload("a.JPG", JPG), ("image/jpeg", None))
        self.assertEqual(rec.check_upload("a.jpeg", JPG), ("image/jpeg", None))
        # 확장자와 실제 형식이 달라도 실제 형식(시그니처) 기준으로 보낸다
        self.assertEqual(rec.check_upload("a.png", JPG), ("image/jpeg", None))

    def test_rejects_bad_files(self):
        for name, data in [("a.gif", b"GIF89a" + b"\x00" * 10), ("a.txt", PNG), ("noext", PNG),
                           ("a.png", b"not an image"), ("a.png", b""), ("", PNG)]:
            with self.subTest(name=name):
                self.assertEqual(rec.check_upload(name, data), (None, rec.MSG_BAD_FILE))

    def test_size_limit_5mb(self):
        ok = PNG + b"\x00" * (rec.MAX_UPLOAD_BYTES - len(PNG))
        self.assertEqual(rec.check_upload("a.png", ok)[1], None)
        self.assertEqual(rec.check_upload("a.png", ok + b"\x00")[1], rec.MSG_BAD_FILE)

    def test_fingerprint_stable_and_distinct(self):
        self.assertEqual(rec.fingerprint(PNG), rec.fingerprint(bytes(PNG)))
        self.assertNotEqual(rec.fingerprint(PNG), rec.fingerprint(JPG))

    def test_upload_check_cached_per_file_id(self):
        state, hashed = {}, []
        orig = rec.fingerprint
        rec.fingerprint = lambda data: hashed.append(data) or orig(data)
        try:
            first = rec.check_upload_cached(state, "f1", "a.png", PNG)
            for _ in range(3):  # 같은 업로드로 화면을 다시 그려도 sha256 을 다시 계산하지 않음
                self.assertEqual(rec.check_upload_cached(state, "f1", "a.png", PNG), first)
            self.assertEqual(first, (orig(PNG), "image/png", None))
            self.assertEqual(len(hashed), 1)
            second = rec.check_upload_cached(state, "f2", "b.jpg", JPG)  # 새 업로드 → 새로 계산
            self.assertEqual(second, (orig(JPG), "image/jpeg", None))
            self.assertEqual(len(hashed), 2)
            self.assertEqual(rec.check_upload_cached(state, "f3", "x.png", b"not image"),
                             (None, None, rec.MSG_BAD_FILE))
            rec.check_upload_cached(state, None, "a.png", PNG)  # file_id 가 없으면 매번 계산
            rec.check_upload_cached(state, None, "a.png", PNG)
            self.assertEqual(len(hashed), 4)
        finally:
            rec.fingerprint = orig


class NoRepeatCalls(unittest.TestCase):
    def test_no_call_without_button(self):
        state, fake = fresh_state(), FakeRecognize(["달걀"])
        for _ in range(3):  # 화면을 여러 번 다시 그림
            self.assertIsNone(rec.run_pending(state, PNG, "image/png", fake))
        self.assertEqual(fake.calls, 0)

    def test_one_call_then_cached_across_reruns(self):
        state, fake = fresh_state(), FakeRecognize(["달걀", "양파"])
        rec.request_recognition(state, "p1")
        self.assertTrue(rec.button_disabled(state, "p1"))  # 인식 중 버튼 비활성
        result = rec.run_pending(state, PNG, "image/png", fake)
        self.assertEqual(result["ingredients"], ["달걀", "양파"])
        for _ in range(5):  # 다시 그리기 + 버튼 콜백이 또 와도
            rec.sync_photo(state, "p1")
            rec.request_recognition(state, "p1")
            self.assertIsNone(rec.run_pending(state, PNG, "image/png", fake))
        self.assertEqual(fake.calls, 1)
        self.assertTrue(rec.button_disabled(state, "p1"))
        self.assertEqual(state["calls"], 1)

    def test_new_photo_resets_result(self):
        state, fake = fresh_state(), FakeRecognize(["달걀"], ["두부"])
        rec.request_recognition(state, "p1")
        rec.run_pending(state, PNG, "image/png", fake)
        rec.sync_photo(state, "p2")
        self.assertIsNone(rec.result_for(state, "p2"))
        self.assertEqual(state["results"], {})
        self.assertFalse(rec.button_disabled(state, "p2"))
        rec.request_recognition(state, "p2")
        self.assertEqual(rec.run_pending(state, JPG, "image/jpeg", fake)["ingredients"], ["두부"])
        self.assertEqual(fake.calls, 2)

    def test_removed_photo_clears_everything(self):
        state = fresh_state()
        rec.request_recognition(state, "p1")
        rec.sync_photo(state, None)
        self.assertFalse(rec.needs_call(state))
        self.assertTrue(rec.button_disabled(state, None))

    def test_stale_request_for_old_photo_is_ignored(self):
        state, fake = fresh_state("p2"), FakeRecognize(["x"])
        rec.request_recognition(state, "p1")  # 이전 사진의 버튼 콜백
        self.assertIsNone(rec.run_pending(state, PNG, "image/png", fake))
        self.assertEqual(fake.calls, 0)


class Outcomes(unittest.TestCase):
    def test_empty_result_message(self):
        state, fake = fresh_state(), FakeRecognize([])
        rec.request_recognition(state, "p1")
        result = rec.run_pending(state, PNG, "image/png", fake)
        self.assertEqual(result, {"ingredients": [], "message": rec.MSG_EMPTY})

    def test_busy_error_shows_message_and_allows_retry(self):
        state = fresh_state()
        fake = FakeRecognize(ai_client.AIBusyError("HTTP 429"), ["김치"])
        rec.request_recognition(state, "p1")
        err = rec.run_pending(state, PNG, "image/png", fake)
        self.assertEqual(err["message"], "지금 AI가 바빠요. 잠시 후 다시 시도해 주세요.")
        self.assertNotIn("p1", state["results"])          # 실패는 고정하지 않음
        self.assertFalse(rec.button_disabled(state, "p1"))  # 다시 시도 가능
        rec.request_recognition(state, "p1")
        self.assertIsNone(state["error"])                 # 다시 누르면 안내 지움
        self.assertEqual(rec.run_pending(state, PNG, "image/png", fake)["ingredients"], ["김치"])
        self.assertEqual(fake.calls, 2)

    def test_each_ai_error_maps_to_its_user_message(self):
        for exc in (ai_client.AIBusyError("x"), ai_client.AIConfigError("x"), ai_client.AIRequestError("x")):
            with self.subTest(exc=type(exc).__name__):
                state = fresh_state()
                rec.request_recognition(state, "p1")
                err = rec.run_pending(state, PNG, "image/png", FakeRecognize(exc))
                self.assertEqual(err["message"], exc.user_message)

    def test_unexpected_error_is_friendly_and_log_has_no_detail(self):
        state = fresh_state()
        rec.request_recognition(state, "p1")
        with self.assertLogs("fridge.app", level="ERROR") as cm:
            err = rec.run_pending(state, PNG, "image/png", FakeRecognize(ValueError("SECRET-RAW-DETAIL")))
        self.assertEqual(err["message"], rec.MSG_UNKNOWN)
        self.assertNotIn("SECRET-RAW-DETAIL", "\n".join(cm.output))
        self.assertIn("ValueError", "\n".join(cm.output))
        self.assertIsNone(state["pending"])

    def test_escape_markdown(self):
        self.assertEqual(rec.escape_md("*굵게* [링크](x)"), "\\*굵게\\* \\[링크\\]\\(x\\)")
        self.assertEqual(rec.escape_md("달걀"), "달걀")
        self.assertEqual(rec.summary_text(["a", "b"]), "재료 2개를 찾았어요")


class IngredientList(unittest.TestCase):
    """단계 A: 사진 결과와 직접 입력이 같은 목록 형식으로 넘어간다."""

    def test_parse_comma_text(self):
        self.assertEqual(rec.parse_ingredients_text(" 달걀,양파 ,, 김치 ,달걀"), (["달걀", "양파", "김치"], None))
        self.assertEqual(rec.parse_ingredients_text("두부，대파、버섯\n우유"), (["두부", "대파", "버섯", "우유"], None))

    def test_parse_rejects_empty_and_limits(self):
        self.assertEqual(rec.parse_ingredients_text(""), (None, rec.MSG_NO_ITEMS))
        self.assertEqual(rec.parse_ingredients_text(" , ,"), (None, rec.MSG_NO_ITEMS))
        self.assertEqual(rec.parse_ingredients_text("가" * 21), (None, rec.MSG_ITEM_LIMIT))
        many = ", ".join(f"재료{i}" for i in range(21))
        self.assertEqual(rec.parse_ingredients_text(many), (None, rec.MSG_ITEM_LIMIT))
        ok = ", ".join(f"재료{i}" for i in range(20))
        self.assertEqual(len(rec.parse_ingredients_text(ok)[0]), 20)

    def test_photo_result_becomes_handoff_list(self):
        state, fake = fresh_state(), FakeRecognize([" 달걀 ", "양파", "달걀", ""])
        rec.request_recognition(state, "p1")
        rec.run_pending(state, PNG, "image/png", fake)
        self.assertEqual(state["ingredients"], ["달걀", "양파"])
        self.assertEqual(state["ingredients_source"], "photo")

    def test_manual_list_has_same_format(self):
        state = fresh_state()
        items, _ = rec.parse_ingredients_text("달걀, 양파")
        rec.set_ingredients(state, items, "manual")
        self.assertEqual(state["ingredients"], ["달걀", "양파"])
        self.assertTrue(all(isinstance(x, str) for x in state["ingredients"]))

    def test_new_photo_clears_photo_list_but_keeps_manual(self):
        state, fake = fresh_state(), FakeRecognize(["달걀"])
        rec.request_recognition(state, "p1")
        rec.run_pending(state, PNG, "image/png", fake)
        rec.sync_photo(state, "p2")
        self.assertEqual(state["ingredients"], [])
        rec.set_ingredients(state, ["김치"], "manual")
        rec.sync_photo(state, "p3")
        self.assertEqual(state["ingredients"], ["김치"])

    def test_failed_or_empty_shows_fallback(self):
        state = fresh_state()
        self.assertFalse(rec.recognition_failed(state, "p1"))
        rec.request_recognition(state, "p1")
        rec.run_pending(state, PNG, "image/png", FakeRecognize(ai_client.AIBusyError("x")))
        self.assertTrue(rec.recognition_failed(state, "p1"))
        self.assertEqual(state["ingredients"], [])  # 실패는 목록으로 굳히지 않음
        state2 = fresh_state()
        rec.request_recognition(state2, "p1")
        rec.run_pending(state2, PNG, "image/png", FakeRecognize([]))
        self.assertTrue(rec.recognition_failed(state2, "p1"))


class ReusesAiClient(unittest.TestCase):
    def test_no_new_ai_call_code(self):
        """recognition.py·app.py 에 HTTP/API 호출 코드가 없고 recognize_ingredients 만 쓴다."""
        here = os.path.dirname(os.path.abspath(__file__))
        for name in ("recognition.py", "recipe_flow.py", "app.py"):
            with open(os.path.join(here, name), encoding="utf-8") as f:
                src = f.read()
            with self.subTest(file=name):
                for banned in ("urllib", "requests", "httpx", "openrouter.ai", "urlopen", "_chat(", "_post_once"):
                    self.assertNotIn(banned, src)
        with open(os.path.join(here, "app.py"), encoding="utf-8") as f:
            app_src = f.read()
        self.assertIn("ai_client.recognize_ingredients", app_src)
        self.assertIn("ai_client.generate_recipe", app_src)


if __name__ == "__main__":
    logging.basicConfig(level=logging.CRITICAL)
    unittest.main(verbosity=2)
