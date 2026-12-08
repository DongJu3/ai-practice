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
import accounts as acc  # noqa: E402
import recipe_flow as rf  # noqa: E402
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


class FakeGenerate:
    def __init__(self):
        self.outcomes, self.calls, self.args = [], 0, []

    def __call__(self, ingredients, cuisine, difficulty, avoid=()):
        self.calls += 1
        self.args.append((list(ingredients), cuisine, difficulty, list(avoid)))
        out = self.outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


def recipe(name="김치 달걀볶음밥", **extra):
    base = {"name": name, "minutes": 15, "steps": ["김치를 볶는다", "달걀을 완전히 익힌다"],
            "ingredients": [{"name": "달걀", "amount": "2개", "have": True},
                            {"name": "밥", "amount": "1공기", "have": False}],
            "removed": [], "avoid_found": [], "avoid_in_steps": []}
    base.update(extra)
    return base


def no_network(*a, **k):
    raise AssertionError("테스트 중 실제 API 호출이 시도됨")


@unittest.skipIf(AppTest is None, "streamlit 이 설치되어 있지 않음")
class ScreenBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env_path = os.path.join(self.tmp.name, ".env")
        self.write_env("TEST-ONLY-NOT-A-REAL-KEY", "test/fake-image-model")
        self.fake = FakeRecognize()
        self.gen = FakeGenerate()
        self.saved = (ai_client.ENV_PATH, ai_client.recognize_ingredients, ai_client.generate_recipe,
                      ai_client._urlopen)
        ai_client.ENV_PATH = self.env_path
        ai_client.clear_env_cache()  # 이전 테스트의 .env 캐시가 남지 않도록
        ai_client.recognize_ingredients = self.fake
        ai_client.generate_recipe = self.gen
        ai_client._urlopen = no_network
        self.at = AppTest.from_file(os.path.join(HERE, "app.py"), default_timeout=10)
        self.at.session_state["user"] = "demo1"  # Step 1·2 테스트는 로그인한 상태에서 시작

    def tearDown(self):
        (ai_client.ENV_PATH, ai_client.recognize_ingredients, ai_client.generate_recipe,
         ai_client._urlopen) = self.saved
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

    def make(self):
        self.at.button(key="make_recipe_btn").click().run()


