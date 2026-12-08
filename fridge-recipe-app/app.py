"""냉장고를 부탁해 — 재료 준비 화면

실행:  cd fridge-recipe-app  →  streamlit run app.py
- Step 1: 냉장고 사진 → ai_client.recognize_ingredients() → 재료 목록
- 대체 경로: 사진 인식이 실패하거나 재료가 없으면 바로 직접 입력, 또는 처음부터 "사진 없이 직접 입력"
두 경로 모두 같은 목록 형식(state["ingredients"])으로 다음 단계에 넘긴다.
"""

import streamlit as st

import ai_client
import recipe_flow as rf
import recognition as rec

MODE_PHOTO = "📷 사진으로 찾기"
MODE_MANUAL = "⌨️ 사진 없이 직접 입력"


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


def render_photo_mode(state):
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
        rec.sync_photo(state, None)
        st.info("냉장고 문을 열고 안쪽이 잘 보이게 찍은 사진을 올려 주세요.")
        return

    image_bytes = uploaded.getvalue()
    mime_type, upload_error = rec.check_upload(uploaded.name, image_bytes)
    if upload_error:
        rec.sync_photo(state, None)
        st.warning(upload_error)
        return

    photo_id = rec.fingerprint(image_bytes)
    rec.sync_photo(state, photo_id)  # 사진이 바뀌면 이전 결과 초기화
    st.image(image_bytes, width="stretch")

    # 버튼은 결과가 있거나 인식 중이면 비활성 (같은 사진 중복 호출 방지)
    st.button(
        "🔍 재료 찾기",
        key="recognize_btn",
        type="primary",
        disabled=rec.button_disabled(state, photo_id),
        on_click=rec.request_recognition,
        args=(state, photo_id),
    )

    # 버튼을 누른 그 실행에서만 한 번 호출. 이후 다시 그릴 때는 보관된 결과를 쓴다
    if rec.needs_call(state):
        with st.spinner(rec.SPINNER_TEXT):
            rec.run_pending(state, image_bytes, mime_type, ai_client.recognize_ingredients)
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


# ---------- Step 2: 재료 확인 → 옵션 → 레시피 ----------

def chips_key(state):
    # 재료 목록(출처)이 바뀌면 새 칩 위젯으로 초기화
    return f"chips_{state['ingredients_version']}"


def current_request(state):
    return rf.build_request(state.get(chips_key(state), state["ingredients"]),
                            state.get("cuisine"), state.get("difficulty"), state.get("avoid_text", ""))


def on_make_recipe(state):
    request, error = current_request(state)
    if error:
        state["recipe_input_error"] = error  # 규칙 위반: API 를 부르지 않는다
        return
    rf.request_recipe(state, request)


def on_again(state):
    result = state["recipe_result"]
    if result is not None:
        rf.request_recipe(state, result["request"], force=True)  # 같은 조건으로 한 번 더


def render_recipe_card(state):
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
        st.markdown("\n".join(rf.ingredient_line(i) for i in recipe["ingredients"]) or "-")
        st.markdown("**조리 순서**")
        st.markdown("\n".join(f"{n}. {rec.escape_md(s)}" for n, s in enumerate(recipe["steps"], 1)))
        st.caption("ⓘ " + rf.SAFETY_NOTE)
        st.button("🔄 다른 레시피", key="again_btn", disabled=rf.needs_call(state),
                  on_click=on_again, args=(state,))


def render_step2(state):
    rf.init_state(state)
    st.subheader("✏️ 재료 확인하기")
    st.multiselect(
        "틀린 재료는 ✕로 지우고, 빠진 재료는 입력해서 추가하세요 (이름 고치기: 지우고 다시 입력)",
        options=state["ingredients"], default=state["ingredients"],
        accept_new_options=True, key=chips_key(state),
    )

    st.subheader("🍳 어떤 요리를 원하세요?")
    col1, col2 = st.columns(2)
    with col1:
        st.selectbox("종류", ai_client.CUISINES, key="cuisine")
    with col2:
        st.radio("난이도", ai_client.DIFFICULTIES, horizontal=True, key="difficulty")
    st.text_input("빼고 싶은 재료 (알레르기·싫어하는 재료, 쉼표로)", placeholder="예: 땅콩, 새우", key="avoid_text")

    request, _ = current_request(state)
    st.button("🍳 레시피 만들기", key="make_recipe_btn", type="primary",
              disabled=rf.make_disabled(state, request), on_click=on_make_recipe, args=(state,))

    if state["recipe_input_error"]:
        st.warning(state["recipe_input_error"])

    if rf.needs_call(state):
        with st.spinner(rf.SPINNER_TEXT):
            rf.run_pending(state, ai_client.generate_recipe)
        st.rerun()

    if state["recipe_error"]:
        st.warning(state["recipe_error"])
    render_recipe_card(state)


def main():
    st.set_page_config(page_title="냉장고를 부탁해", page_icon="🧊")
    st.title("🧊 냉장고를 부탁해")
    st.caption("냉장고 사진을 올리거나 재료를 적으면 레시피를 찾아 드려요")

    # 키가 없으면 어떤 AI 기능도 쓸 수 없으므로 안내만 (값은 표시하지 않음, API 호출 없음)
    if ai_client.missing_config(("OPENROUTER_API_KEY",)):
        st.warning(ai_client.CONFIG_MESSAGE)
        st.stop()

    state = st.session_state
    rec.init_state(state)

    mode = st.radio("재료를 어떻게 알려 주실래요?", [MODE_PHOTO, MODE_MANUAL], horizontal=True, key="input_mode")
    if mode == MODE_PHOTO:
        render_photo_mode(state)
    else:
        render_manual_form(state, "manual_main", "재료를 쉼표로 적어 주세요")

    if render_handoff(state):
        render_step2(state)


main()
