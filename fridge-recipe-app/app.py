"""냉장고를 부탁해 (Streamlit)

실행:  cd fridge-recipe-app  →  streamlit run app.py
- Step 1: 냉장고 사진 → ai_client.recognize_ingredients() → 재료 목록 (실패하면 직접 입력 대체 경로)
- Step 2: 재료 확인(칩) → 종류·난이도·빼고 싶은 재료 → ai_client.generate_recipe() → 레시피 카드
- Step 3: 데모 계정(실제 인증 아님) · 프로필 · 저장한 레시피 · 대시보드 (세션 메모리 전용)
API 는 버튼을 눌렀을 때만 부르고, 화면을 다시 그릴 때는 보관된 결과를 쓴다.
"""

import streamlit as st

import accounts as acc
import ai_client
import recipe_flow as rf
import recognition as rec

MODE_PHOTO = "📷 사진으로 찾기"
MODE_MANUAL = "⌨️ 사진 없이 직접 입력"
PAGES = ("🏠 홈", "📒 나의 레시피", "📊 대시보드", "👤 프로필")
KEEP_PREFIX = "keep_"  # 홈 위젯 값을 보관하는 일반 session_state 키 (로그아웃하면 함께 지워짐)
PROFILE_OPTION_KEYS = ("cuisine", "difficulty", "avoid_text")


# ---------- 위젯 값 보관 ----------
# Streamlit 은 화면에 그리지 않은 위젯의 값을 지운다. 그래서 다른 메뉴에 다녀오면 홈의 선택이 사라지므로
# 바뀔 때마다 일반 키에 보관해 두고, 위젯을 만들기 전에 그 값으로 채운다 (value/index 는 넘기지 않음).

def restore_widget(state, key, default, keep_key=None):
    if key not in state:
        state[key] = state.get(keep_key or KEEP_PREFIX + key, default)


def keep_widget(state, key, keep_key=None):
    state[keep_key or KEEP_PREFIX + key] = state[key]


def forget_profile_options(state):
    """프로필을 저장하면 홈의 종류·난이도·빼고 싶은 재료가 새 기본값으로 시작하도록 보관 값을 지운다."""
    for key in PROFILE_OPTION_KEYS:
        state.pop(key, None)
        state.pop(KEEP_PREFIX + key, None)


# ---------- 로그인 ----------

def on_login(state):
    user = acc.check_login(state.get("login_id"), state.get("login_pw"))
    state["login_pw"] = ""  # 비밀번호 칸은 비운다
    if user:
        acc.login(state, user)
        state["login_error"] = None
    else:
        state["login_error"] = acc.MSG_LOGIN_FAILED


def on_demo_start(state):
    acc.login(state, "demo1")


def render_login(state):
    st.title("🧊 냉장고를 부탁해")
    st.caption("냉장고 사진을 올리거나 재료를 적으면 레시피를 찾아 드려요")
    st.info("ⓘ " + acc.MSG_LOCAL_LOGIN)
    st.warning("🔓 " + acc.MSG_DEMO_NOTICE)
    st.markdown("**처음이세요?** 아래 [데모로 바로 시작]을 누르면 입력 없이 바로 써 볼 수 있어요.")
    st.button("데모로 바로 시작", key="demo_btn", type="primary", on_click=on_demo_start, args=(state,),
              help=f"데모 계정 {next(iter(acc.DEMO_ACCOUNTS))} 으로 바로 들어가요")
    st.divider()
    st.markdown("**데모 계정으로 로그인하기** (누구나 쓸 수 있는 공개 계정이에요)")
    st.markdown("\n".join(f"- 아이디 `{u}` / 비밀번호 `{p}`" for u, p in acc.DEMO_ACCOUNTS.items()))
    st.text_input("아이디", key="login_id", placeholder="예: demo1")
    st.text_input("비밀번호", type="password", key="login_pw")
    st.button("로그인", key="login_btn", on_click=on_login, args=(state,))
    if state.get("login_error"):
        st.warning(state["login_error"])


