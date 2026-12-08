"""Step 2 화면 로직: 재료 확인 → 옵션 → (버튼을 눌렀을 때만) 레시피 생성 → 결과 보관.

recognition.py 와 같은 방식이다.
- 버튼 콜백은 "호출 예약(pending)"만 하고, 실제 호출은 예약이 있을 때 한 번만 한다.
- 결과는 보관해 두므로 화면을 다시 그려도 API 를 다시 부르지 않는다.
- 실패는 결과로 굳히지 않는다 (안내만 하고 버튼으로 다시 시도). 편집한 재료와 옵션은 위젯 상태로 그대로 남는다.
"""

import logging

import ai_client
import recognition as rec

MAX_AVOID = 10
MSG_AVOID_LIMIT = f"빼고 싶은 재료는 {MAX_AVOID}개까지, 이름은 {rec.MAX_NAME_LEN}자 이내로 적어 주세요."
SPINNER_TEXT = "AI가 레시피를 만들고 있어요… (최대 2분 30초쯤 걸릴 수 있어요)"
SAFETY_NOTE = "AI가 만든 레시피예요. 알레르기 재료와 익힘 정도는 꼭 직접 확인해 주세요."
INGREDIENT_LEGEND = "✔ 지금 있는 재료 · ✚ 더 준비해야 하는 재료"  # 아이콘만으로 뜻을 전하지 않도록
MSG_SAME_RECIPE = ("같은 조건의 레시피가 이미 아래에 있어요. 새 레시피를 보려면 [🔄 다른 레시피]를 누르거나 "
                   "재료·종류·난이도를 바꿔 주세요.")

log = logging.getLogger("fridge.app")


def init_state(state):
    state.setdefault("recipe_pending", None)      # 예약된 요청 (dict) 또는 None
    state.setdefault("recipe_result", None)       # {"request": 요청, "recipe": 레시피, "seq": 일련번호}
    state.setdefault("recipe_seq", 0)             # 성공한 결과마다 1씩 (저장 안내·버튼을 결과에 연결)
    state.setdefault("recipe_error", None)        # 마지막 실패 안내 문구 (재시도 가능)
    state.setdefault("recipe_input_error", None)  # 입력 규칙 위반 안내 (API 호출 없음)
    state.setdefault("recipe_calls", 0)


def parse_avoid(value):
    """쉼표 문자열 또는 목록 → (목록, None) 또는 (None, 안내). 0개도 괜찮다."""
    parts = value if isinstance(value, (list, tuple)) else rec._SPLIT.split(value or "")
    parts = [" ".join(str(p).split()) for p in parts]
    parts = [p for p in parts if p]
    if any(len(p) > rec.MAX_NAME_LEN for p in parts):
        return None, MSG_AVOID_LIMIT
    items = rec.clean_items(parts)
    if len(items) > MAX_AVOID:
        return None, MSG_AVOID_LIMIT
    return items, None


def build_request(selected, cuisine, difficulty, avoid):
    """편집한 재료(칩)와 옵션 → (요청, None) 또는 (None, 안내). 규칙을 어기면 API 를 부르지 않는다."""
    items, error = rec.parse_ingredients_text(",".join(str(s) for s in selected or []))
    if error:
        return None, error
    avoid_items, error = parse_avoid(avoid)
    if error:
        return None, error
    if cuisine not in ai_client.CUISINES:
        cuisine = ai_client.CUISINES[0]
    if difficulty not in ai_client.DIFFICULTIES:
        difficulty = ai_client.DIFFICULTIES[0]
    return {"ingredients": tuple(items), "cuisine": cuisine, "difficulty": difficulty,
            "avoid": tuple(avoid_items)}, None


def make_disabled(state, request):
    """생성 중이거나 같은 조건의 결과가 이미 있으면 [레시피 만들기]를 막는다 (그때는 [다른 레시피])."""
    if state["recipe_pending"] is not None:
        return True
    result = state["recipe_result"]
    return request is not None and result is not None and result["request"] == request


def request_recipe(state, request, force=False):
    """버튼 콜백. force=True 는 [다른 레시피] (같은 조건으로 한 번 더, 이전 결과 덮어씀)."""
    state["recipe_input_error"] = None
    if state["recipe_pending"] is not None or request is None:
        return
    result = state["recipe_result"]
    if not force and result is not None and result["request"] == request:
        return
    state["recipe_pending"] = request
    state["recipe_error"] = None


def needs_call(state):
    return state["recipe_pending"] is not None


def run_pending(state, generate):
    """예약된 요청이 있을 때만 generate 를 한 번 부른다. 부르지 않았으면 None.

    반환: ("ok", 결과) / ("error", 안내 문구, 오류 종류) 형태의 튜플
    """
    if not needs_call(state):
        return None
    request = state["recipe_pending"]
    state["recipe_calls"] += 1
    try:
        recipe = generate(list(request["ingredients"]), request["cuisine"], request["difficulty"],
                          avoid=list(request["avoid"]))
    except ai_client.AIError as e:
        state["recipe_error"] = e.user_message
        return ("error", e.user_message, type(e).__name__)
    except Exception as e:  # noqa: BLE001
        log.error("레시피 생성 중 예상하지 못한 오류: %s", type(e).__name__)
        state["recipe_error"] = ai_client.RECIPE_FAILED_MESSAGE
        return ("error", ai_client.RECIPE_FAILED_MESSAGE, type(e).__name__)
    finally:
        state["recipe_pending"] = None
    state["recipe_seq"] = state.get("recipe_seq", 0) + 1
    state["recipe_result"] = {"request": request, "recipe": recipe, "seq": state["recipe_seq"]}
    return ("ok", state["recipe_result"])


def is_current(state, seq):
    """버튼을 그릴 때의 결과(seq)가 지금 보관된 결과와 같은지. 생성 중 눌린 이전 화면의 버튼을 걸러낸다."""
    result = state.get("recipe_result")
    return result is not None and seq is not None and result.get("seq") == seq


def avoid_warning(recipe):
    """제외 재료가 AI 답에 들어 있었으면 경고 문구 (없으면 None)."""
    found = recipe.get("avoid_found") or []
    if not found:
        return None
    msg = f"제외하려던 재료({', '.join(found)})가 들어 있어요."
    if recipe.get("removed"):
        msg += " 재료 목록에서는 뺐어요."
    if recipe.get("avoid_in_steps"):
        msg += " 조리 순서에도 나오니 그 부분은 빼고 만들거나 [다른 레시피]를 눌러 주세요."
    return msg


def ingredient_line(item):
    mark = "✔" if item["have"] else "✚"
    need = "" if item["have"] else " (필요)"
    amount = f" {rec.escape_md(item['amount'])}" if item.get("amount") else ""
    return f"- {mark} {rec.escape_md(item['name'])}{amount}{need}"
