"""Step 3 로직: 데모 계정 · 프로필 · 저장한 레시피 · 사용 통계 (세션 메모리 전용).

⚠️ 로컬 프로토타입이다. 데이터는 st.session_state 에만 있어서 새로고침하면 사라질 수 있다.
데모 계정은 **실제 인증이 아니다.** 아이디·비밀번호는 화면에 공개된 정보로 취급한다.
로그인 정보와 레시피 내용은 로그에 남기지 않는다 (이 모듈은 로그를 쓰지 않는다).
"""

import hmac
from collections import Counter
from datetime import datetime

import ai_client
import recipe_flow as rf

# 공개 데모 계정 (실제 인증 아님)
DEMO_ACCOUNTS = {"demo1": "demo1234", "demo2": "demo5678"}
DEMO_NICKNAMES = {"demo1": "냉털요정", "demo2": "요리새싹"}

MAX_RECIPES = 50
NICK_MIN, NICK_MAX = 2, 12

MSG_LOGIN_FAILED = ("아이디나 비밀번호가 맞지 않아요. 위에 적힌 데모 계정으로 다시 입력하거나 "
                    "[데모로 바로 시작]을 눌러 주세요.")
MSG_DEMO_NOTICE = "데모용 계정입니다. 아이디와 비밀번호가 화면에 공개되어 있으며 실제 인증이 아닙니다."
MSG_LOCAL_LOGIN = ("로컬 프로토타입이에요. 브라우저를 새로고침하거나 탭을 닫거나 앱을 다시 시작하면 "
                   "로그인 상태, 프로필, 저장한 레시피, 통계가 사라질 수 있어요.")
MSG_LOCAL_FOOTER = "로컬 프로토타입: 새로고침하면 데이터가 사라질 수 있어요"
MSG_LOCAL_DASHBOARD = "이 통계는 새로고침하면 초기화될 수 있어요."
MSG_NICK = f"닉네임은 {NICK_MIN}~{NICK_MAX}자로 적어 주세요."
MSG_SAVED = "저장했어요. 나의 레시피에서 볼 수 있어요."
MSG_DUPLICATE = "이미 저장한 레시피예요. 왼쪽 메뉴의 [나의 레시피]에서 볼 수 있어요."
MSG_FULL = f"레시피는 {MAX_RECIPES}개까지 저장할 수 있어요. 나의 레시피에서 지운 뒤 저장해 주세요."
MSG_NO_RECIPES = "아직 저장한 레시피가 없어요. 홈에서 레시피를 만들어 보세요."
MSG_NO_SEARCH = "검색어와 맞는 레시피가 없어요. 다른 요리명으로 찾거나 검색 칸을 비워 주세요."


# ---------- 계정 ----------

def new_account(user):
    return {
        "profile": {"nickname": DEMO_NICKNAMES.get(user, user), "avoid": [],
                    "default_cuisine": ai_client.CUISINES[0], "default_difficulty": ai_client.DIFFICULTIES[0]},
        "recipes": [],
        "stats": {"recognize_count": 0, "generate_count": 0, "busy_count": 0, "ingredient_freq": {}},
    }


def init_state(state):
    state.setdefault("user", None)
    state.setdefault("accounts", {})
    user = state["user"]
    if user is not None and user not in DEMO_ACCOUNTS:
        state["user"] = None
    elif user is not None:
        state["accounts"].setdefault(user, new_account(user))


def check_login(user_id, password):
    """맞으면 계정 이름, 틀리면 None. 어느 쪽이 틀렸는지는 알려 주지 않는다."""
    user_id = (user_id or "").strip()
    expected = DEMO_ACCOUNTS.get(user_id, "")
    # 바이트로 비교한다 (문자열 비교는 한글 등 비ASCII 입력에서 TypeError)
    ok = hmac.compare_digest(str(password or "").encode("utf-8"), expected.encode("utf-8"))
    return user_id if ok and user_id in DEMO_ACCOUNTS else None


def login(state, user):
    state["user"] = user
    state["accounts"].setdefault(user, new_account(user))


def logout(state):
    """로그아웃: 작업 중이던 화면 상태(사진 결과, 재료, 레시피, 위젯)는 지우고 계정 데이터만 남긴다.
    그래서 다른 계정으로 들어가도 이전 계정의 작업이 섞이지 않는다."""
    accounts = state.get("accounts", {})
    for key in list(state.keys()):
        if key != "accounts":
            del state[key]
    state["accounts"] = accounts
    state["user"] = None


def current(state):
    user = state.get("user")
    return state["accounts"][user] if user else None


# ---------- 프로필 ----------