def render_sidebar(state, account):
    with st.sidebar:
        st.markdown("### 🧊 냉장고를 부탁해")
        st.markdown(f"👤 **{rec.escape_md(account['profile']['nickname'])}** 님 · `{state['user']}`")
        st.caption("데모 계정 (실제 인증 아님)")
        page = st.radio("메뉴", PAGES, key="page", label_visibility="collapsed")
        st.button("로그아웃", key="logout_btn", on_click=acc.logout, args=(state,))
    return page


# ---------- 홈: Step 1 ----------

def render_manual_form(state, form_key, title):
    """쉼표로 재료를 직접 입력하는 칸. API 를 부르지 않는다."""
    with st.form(form_key, clear_on_submit=False):
        text = st.text_input(title, placeholder="예: 달걀, 양파, 김치", key=f"{form_key}_text")
        submitted = st.form_submit_button("이 재료로 정하기")
    if submitted:
        items, error = rec.parse_ingredients_text(text)
        if error:
            st.warning(error)
        else:
            rec.set_ingredients(state, items, "manual")


def render_photo_mode(state, account):
    if ai_client.missing_config(("IMAGE_MODEL",)):
        st.warning(ai_client.CONFIG_MESSAGE)
        st.info("사진 대신 재료를 직접 적어 주세요.")
        render_manual_form(state, "manual_fallback", "재료를 쉼표로 적어 주세요")
        return

    uploaded = st.file_uploader(
        f"사진 올리기 (JPG/PNG, {rec.MAX_UPLOAD_MB}MB 이하)",
        type=list(rec.ALLOWED_EXTENSIONS),
        accept_multiple_files=False,
    )
    if uploaded is None:
        # 다른 메뉴에 다녀오면 업로더가 비므로, 찾은 재료 목록은 지우지 않고 둔다
        st.info("냉장고 문을 열고 안쪽이 잘 보이게 찍은 사진을 올려 주세요.")
        return

    image_bytes = uploaded.getvalue()
    # 같은 업로드(file_id)면 검사·지문(sha256)을 다시 계산하지 않는다
    photo_id, mime_type, upload_error = rec.check_upload_cached(
        state, getattr(uploaded, "file_id", None), uploaded.name, image_bytes)
    if upload_error:
        rec.sync_photo(state, None)
        st.warning(upload_error)
        return

    rec.sync_photo(state, photo_id)  # 사진이 바뀌면 이전 결과 초기화
    st.image(image_bytes, width="stretch")

    disabled = rec.button_disabled(state, photo_id)
    done_help = "이 사진의 재료는 이미 찾았어요. 다른 사진을 올리면 다시 찾을 수 있어요."
    st.button(
        "🔍 재료 찾기",
        key="recognize_btn",
        type="primary",
        disabled=disabled,
        help=done_help if disabled else "AI가 사진 속 재료를 찾아요. 1~2분쯤 걸릴 수 있어요.",
        on_click=rec.request_recognition,
        args=(state, photo_id),
    )
    if disabled and rec.result_for(state, photo_id) is not None:
        st.caption(done_help)  # 비활성인 이유를 글로도 보여 준다

    # 버튼을 누른 그 실행에서만 한 번 호출. 이후 다시 그릴 때는 보관된 결과를 쓴다
    if rec.needs_call(state):
        with st.spinner(rec.SPINNER_TEXT):
            outcome = rec.run_pending(state, image_bytes, mime_type, ai_client.recognize_ingredients)
            # 호출 직후 바로 기록한다 (spinner 가 끝날 때 다른 클릭으로 실행이 끊겨도 통계가 빠지지 않도록)
            acc.record_recognition(account, outcome)
        st.rerun()

    error = state["error"]
    result = rec.result_for(state, photo_id)
    if error and error["photo_id"] == photo_id:
        st.warning(error["message"])
    elif result is not None:
        if result["ingredients"]:
            st.success(rec.summary_text(result["ingredients"]))
        else:
            st.info(result["message"])

    # 대체 경로: 실패하거나 재료가 없으면 직접 입력 칸을 바로 보여 준다
    if rec.recognition_failed(state, photo_id):
        render_manual_form(state, "manual_fallback", "사진 대신 재료를 쉼표로 적어 주세요")


