"""accounts.py 오프라인 테스트 (Streamlit·네트워크 불필요).

    python -m unittest test_accounts -v
"""

import os
import sys
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import accounts as acc  # noqa: E402
import ai_client  # noqa: E402

T0 = datetime(2026, 12, 9, 12, 0, 0)


def result(name="김치볶음밥", minutes=15, cuisine="한식", difficulty="쉬움", used=("김치", "달걀"), steps=("볶는다",)):
    return {"request": {"ingredients": tuple(used), "cuisine": cuisine, "difficulty": difficulty, "avoid": ()},
            "recipe": {"name": name, "minutes": minutes, "steps": list(steps),
                       "ingredients": [{"name": u, "amount": "", "have": True} for u in used]}}


def logged_in(user="demo1"):
    state = {}
    acc.init_state(state)
    acc.login(state, user)
    return state, acc.current(state)


class Login(unittest.TestCase):
    def test_demo_accounts(self):
        self.assertEqual(acc.check_login("demo1", "demo1234"), "demo1")
        self.assertEqual(acc.check_login(" demo2 ", "demo5678"), "demo2")
        for uid, pw in (("demo1", "wrong"), ("demo1", "틀린비번"), ("nobody", "demo1234"), ("", ""), (None, None), ("demo1", "demo5678")):
            with self.subTest(uid=uid, pw=pw):
                self.assertIsNone(acc.check_login(uid, pw))

    def test_notice_says_not_real_auth(self):
        self.assertIn("실제 인증이 아닙니다", acc.MSG_DEMO_NOTICE)
        self.assertIn("새로고침", acc.MSG_LOCAL_LOGIN)
        self.assertIn("새로고침", acc.MSG_LOCAL_FOOTER)
        self.assertIn("새로고침", acc.MSG_LOCAL_DASHBOARD)

    def test_logout_keeps_accounts_and_clears_work(self):
        state, account = logged_in()
        account["recipes"].append({"id": 1})
        state.update({"ingredients": ["달걀"], "recipe_result": {"x": 1}, "chips_3": ["a"], "page": "📊 대시보드"})
        acc.logout(state)
        self.assertIsNone(state["user"])
        self.assertEqual(set(state), {"user", "accounts"})
        self.assertEqual(state["accounts"]["demo1"]["recipes"], [{"id": 1}])

    def test_accounts_are_separate(self):
        state, a1 = logged_in("demo1")
        acc.save_recipe(a1, result())
        a1["profile"]["avoid"] = ["땅콩"]
        acc.logout(state)
        acc.login(state, "demo2")
        a2 = acc.current(state)
        self.assertEqual(a2["recipes"], [])
        self.assertEqual(a2["profile"]["avoid"], [])
        self.assertEqual(a2["profile"]["nickname"], "요리새싹")
        acc.logout(state)
        acc.login(state, "demo1")
        self.assertEqual(len(acc.current(state)["recipes"]), 1)

    def test_unknown_user_in_state_is_logged_out(self):
        state = {"user": "hacker"}
        acc.init_state(state)
        self.assertIsNone(state["user"])


class Profile(unittest.TestCase):
    def test_valid_profile(self):
        p, err = acc.validate_profile(" 냉털  요정 ", "땅콩, 새우, 땅콩", "일식", "보통")
        self.assertIsNone(err)
        self.assertEqual(p, {"nickname": "냉털 요정", "avoid": ["땅콩", "새우"],
                             "default_cuisine": "일식", "default_difficulty": "보통"})

    def test_profile_rules(self):
        self.assertEqual(acc.validate_profile("가", "", "한식", "쉬움"), (None, acc.MSG_NICK))
        self.assertEqual(acc.validate_profile("가" * 13, "", "한식", "쉬움"), (None, acc.MSG_NICK))
        self.assertEqual(acc.validate_profile("요정", ",".join(f"a{i}" for i in range(11)), "한식", "쉬움")[1],
                         "빼고 싶은 재료는 10개까지, 이름은 20자 이내로 적어 주세요.")
        self.assertEqual(acc.validate_profile("요정", "가" * 21, "한식", "쉬움")[0], None)

    def test_greeting(self):
        _, a = logged_in()
        self.assertEqual(acc.greeting(a), "냉털요정님, 오늘 냉장고엔 뭐가 있나요?")