@unittest.skipIf(AppTest is None, "streamlit 이 설치되어 있지 않음")
class AppScreen(ScreenBase):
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
        self.assertFalse(any(b.key == "recognize_btn" for b in self.at.button))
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
        self.assertFalse(any(b.key == "recognize_btn" for b in self.at.button))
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

    # ---- 단계 B: 재료 확인 → 옵션 → 레시피 ----

    def start_manual(self, text="달걀, 김치"):
        self.at.run()
        self.at.radio(key="input_mode").set_value("⌨️ 사진 없이 직접 입력").run()
        self.manual_text().input(text)
        self.submit().click().run()

    def chips(self):
        return next(m for m in self.at.multiselect if m.key.startswith("chips_"))

    def test_recipe_once_then_reruns_do_not_call_again(self):
        self.gen.outcomes = [recipe(name="*김치* 볶음밥")]
        self.start_manual()
        self.assertEqual(self.chips().value, ["달걀", "김치"])
        self.at.selectbox(key="cuisine").set_value("한식")
        self.at.radio(key="difficulty").set_value("보통")
        self.at.text_input(key="avoid_text").input("땅콩")
        self.make()
        self.assertFalse(self.at.exception)
        self.assertEqual(self.gen.calls, 1)
        self.assertEqual(self.gen.args[0], (["달걀", "김치"], "한식", "보통", ["땅콩"]))
        heads = [h.value for h in self.at.subheader]
        self.assertIn("🍲 \\*김치\\* 볶음밥", heads)  # AI 응답의 마크다운 문자는 이스케이프
        md = "\n".join(self.texts("markdown"))
        self.assertIn("약 **15분**", md)
        self.assertIn("- ✔ 달걀 2개", md)
        self.assertIn("- ✚ 밥 1공기 (필요)", md)
        self.assertIn("1. 김치를 볶는다", md)
        self.assertIn("ⓘ " + rf.SAFETY_NOTE, self.texts("caption"))
        self.assertTrue(self.at.button(key="make_recipe_btn").disabled)  # 같은 조건 → [다른 레시피]
        for _ in range(3):
            self.at.run()
        self.assertEqual(self.gen.calls, 1)
        self.assertEqual(self.fake.calls, 0)

    def test_edit_chips_remove_and_add(self):
        self.gen.outcomes = [recipe()]
        self.start_manual("달걀, 김치, 양파")
        self.chips().set_value(["달걀", "양파", "두부"]).run()  # 김치 삭제, 두부 추가
        self.make()
        self.assertEqual(self.gen.args[0][0], ["달걀", "양파", "두부"])

    def test_invalid_chips_warn_without_call(self):
        self.start_manual()
        for value, msg in (([], rec.MSG_NO_ITEMS), (["가" * 21], rec.MSG_ITEM_LIMIT),
                           ([f"r{i}" for i in range(21)], rec.MSG_ITEM_LIMIT)):
            with self.subTest(n=len(value)):
                self.chips().set_value(value).run()
                self.make()
                self.assertIn(msg, self.texts("warning"))
        self.assertEqual(self.gen.calls, 0)

    def test_again_button_regenerates_same_conditions(self):
        self.gen.outcomes = [recipe(), recipe(name="달걀말이")]
        self.start_manual()
        self.make()
        self.at.button(key="again_btn").click().run()
        self.assertEqual(self.gen.calls, 2)
        self.assertEqual(self.gen.args[0], self.gen.args[1])
        self.assertIn("🍲 달걀말이", [h.value for h in self.at.subheader])

    def test_busy_keeps_edits_and_allows_retry(self):
        self.gen.outcomes = [ai_client.AIBusyError("HTTP 429"), recipe()]
        self.start_manual("달걀, 김치, 양파")
        self.chips().set_value(["달걀", "양파"]).run()
        self.at.selectbox(key="cuisine").set_value("양식").run()
        self.make()
        self.assertIn(ai_client.BUSY_MESSAGE, self.texts("warning"))
        self.assertEqual(self.chips().value, ["달걀", "양파"])  # 편집한 재료 유지
        self.assertEqual(self.at.selectbox(key="cuisine").value, "양식")
        self.assertFalse(self.at.button(key="make_recipe_btn").disabled)
        self.at.run()
        self.assertEqual(self.gen.calls, 1)  # 다시 그려도 자동 재호출 없음
        self.make()
        self.assertEqual(self.gen.calls, 2)
        self.assertNotIn(ai_client.BUSY_MESSAGE, self.texts("warning"))

    def test_allergen_warning_shown(self):
        self.gen.outcomes = [recipe(removed=["땅콩버터"], avoid_found=["땅콩"], avoid_in_steps=[])]
        self.start_manual()
        self.make()
        self.assertTrue(any("제외하려던 재료(땅콩)가 들어 있어요." in w for w in self.texts("warning")))

    def test_input_error_clears_after_fixing_input(self):
        self.start_manual()
        self.chips().set_value([]).run()
        self.make()
        self.assertIn(rec.MSG_NO_ITEMS, self.texts("warning"))
        self.chips().set_value(["두부"]).run()  # 입력을 고치면 지난 안내는 사라짐 (버튼 안 눌러도)
        self.assertNotIn(rec.MSG_NO_ITEMS, self.texts("warning"))
        self.assertIsNone(self.at.session_state["recipe_input_error"])
        self.assertEqual(self.gen.calls, 0)

    def test_stale_save_and_again_buttons_are_ignored(self):
        """생성 중에 이전 화면의 [저장]/[다른 레시피]가 눌린 경우: 버튼을 그릴 때의 결과와 지금 결과가 다르면 무시."""
        self.gen.outcomes = [recipe()]
        self.start_manual()
        self.make()
        shown_seq = self.at.session_state["recipe_result"]["seq"]
        # 화면에는 첫 결과의 버튼이 있는 채로, 그사이 새 결과가 만들어졌다고 가정
        newer = dict(self.at.session_state["recipe_result"], recipe=recipe(name="보지 못한 레시피"),
                     seq=shown_seq + 1)
        self.at.session_state["recipe_result"] = newer
        self.at.button(key="save_btn").click().run()
        self.assertEqual(self.at.session_state["accounts"]["demo1"]["recipes"], [])  # 보지 못한 결과는 저장 안 함
        self.assertNotIn(acc.MSG_SAVED, self.texts("success"))
        self.at.session_state["recipe_result"] = dict(newer, seq=shown_seq + 2)
        self.at.button(key="again_btn").click().run()
        self.assertEqual(self.gen.calls, 1)  # 추가 API 호출 없음
        self.assertIsNone(self.at.session_state["recipe_pending"])
        self.at.button(key="save_btn").click().run()  # 지금 보이는 결과의 버튼은 정상 동작
        saved = self.at.session_state["accounts"]["demo1"]["recipes"]
        self.assertEqual([r["name"] for r in saved], ["보지 못한 레시피"])
        self.assertIn(acc.MSG_SAVED, self.texts("success"))

    def test_upload_fingerprint_computed_once_per_upload(self):
        hashed, orig = [], rec.fingerprint
        rec.fingerprint = lambda data: hashed.append(1) or orig(data)
        try:
            self.at.run()
            self.upload()
            for _ in range(3):
                self.at.run()
            self.assertEqual(len(hashed), 1)
            self.assertFalse(self.button().disabled)
            self.upload("other.png", png((0, 0, 255)))  # 새 업로드는 새로 계산
            self.assertEqual(len(hashed), 2)
        finally:
            rec.fingerprint = orig

    def test_recipe_error_hides_detail(self):
        self.gen.outcomes = [ai_client.AIRequestError("bad format: not json", user_message=ai_client.RECIPE_FAILED_MESSAGE)]
        self.start_manual()
        self.make()
        shown = "\n".join(str(e.value) for kind in ("warning", "info", "success", "markdown", "caption")
                          for e in getattr(self.at, kind))
        self.assertIn(ai_client.RECIPE_FAILED_MESSAGE, shown)
        self.assertNotIn("not json", shown)
        self.assertNotIn("TEST-ONLY-NOT-A-REAL-KEY", shown)