def render_handoff(state):
    """다음 단계로 넘길 재료 목록 (사진·직접 입력 공통 형식)."""
    items = state["ingredients"]
    if not items:
        return False
    st.divider()
    st.subheader(f"🧺 {rec.SOURCE_LABEL.get(state['ingredients_source'], '재료')} ({len(items)}개)")
    st.markdown("\n".join(f"{i}. {rec.escape_md(name)}" for i, name in enumerate(items, 1)))
    return True


# ---------- 홈: Step 2 ----------

def chips_key(state):
    return f"chips_{state['ingredients_version']}"  # 재료 목록(출처)이 바뀌면 새 칩 위젯으로 초기화


def current_request(state, profile):
    return rf.build_request(
        state.get(chips_key(state), state["ingredients"]),
        state.get("cuisine", profile["default_cuisine"]),
        state.get("difficulty", profile["default_difficulty"]),
        state.get("avoid_text", ", ".join(profile["avoid"])),
    )


def on_make_recipe(state, profile):
    request, error = current_request(state, profile)
    if error:
        state["recipe_input_error"] = error  # 규칙 위반: API 를 부르지 않는다
        return
    rf.request_recipe(state, request)


def on_again(state, seq):
    # 버튼을 그릴 때 보던 결과(seq)가 지금 결과와 같을 때만. 생성 중이면 request_recipe 가 무시한다
    if rf.is_current(state, seq):
        rf.request_recipe(state, state["recipe_result"]["request"], force=True)  # 같은 조건으로 한 번 더


def on_save(state, account, seq):
    # 생성 중에 이전 화면의 [저장]이 눌려 사용자가 보지 못한 새 결과가 저장되지 않도록
    if rf.is_current(state, seq):
        ok, message = acc.save_recipe(account, state["recipe_result"])
        state["save_msg"] = ("success" if ok else "info", message, seq)


def render_recipe_card(state, account):
    result = state["recipe_result"]
    if result is None:
        return
    recipe = result["recipe"]
    with st.container(border=True):
        st.subheader(f"🍲 {rec.escape_md(recipe['name'])}")
        st.markdown(f"⏱ 약 **{recipe['minutes']}분** · {result['request']['cuisine']} · {result['request']['difficulty']}")
        warning = rf.avoid_warning(recipe)
        if warning:
            st.warning(warning)
        st.markdown("**재료**")
        st.caption(rf.INGREDIENT_LEGEND)
        st.markdown("\n".join(rf.ingredient_line(i) for i in recipe["ingredients"]) or "-")
        st.markdown("**조리 순서**")
        st.markdown("\n".join(f"{n}. {rec.escape_md(s)}" for n, s in enumerate(recipe["steps"], 1)))
        st.caption("ⓘ " + rf.SAFETY_NOTE)
        col1, col2 = st.columns(2)
        with col1:
            st.button("⭐ 저장", key="save_btn", type="primary", on_click=on_save,
                      args=(state, account, result["seq"]), help="나의 레시피에 저장해 두고 나중에 다시 볼 수 있어요.")
        with col2:
            st.button("🔄 다른 레시피", key="again_btn", disabled=rf.needs_call(state),
                      on_click=on_again, args=(state, result["seq"]),
                      help="같은 재료·조건으로 새 레시피를 만들어요. 저장하지 않은 지금 레시피는 바뀌어요.")
        msg = state.get("save_msg")
        if msg and msg[2] == result["seq"]:  # 지금 보이는 레시피에 대한 안내만
            getattr(st, msg[0])(msg[1])