def validate_profile(nickname, avoid_text, cuisine, difficulty):
    nickname = " ".join(str(nickname or "").split())
    if not NICK_MIN <= len(nickname) <= NICK_MAX:
        return None, MSG_NICK
    avoid, error = rf.parse_avoid(avoid_text)
    if error:
        return None, error
    if cuisine not in ai_client.CUISINES:
        cuisine = ai_client.CUISINES[0]
    if difficulty not in ai_client.DIFFICULTIES:
        difficulty = ai_client.DIFFICULTIES[0]
    return {"nickname": nickname, "avoid": avoid, "default_cuisine": cuisine,
            "default_difficulty": difficulty}, None


def greeting(account):
    return f"{account['profile']['nickname']}님, 오늘 냉장고엔 뭐가 있나요?"


# ---------- 저장한 레시피 ----------

def _recipe_key(name, steps, ingredients):
    return (name, tuple(steps), tuple(i["name"] for i in ingredients))


def _next_id(account):
    """계정별 번호 (그 계정의 가장 큰 id + 1). 모듈 전역 카운터는 세션·계정끼리 공유되므로 쓰지 않는다."""
    return max((r["id"] for r in account["recipes"]), default=0) + 1


def save_recipe(account, result, now=None):
    """Step 2 결과 저장 → (성공 여부, 안내 문구). 사진·키·응답 원문은 저장하지 않는다."""
    recipe, request = result["recipe"], result["request"]
    key = _recipe_key(recipe["name"], recipe["steps"], recipe["ingredients"])
    if any(_recipe_key(r["name"], r["steps"], r["ingredients"]) == key for r in account["recipes"]):
        return False, MSG_DUPLICATE
    if len(account["recipes"]) >= MAX_RECIPES:
        return False, MSG_FULL
    account["recipes"].append({
        "id": _next_id(account),
        "saved_at": (now or datetime.now()).isoformat(timespec="seconds"),
        "name": recipe["name"],
        "ingredients": [dict(i) for i in recipe["ingredients"]],
        "steps": list(recipe["steps"]),
        "minutes": recipe["minutes"],
        "cuisine": request["cuisine"],
        "difficulty": request["difficulty"],
        "used": list(request["ingredients"]),
    })
    return True, MSG_SAVED


def list_recipes(account, query=""):
    """최신순. 요리명에 검색어가 들어 있는 것만 (공백·대소문자 무시)."""
    q = "".join((query or "").split()).lower()
    items = [r for r in account["recipes"] if q in "".join(r["name"].split()).lower()]
    return sorted(items, key=lambda r: (r["saved_at"], r["id"]), reverse=True)


def delete_recipe(account, recipe_id):
    before = len(account["recipes"])
    account["recipes"] = [r for r in account["recipes"] if r["id"] != recipe_id]
    return len(account["recipes"]) < before


# ---------- 통계 ----------

def record_recognition(account, outcome):
    """recognition.run_pending 의 반환값으로 집계. 호출하지 않았으면(None) 아무것도 안 함."""
    if outcome is None:
        return
    stats = account["stats"]
    if "ingredients" in outcome:
        stats["recognize_count"] += 1
    elif outcome.get("message") == ai_client.BUSY_MESSAGE:
        stats["busy_count"] += 1


def record_generation(account, outcome):
    """recipe_flow.run_pending 의 반환값으로 집계."""
    if outcome is None:
        return
    stats = account["stats"]
    if outcome[0] == "ok":
        stats["generate_count"] += 1
        for name in outcome[1]["request"]["ingredients"]:
            stats["ingredient_freq"][name] = stats["ingredient_freq"].get(name, 0) + 1
    elif outcome[2] == "AIBusyError":
        stats["busy_count"] += 1


def dashboard(account):
    stats, recipes = account["stats"], account["recipes"]
    minutes = [r["minutes"] for r in recipes]
    order = {name: i for i, name in enumerate(ai_client.CUISINES + ai_client.DIFFICULTIES)}
    cuisine = Counter(r["cuisine"] for r in recipes)
    difficulty = Counter(r["difficulty"] for r in recipes)
    return {
        "recognize_count": stats["recognize_count"],
        "generate_count": stats["generate_count"],
        "saved_count": len(recipes),
        "avg_minutes": round(sum(minutes) / len(minutes)) if minutes else None,
        "busy_count": stats["busy_count"],
        "top_ingredients": sorted(stats["ingredient_freq"].items(), key=lambda kv: (-kv[1], kv[0]))[:5],
        "cuisine": sorted(cuisine.items(), key=lambda kv: order[kv[0]]),
        "difficulty": sorted(difficulty.items(), key=lambda kv: order[kv[0]]),
    }