class SavedRecipes(unittest.TestCase):
    def test_save_and_duplicate(self):
        _, a = logged_in()
        self.assertEqual(acc.save_recipe(a, result(), T0), (True, acc.MSG_SAVED))
        self.assertEqual(acc.save_recipe(a, result(), T0), (False, acc.MSG_DUPLICATE))
        saved = a["recipes"][0]
        self.assertEqual(set(saved), {"id", "saved_at", "name", "ingredients", "steps", "minutes",
                                      "cuisine", "difficulty", "used"})
        self.assertEqual(saved["used"], ["김치", "달걀"])

    def test_limit_50(self):
        _, a = logged_in()
        for i in range(50):
            self.assertTrue(acc.save_recipe(a, result(name=f"요리{i}"), T0)[0])
        self.assertEqual(acc.save_recipe(a, result(name="51번째"), T0), (False, acc.MSG_FULL))
        self.assertEqual(len(a["recipes"]), 50)

    def test_newest_first_search_delete(self):
        _, a = logged_in()
        acc.save_recipe(a, result(name="김치 볶음밥"), T0)
        acc.save_recipe(a, result(name="달걀말이"), T0 + timedelta(minutes=1))
        acc.save_recipe(a, result(name="김치찌개"), T0 + timedelta(minutes=2))
        self.assertEqual([r["name"] for r in acc.list_recipes(a)], ["김치찌개", "달걀말이", "김치 볶음밥"])
        self.assertEqual([r["name"] for r in acc.list_recipes(a, "김치볶음")], ["김치 볶음밥"])
        self.assertEqual(acc.list_recipes(a, "없는요리"), [])
        rid = acc.list_recipes(a, "달걀")[0]["id"]
        self.assertTrue(acc.delete_recipe(a, rid))
        self.assertFalse(acc.delete_recipe(a, rid))
        self.assertEqual(len(a["recipes"]), 2)

    def test_recipe_ids_are_per_account(self):
        state, a1 = logged_in("demo1")
        acc.save_recipe(a1, result(name="가"), T0)
        acc.save_recipe(a1, result(name="나"), T0)
        acc.login(state, "demo2")
        a2 = acc.current(state)
        acc.save_recipe(a2, result(name="다"), T0)
        self.assertEqual([r["id"] for r in a1["recipes"]], [1, 2])
        self.assertEqual([r["id"] for r in a2["recipes"]], [1])  # 다른 계정의 저장과 무관하게 1부터
        acc.delete_recipe(a1, 1)
        acc.save_recipe(a1, result(name="라"), T0)
        ids = [r["id"] for r in a1["recipes"]]
        self.assertEqual(ids, [2, 3])  # 남아 있는 가장 큰 id + 1, 겹치지 않음


class Stats(unittest.TestCase):
    def test_scenario_recognize2_generate3_save2(self):
        _, a = logged_in()
        acc.record_recognition(a, {"ingredients": ["달걀"], "message": None})
        acc.record_recognition(a, {"ingredients": [], "message": "없음"})
        acc.record_recognition(a, {"photo_id": "p", "message": ai_client.BUSY_MESSAGE})
        acc.record_recognition(a, None)  # 호출하지 않은 실행
        r1 = result(name="A", minutes=10, cuisine="한식", difficulty="쉬움", used=("김치", "달걀"))
        r2 = result(name="B", minutes=20, cuisine="양식", difficulty="보통", used=("달걀", "우유"))
        r3 = result(name="C", minutes=31, cuisine="한식", difficulty="쉬움", used=("달걀",))
        for r in (r1, r2, r3):
            acc.record_generation(a, ("ok", r))
        acc.record_generation(a, ("error", ai_client.BUSY_MESSAGE, "AIBusyError"))
        acc.record_generation(a, ("error", ai_client.RECIPE_FAILED_MESSAGE, "AIRequestError"))
        acc.save_recipe(a, r1, T0)
        acc.save_recipe(a, r2, T0)
        d = acc.dashboard(a)
        self.assertEqual((d["recognize_count"], d["generate_count"], d["saved_count"], d["busy_count"]), (2, 3, 2, 2))
        self.assertEqual(d["avg_minutes"], 15)
        self.assertEqual(d["top_ingredients"], [("달걀", 3), ("김치", 1), ("우유", 1)])
        self.assertEqual(d["cuisine"], [("한식", 1), ("양식", 1)])
        self.assertEqual(d["difficulty"], [("쉬움", 1), ("보통", 1)])

    def test_empty_dashboard(self):
        _, a = logged_in()
        d = acc.dashboard(a)
        self.assertEqual((d["avg_minutes"], d["top_ingredients"], d["cuisine"]), (None, [], []))

    def test_top5_limit(self):
        _, a = logged_in()
        acc.record_generation(a, ("ok", result(used=tuple(f"재료{i}" for i in range(8)))))
        self.assertEqual(len(acc.dashboard(a)["top_ingredients"]), 5)


class NoSecretsInModule(unittest.TestCase):
    def test_accounts_module_has_no_logging_or_http(self):
        with open(acc.__file__, encoding="utf-8") as f:
            src = f.read()
        for banned in ("logging", "urllib", "urlopen", "OPENROUTER_API_KEY", "print("):
            self.assertNotIn(banned, src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