def render_step2(state, account):
    rf.init_state(state)
    profile = account["profile"]
    st.subheader("✏️ 2단계 · 재료 확인하기")
    chips = chips_key(state)
    # 칩 편집은 같은 재료 목록(version)일 때만 되살린다. 목록이 바뀌면 새 목록으로 시작
    kept = state.get(KEEP_PREFIX + "chips")
    restore_widget(state, chips, list(kept[1]) if kept and kept[0] == chips else list(state["ingredients"]))
    st.multiselect(
        "틀린 재료는 ✕로 지우고, 빠진 재료는 입력해서 추가하세요 (이름 고치기: 지우고 다시 입력)",
        options=list(dict.fromkeys(list(state["ingredients"]) + list(state[chips]))),
        accept_new_options=True, key=chips,
        on_change=lambda: state.__setitem__(KEEP_PREFIX + "chips", (chips, list(state[chips]))),
    )

    st.subheader("🍳 3단계 · 어떤 요리를 원하세요?")
    restore_widget(state, "cuisine", profile["default_cuisine"])
    restore_widget(state, "difficulty", profile["default_difficulty"])
    restore_widget(state, "avoid_text", ", ".join(profile["avoid"]))
    col1, col2 = st.columns(2)
    with col1:
        st.selectbox("종류", ai_client.CUISINES, key="cuisine", on_change=keep_widget, args=(state, "cuisine"))
    with col2:
        st.radio("난이도", ai_client.DIFFICULTIES, horizontal=True, key="difficulty",
                 on_change=keep_widget, args=(state, "difficulty"))
    st.text_input("빼고 싶은 재료 (알레르기·싫어하는 재료, 쉼표로)", placeholder="예: 땅콩, 새우",
                  key="avoid_text", on_change=keep_widget, args=(state, "avoid_text"))

    request, _ = current_request(state, profile)
    if request is not None:
        state["recipe_input_error"] = None  # 입력을 고쳤으면 지난 안내는 지운다
    disabled = rf.make_disabled(state, request)
    same_result = disabled and not rf.needs_call(state)  # 생성 중이 아니면 '같은 조건 결과가 이미 있음'
    st.button("🍳 레시피 만들기", key="make_recipe_btn", type="primary",
              disabled=disabled, on_click=on_make_recipe, args=(state, profile),
              help=rf.MSG_SAME_RECIPE if same_result else "AI가 레시피를 만들어요. 2분쯤 걸릴 수 있어요.")
    if same_result:
        st.caption(rf.MSG_SAME_RECIPE)  # 비활성인 이유를 글로도 보여 준다

    if state["recipe_input_error"]:
        st.warning(state["recipe_input_error"])

    if rf.needs_call(state):
        with st.spinner(rf.SPINNER_TEXT):
            outcome = rf.run_pending(state, ai_client.generate_recipe)
            acc.record_generation(account, outcome)  # 호출 직후 바로 기록 (위와 같은 이유)
        st.rerun()

    if state["recipe_error"]:
        st.warning(state["recipe_error"])
    render_recipe_card(state, account)


STEPS = ("재료 알려 주기", "재료 확인·옵션 고르기", "레시피 보고 저장하기")
STEP_HINTS = (
    "사진을 올리거나, 사진 없이 재료를 직접 적어 주세요.",
    "아래에서 재료를 고치고 [🍳 레시피 만들기]를 눌러 주세요.",
    "마음에 들면 [⭐ 저장]을, 다른 메뉴가 궁금하면 [🔄 다른 레시피]를 눌러 주세요.",
)