@unittest.skipIf(AppTest is None, "streamlit 이 설치되어 있지 않음")
class Step3Screens(ScreenBase):
    """단계 C: 데모 로그인 · 프로필 · 저장 · 나의 레시피 · 대시보드."""

    def setUp(self):
        super().setUp()
        self.at = AppTest.from_file(os.path.join(HERE, "app.py"), default_timeout=10)  # 로그아웃 상태

    def all_text(self):
        return "\n".join(str(e.value) for kind in ("title", "warning", "info", "success", "markdown", "caption",
                                                       "subheader", "metric")
                         for e in getattr(self.at, kind))

    def login(self, uid, pw):
        self.at.text_input(key="login_id").input(uid)
        self.at.text_input(key="login_pw").input(pw)
        self.at.button(key="login_btn").click().run()

    def go(self, page):
        self.at.radio(key="page").set_value(page).run()

    def make_and_save(self, name, minutes=15, cuisine="아무거나", text="달걀, 김치"):
        self.gen.outcomes.append(recipe(name=name, minutes=minutes))
        self.go("🏠 홈")
        self.at.radio(key="input_mode").set_value("⌨️ 사진 없이 직접 입력").run()
        self.manual_text().input(text)
        self.submit().click().run()
        self.at.selectbox(key="cuisine").set_value(cuisine).run()
        self.make()
        self.at.button(key="save_btn").click().run()

    # ---- 로그인 ----

    def test_login_screen_only_before_login(self):
        self.at.run()
        text = self.all_text()
        self.assertIn(acc.MSG_DEMO_NOTICE, text)
        self.assertIn(acc.MSG_LOCAL_LOGIN, text)
        self.assertIn("demo1", text)
        self.assertIn(acc.MSG_LOCAL_FOOTER, text)  # 하단 안내
        self.assertEqual(len(self.at.file_uploader), 0)
        self.assertEqual(len(self.at.sidebar.radio), 0)
        self.assertNotIn("TEST-ONLY-NOT-A-REAL-KEY", text)

    def test_wrong_login_then_right_login(self):
        self.at.run()
        self.login("demo1", "틀린비번")
        self.assertIn(acc.MSG_LOGIN_FAILED, self.texts("warning"))
        self.assertEqual(len(self.at.file_uploader), 0)
        self.login("demo2", "demo5678")
        self.assertIn("요리새싹님, 오늘 냉장고엔 뭐가 있나요?", self.all_text())
        self.assertEqual(self.at.session_state["user"], "demo2")

    def test_demo_start_and_footer_on_every_page(self):
        self.at.run()
        self.at.button(key="demo_btn").click().run()
        self.assertIn("냉털요정님, 오늘 냉장고엔 뭐가 있나요?", self.all_text())
        for page in ("🏠 홈", "📒 나의 레시피", "📊 대시보드", "👤 프로필"):
            with self.subTest(page=page):
                self.go(page)
                self.assertFalse(self.at.exception)
                self.assertIn(acc.MSG_LOCAL_FOOTER, self.all_text())
        self.go("📊 대시보드")
        self.assertIn(acc.MSG_LOCAL_DASHBOARD, self.all_text())  # 대시보드 상단
        self.go("📒 나의 레시피")
        self.assertIn(acc.MSG_NO_RECIPES, self.all_text())

    def test_logout_and_accounts_do_not_mix(self):
        self.at.run()
        self.at.button(key="demo_btn").click().run()
        self.make_and_save("김치 달걀볶음밥")
        self.at.sidebar.button(key="logout_btn").click().run()
        self.assertIn(acc.MSG_DEMO_NOTICE, self.all_text())  # 로그인 화면으로
        self.login("demo2", "demo5678")
        self.assertEqual(self.at.session_state["ingredients"], [])  # 이전 계정의 작업이 안 보임
        self.go("📒 나의 레시피")
        self.assertIn(acc.MSG_NO_RECIPES, self.all_text())
        self.go("📊 대시보드")
        self.assertEqual([m.value for m in self.at.metric][:3], ["0회", "0회", "0개"])
        self.at.sidebar.button(key="logout_btn").click().run()
        self.login("demo1", "demo1234")
        self.go("📒 나의 레시피")
        self.assertEqual(len(self.at.expander), 1)

    # ---- 프로필 ----

    def test_profile_reflects_on_home_and_recipe_request(self):
        self.at.run()
        self.at.button(key="demo_btn").click().run()
        self.go("👤 프로필")
        form_inputs = self.at.text_input
        form_inputs[0].input("요리왕")
        form_inputs[1].input("땅콩, 새우")
        self.at.selectbox[0].set_value("중식")
        next(b for b in self.at.button if b.label == "프로필 저장").click().run()
        self.assertFalse(self.at.exception)
        self.assertTrue(any("프로필을 저장했어요" in s for s in self.texts("success")))
        self.gen.outcomes.append(recipe())
        self.go("🏠 홈")
        self.assertIn("요리왕님, 오늘 냉장고엔 뭐가 있나요?", self.all_text())
        self.at.radio(key="input_mode").set_value("⌨️ 사진 없이 직접 입력").run()
        self.manual_text().input("달걀, 땅콩")
        self.submit().click().run()
        self.assertEqual(self.at.selectbox(key="cuisine").value, "중식")
        self.assertEqual(self.at.text_input(key="avoid_text").value, "땅콩, 새우")
        self.make()
        self.assertEqual(self.gen.args[0][1], "중식")
        self.assertEqual(self.gen.args[0][3], ["땅콩", "새우"])  # 알레르기를 '사용하지 말 것'으로 함께 보냄

    def test_home_choices_survive_menu_round_trip(self):
        self.at.run()
        self.at.button(key="demo_btn").click().run()
        self.at.radio(key="input_mode").set_value("⌨️ 사진 없이 직접 입력").run()
        self.manual_text().input("달걀, 김치, 양파")
        self.submit().click().run()
        next(m for m in self.at.multiselect if m.key.startswith("chips_")).set_value(["달걀", "양파", "두부"]).run()
        self.at.selectbox(key="cuisine").set_value("한식").run()
        self.at.radio(key="difficulty").set_value("보통").run()
        self.at.text_input(key="avoid_text").input("새우").run()
        for page in ("📊 대시보드", "📒 나의 레시피", "🏠 홈"):  # 다른 메뉴에 다녀오기
            self.go(page)
        self.assertFalse(self.at.exception)
        self.assertEqual(self.at.radio(key="input_mode").value, "⌨️ 사진 없이 직접 입력")
        chips = next(m for m in self.at.multiselect if m.key.startswith("chips_"))
        self.assertEqual(chips.value, ["달걀", "양파", "두부"])
        self.assertEqual(self.at.selectbox(key="cuisine").value, "한식")
        self.assertEqual(self.at.radio(key="difficulty").value, "보통")
        self.assertEqual(self.at.text_input(key="avoid_text").value, "새우")
        self.gen.outcomes.append(recipe())
        self.make()
        self.assertEqual(self.gen.args[0], (["달걀", "양파", "두부"], "한식", "보통", ["새우"]))

    def test_profile_save_resets_kept_home_options(self):
        self.at.run()
        self.at.button(key="demo_btn").click().run()
        self.at.radio(key="input_mode").set_value("⌨️ 사진 없이 직접 입력").run()
        self.manual_text().input("달걀")
        self.submit().click().run()
        self.at.selectbox(key="cuisine").set_value("한식").run()
        self.at.text_input(key="avoid_text").input("새우").run()
        self.go("👤 프로필")
        self.at.text_input[1].input("땅콩")
        self.at.selectbox[0].set_value("일식")
        next(b for b in self.at.button if b.label == "프로필 저장").click().run()
        self.go("🏠 홈")
        self.assertEqual(self.at.radio(key="input_mode").value, "⌨️ 사진 없이 직접 입력")  # 입력 방식은 유지
        self.assertEqual(self.at.selectbox(key="cuisine").value, "일식")  # 새 프로필 기본값
        self.assertEqual(self.at.text_input(key="avoid_text").value, "땅콩")

    def test_my_recipes_title_and_used_are_escaped(self):
        self.at.run()
        self.at.button(key="demo_btn").click().run()
        self.make_and_save("*별* 볶음밥", text="달걀, _반숙_")
        self.go("📒 나의 레시피")
        self.assertTrue(self.at.expander[0].label.startswith("🍲 \\*별\\* 볶음밥"))
        self.assertIn("사용한 재료: 달걀, \\_반숙\\_", self.texts("caption"))

    def test_profile_invalid_nickname(self):
        self.at.run()
        self.at.button(key="demo_btn").click().run()
        self.go("👤 프로필")
        self.at.text_input[0].input("가")
        next(b for b in self.at.button if b.label == "프로필 저장").click().run()
        self.assertIn(acc.MSG_NICK, self.texts("warning"))

    # ---- 저장 · 나의 레시피 ----

    def test_save_duplicate_search_delete(self):
        self.at.run()
        self.at.button(key="demo_btn").click().run()
        self.make_and_save("김치 달걀볶음밥")
        self.assertIn(acc.MSG_SAVED, self.texts("success"))
        self.at.button(key="save_btn").click().run()
        self.assertIn(acc.MSG_DUPLICATE, self.texts("info"))
        self.make_and_save("달걀말이", text="달걀, 대파")
        self.go("📒 나의 레시피")
        labels = [e.label for e in self.at.expander]
        self.assertEqual(len(labels), 2)
        self.assertTrue(labels[0].startswith("🍲 달걀말이"))  # 최신순
        self.at.text_input(key="recipe_query").input("볶음").run()
        self.assertEqual(len(self.at.expander), 1)
        self.at.text_input(key="recipe_query").input("").run()
        first_id = self.at.session_state["accounts"]["demo1"]["recipes"][-1]["id"]
        self.at.button(key=f"del_{first_id}").click().run()
        self.assertIn("이 레시피를 지울까요? 되돌릴 수 없어요.", self.texts("warning"))
        self.assertEqual(len(self.at.expander), 2)  # 확인 전에는 지우지 않음
        self.at.button(key=f"del_yes_{first_id}").click().run()
        self.assertEqual(len(self.at.expander), 1)
        self.assertEqual(self.gen.calls, 2)
        self.assertEqual(self.fake.calls, 0)

    # ---- 대시보드 ----

    def test_dashboard_matches_usage(self):
        self.fake.outcomes = [["달걀", "김치"], ai_client.AIBusyError("HTTP 429"), ["두부"]]
        self.at.run()
        self.at.button(key="demo_btn").click().run()
        self.upload()                                       # 인식 1
        self.button().click().run()
        self.upload("b.png", png((0, 255, 0)))              # 바쁨 1 → 다시 시도해 인식 2
        self.button().click().run()
        self.button().click().run()
        self.make_and_save("A", minutes=10, cuisine="한식")      # 생성 1, 저장 1
        self.gen.outcomes.append(recipe(name="B", minutes=30))
        self.at.button(key="again_btn").click().run()       # 생성 2 (저장 안 함)
        self.make_and_save("C", minutes=20, cuisine="양식", text="달걀, 우유")  # 생성 3, 저장 2
        self.go("📊 대시보드")
        self.assertFalse(self.at.exception)
        metrics = {m.label: m.value for m in self.at.metric}
        self.assertEqual(metrics["재료 인식"], "2회")
        self.assertEqual(metrics["레시피 생성"], "3회")
        self.assertEqual(metrics["저장한 레시피"], "2개")
        self.assertEqual(metrics["평균 조리 시간"], "15분")
        self.assertEqual(metrics["AI가 바빠서 실패한 횟수 (재시도 후에도 실패)"], "1회")
        captions = self.texts("caption")
        self.assertIn("달걀 3 · 김치 2 · 우유 1", captions)
        self.assertIn("한식 1 · 양식 1", captions)
        self.assertEqual(len(self.at.get("vega_lite_chart")), 3)
        self.assertEqual(self.fake.calls, 3)
        self.assertEqual(self.gen.calls, 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
