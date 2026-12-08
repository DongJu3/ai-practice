"""recipe_flow.py 오프라인 테스트 (Streamlit·네트워크 불필요).

    python -m unittest test_recipe_flow -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ai_client  # noqa: E402
import recipe_flow as rf  # noqa: E402
import recognition as rec  # noqa: E402

RECIPE = {"name": "달걀볶음", "ingredients": [{"name": "달걀", "amount": "2개", "have": True}],
          "steps": ["볶는다"], "minutes": 10, "removed": [], "avoid_found": [], "avoid_in_steps": []}


class FakeGenerate:
    def __init__(self, *outcomes):
        self.outcomes, self.calls, self.args = list(outcomes), 0, []

    def __call__(self, ingredients, cuisine, difficulty, avoid=()):
        self.calls += 1
        self.args.append((ingredients, cuisine, difficulty, avoid))
        out = self.outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


def fresh():
    state = {}
    rf.init_state(state)
    return state


def req(items=("달걀", "양파"), cuisine="한식", difficulty="쉬움", avoid=""):
    r, err = rf.build_request(list(items), cuisine, difficulty, avoid)
    assert err is None, err
    return r


class Requests(unittest.TestCase):
    def test_build_request_cleans_and_validates(self):
        r, err = rf.build_request([" 달걀", "양파", "달걀"], "한식", "보통", "땅콩, 새우")
        self.assertIsNone(err)
        self.assertEqual(r, {"ingredients": ("달걀", "양파"), "cuisine": "한식", "difficulty": "보통",
                             "avoid": ("땅콩", "새우")})

    def test_build_request_rules(self):
        self.assertEqual(rf.build_request([], "한식", "쉬움", ""), (None, rec.MSG_NO_ITEMS))
        self.assertEqual(rf.build_request(["가" * 21], "한식", "쉬움", ""), (None, rec.MSG_ITEM_LIMIT))
        self.assertEqual(rf.build_request([f"r{i}" for i in range(21)], "한식", "쉬움", ""), (None, rec.MSG_ITEM_LIMIT))
        self.assertEqual(rf.build_request(["달걀"], "한식", "쉬움", ",".join(f"a{i}" for i in range(11))),
                         (None, rf.MSG_AVOID_LIMIT))
        self.assertEqual(rf.build_request(["달걀"], "한식", "쉬움", "가" * 21), (None, rf.MSG_AVOID_LIMIT))

    def test_unknown_options_fall_back_to_defaults(self):
        r, _ = rf.build_request(["달걀"], None, "엄청어려움", [])
        self.assertEqual((r["cuisine"], r["difficulty"]), ("아무거나", "쉬움"))


class NoRepeatCalls(unittest.TestCase):
    def test_no_call_without_button(self):
        state, fake = fresh(), FakeGenerate(RECIPE)
        for _ in range(3):
            self.assertIsNone(rf.run_pending(state, fake))
        self.assertEqual(fake.calls, 0)

    def test_one_call_then_cached(self):
        state, fake = fresh(), FakeGenerate(RECIPE)
        r = req(avoid="땅콩")
        rf.request_recipe(state, r)
        self.assertTrue(rf.make_disabled(state, r))  # 생성 중 비활성
        outcome = rf.run_pending(state, fake)
        self.assertEqual(outcome[0], "ok")
        self.assertEqual(fake.args[0], (["달걀", "양파"], "한식", "쉬움", ["땅콩"]))
        for _ in range(3):  # 다시 그리기 + 같은 조건으로 [레시피 만들기] 콜백이 와도
            rf.request_recipe(state, r)
            self.assertIsNone(rf.run_pending(state, fake))
        self.assertEqual(fake.calls, 1)
        self.assertTrue(rf.make_disabled(state, r))           # 같은 조건이면 [다른 레시피]를 쓴다
        self.assertFalse(rf.make_disabled(state, req(("두부",))))  # 조건이 바뀌면 다시 만들 수 있음

    def test_again_overwrites_with_same_request(self):
        other = dict(RECIPE, name="달걀말이")
        state, fake = fresh(), FakeGenerate(RECIPE, other)
        r = req()
        rf.request_recipe(state, r)
        rf.run_pending(state, fake)
        rf.request_recipe(state, r, force=True)
        rf.run_pending(state, fake)
        self.assertEqual(fake.calls, 2)
        self.assertEqual(fake.args[0], fake.args[1])
        self.assertEqual(state["recipe_result"]["recipe"]["name"], "달걀말이")

    def test_each_result_gets_new_seq_and_is_current_matches_only_latest(self):
        state, fake = fresh(), FakeGenerate(RECIPE, dict(RECIPE, name="달걀말이"), ai_client.AIBusyError("x"))
        r = req()
        self.assertFalse(rf.is_current(state, None))
        rf.request_recipe(state, r)
        rf.run_pending(state, fake)
        first = state["recipe_result"]["seq"]
        self.assertTrue(rf.is_current(state, first))
        rf.request_recipe(state, r, force=True)
        rf.run_pending(state, fake)
        second = state["recipe_result"]["seq"]
        self.assertGreater(second, first)
        self.assertFalse(rf.is_current(state, first))  # 이전 화면의 버튼은 지금 결과와 다름
        self.assertTrue(rf.is_current(state, second))
        rf.request_recipe(state, r, force=True)
        rf.run_pending(state, fake)                    # 실패는 결과로 굳히지 않으므로 seq 도 그대로
        self.assertEqual(state["recipe_result"]["seq"], second)

    def test_double_click_while_pending_is_ignored(self):
        state = fresh()
        rf.request_recipe(state, req())
        rf.request_recipe(state, req(("두부",)))
        self.assertEqual(state["recipe_pending"]["ingredients"], ("달걀", "양파"))


class Failures(unittest.TestCase):
    def test_busy_is_not_kept_and_retry_works(self):
        state, fake = fresh(), FakeGenerate(ai_client.AIBusyError("HTTP 429"), RECIPE)
        r = req()
        rf.request_recipe(state, r)
        outcome = rf.run_pending(state, fake)
        self.assertEqual(outcome, ("error", ai_client.BUSY_MESSAGE, "AIBusyError"))
        self.assertIsNone(state["recipe_result"])
        self.assertFalse(rf.make_disabled(state, r))  # 다시 시도 가능
        rf.request_recipe(state, r)
        self.assertIsNone(state["recipe_error"])
        self.assertEqual(rf.run_pending(state, fake)[0], "ok")

    def test_previous_recipe_stays_when_again_fails(self):
        state, fake = fresh(), FakeGenerate(RECIPE, ai_client.AIBusyError("x"))
        r = req()
        rf.request_recipe(state, r)
        rf.run_pending(state, fake)
        rf.request_recipe(state, r, force=True)
        rf.run_pending(state, fake)
        self.assertEqual(state["recipe_result"]["recipe"]["name"], "달걀볶음")
        self.assertEqual(state["recipe_error"], ai_client.BUSY_MESSAGE)

    def test_unexpected_error_is_friendly_and_log_has_no_detail(self):
        state = fresh()
        rf.request_recipe(state, req())
        with self.assertLogs("fridge.app", level="ERROR") as cm:
            outcome = rf.run_pending(state, FakeGenerate(KeyError("SECRET-RAW-DETAIL")))
        self.assertEqual(outcome[1], ai_client.RECIPE_FAILED_MESSAGE)
        self.assertNotIn("SECRET-RAW-DETAIL", "\n".join(cm.output))
        self.assertIsNone(state["recipe_pending"])


class Display(unittest.TestCase):
    def test_avoid_warning(self):
        self.assertIsNone(rf.avoid_warning(RECIPE))
        msg = rf.avoid_warning(dict(RECIPE, removed=["땅콩버터"], avoid_found=["땅콩"], avoid_in_steps=["땅콩"]))
        self.assertIn("제외하려던 재료(땅콩)가 들어 있어요.", msg)
        self.assertIn("재료 목록에서는 뺐어요", msg)
        self.assertIn("조리 순서에도", msg)

    def test_ingredient_line(self):
        self.assertEqual(rf.ingredient_line({"name": "달걀", "amount": "2개", "have": True}), "- ✔ 달걀 2개")
        self.assertEqual(rf.ingredient_line({"name": "밥", "amount": "", "have": False}), "- ✚ 밥 (필요)")
        self.assertEqual(rf.ingredient_line({"name": "*소금*", "amount": "", "have": True}), "- ✔ \\*소금\\*")


if __name__ == "__main__":
    unittest.main(verbosity=2)