def render_step_guide(state):
    """지금 몇 단계인지와 다음에 할 일을 글로 보여 준다 (색이 아니라 '지금' 글자로 표시)."""
    if state.get("recipe_result") is not None and state["ingredients"]:
        now = 2
    elif state["ingredients"]:
        now = 1
    else:
        now = 0
    parts = [f"**{i}. {name} (지금)**" if i - 1 == now else f"{i}. {name}" for i, name in enumerate(STEPS, 1)]
    st.markdown(" → ".join(parts))
    st.caption("다음 할 일: " + STEP_HINTS[now])


def render_home(state, account):
    st.title("🧊 냉장고를 부탁해")
    st.caption("냉장고 사진을 올리거나 재료를 적으면 레시피를 찾아 드려요")
    st.markdown(f"**{rec.escape_md(acc.greeting(account))}**")

    # 키가 없으면 어떤 AI 기능도 쓸 수 없으므로 안내만 (값은 표시하지 않음, API 호출 없음)
    if ai_client.missing_config(("OPENROUTER_API_KEY",)):
        st.warning(ai_client.CONFIG_MESSAGE)
        return

    rec.init_state(state)
    rf.init_state(state)
    render_step_guide(state)
    restore_widget(state, "input_mode", MODE_PHOTO)
    mode = st.radio("1단계 · 재료를 어떻게 알려 주실래요?", [MODE_PHOTO, MODE_MANUAL], horizontal=True,
                    key="input_mode", on_change=keep_widget, args=(state, "input_mode"))
    if mode == MODE_PHOTO:
        render_photo_mode(state, account)
    else:
        render_manual_form(state, "manual_main", "재료를 쉼표로 적어 주세요")

    if render_handoff(state):
        render_step2(state, account)


# ---------- 나의 레시피 ----------

def on_delete_confirmed(state, account, recipe_id):
    acc.delete_recipe(account, recipe_id)
    state["confirm_delete"] = None


def render_my_recipes(state, account):
    st.title("📒 나의 레시피")
    if not account["recipes"]:
        st.info(acc.MSG_NO_RECIPES)
        return
    query = st.text_input("요리명으로 검색", key="recipe_query", placeholder="예: 볶음밥")
    items = acc.list_recipes(account, query)
    st.caption(f"{len(items)}개 / 저장 {len(account['recipes'])}개 (최대 {acc.MAX_RECIPES}개)")
    if not items:
        st.info(acc.MSG_NO_SEARCH)
    for r in items:
        title = (f"🍲 {rec.escape_md(r['name'])} · ⏱ {r['minutes']}분 · {r['cuisine']}·{r['difficulty']} · "
                 f"{r['saved_at'][:10]}")
        with st.expander(title):
            st.markdown("**재료**")
            st.caption(rf.INGREDIENT_LEGEND)
            st.markdown("\n".join(rf.ingredient_line(i) for i in r["ingredients"]) or "-")
            st.markdown("**조리 순서**")
            st.markdown("\n".join(f"{n}. {rec.escape_md(s)}" for n, s in enumerate(r["steps"], 1)))
            st.caption("사용한 재료: " + ", ".join(rec.escape_md(u) for u in r["used"]))
            if state.get("confirm_delete") == r["id"]:
                st.warning("이 레시피를 지울까요? 되돌릴 수 없어요.")
                col1, col2 = st.columns(2)
                with col1:
                    st.button("네, 지울게요", key=f"del_yes_{r['id']}", type="primary",
                              on_click=on_delete_confirmed, args=(state, account, r["id"]))
                with col2:
                    st.button("취소", key=f"del_no_{r['id']}",
                              on_click=lambda: state.__setitem__("confirm_delete", None))
            else:
                st.button("삭제", key=f"del_{r['id']}",
                          on_click=lambda rid=r["id"]: state.__setitem__("confirm_delete", rid))


# ---------- 대시보드 ----------

def render_bar(title, pairs, label, horizontal=False):
    st.markdown(f"**{title}**")
    if not pairs:
        st.caption("아직 데이터가 없어요.")
        return
    st.bar_chart({label: [k for k, _ in pairs], "횟수": [v for _, v in pairs]},
                 x=label, y="횟수", horizontal=horizontal, sort=False, height=220)
    st.caption(" · ".join(f"{k} {v}" for k, v in pairs))  # 그래프를 못 보는 경우를 위한 숫자


def render_dashboard(state, account):
    st.title("📊 대시보드")
    st.info("ⓘ " + acc.MSG_LOCAL_DASHBOARD)
    d = acc.dashboard(account)
    cols = st.columns(4)
    cols[0].metric("재료 인식", f"{d['recognize_count']}회")
    cols[1].metric("레시피 생성", f"{d['generate_count']}회")
    cols[2].metric("저장한 레시피", f"{d['saved_count']}개")
    cols[3].metric("평균 조리 시간", f"{d['avg_minutes']}분" if d["avg_minutes"] is not None else "-")
    st.metric("AI가 바빠서 실패한 횟수 (재시도 후에도 실패)", f"{d['busy_count']}회")

    if not (d["generate_count"] or d["saved_count"]):
        st.info("아직 통계가 없어요. 홈에서 레시피를 만들고 저장해 보세요.")
        return
    render_bar("자주 쓴 재료 Top 5 (레시피 생성 기준)", d["top_ingredients"], "재료", horizontal=True)
    col1, col2 = st.columns(2)
    with col1:
        render_bar("요리 종류 (저장한 레시피)", d["cuisine"], "종류")
    with col2:
        render_bar("난이도 (저장한 레시피)", d["difficulty"], "난이도")


# ---------- 프로필 ----------

def render_profile(state, account):
    st.title("👤 프로필")
    p = account["profile"]
    with st.form("profile_form"):
        nickname = st.text_input(f"닉네임 ({acc.NICK_MIN}~{acc.NICK_MAX}자)", value=p["nickname"])
        avoid = st.text_input(f"알레르기·싫어하는 재료 (쉼표로, 최대 {rf.MAX_AVOID}개)",
                              value=", ".join(p["avoid"]), placeholder="예: 땅콩, 새우")
        cuisine = st.selectbox("기본 요리 종류", ai_client.CUISINES,
                               index=ai_client.CUISINES.index(p["default_cuisine"]))
        difficulty = st.radio("기본 난이도", ai_client.DIFFICULTIES, horizontal=True,
                              index=ai_client.DIFFICULTIES.index(p["default_difficulty"]))
        submitted = st.form_submit_button("프로필 저장", type="primary")
    if submitted:
        profile, error = acc.validate_profile(nickname, avoid, cuisine, difficulty)
        if error:
            st.warning(error)
        else:
            account["profile"] = profile
            # 홈의 옵션 칸이 새 기본값으로 시작하도록 이전 선택(보관 값 포함)을 지운다
            forget_profile_options(state)
            st.success("프로필을 저장했어요. 레시피를 만들 때 알레르기 재료는 빼고 만들어요.")
    st.caption("알레르기·싫어하는 재료는 레시피를 만들 때 '사용하지 말 것'으로 함께 보내고, "
               "결과에 들어 있으면 경고해요.")


# ---------- 시작 ----------

def main():
    st.set_page_config(page_title="냉장고를 부탁해", page_icon="🧊")
    state = st.session_state
    acc.init_state(state)

    if state["user"] is None:
        render_login(state)
    else:
        account = acc.current(state)
        page = render_sidebar(state, account)
        # 로그아웃은 버튼 콜백(acc.logout)에서 처리되어 다음 실행이 처음부터 로그인 화면이 된다
        {PAGES[0]: render_home, PAGES[1]: render_my_recipes,
         PAGES[2]: render_dashboard, PAGES[3]: render_profile}[page](state, account)

    st.divider()
    st.caption("ⓘ " + acc.MSG_LOCAL_FOOTER)  # 모든 화면 하단


main()
