"""냉장고를 부탁해 — 재료 준비 화면

실행:  cd fridge-recipe-app  →  streamlit run app.py
- Step 1: 냉장고 사진 → ai_client.recognize_ingredients() → 재료 목록
- 대체 경로: 사진 인식이 실패하거나 재료가 없으면 바로 직접 입력, 또는 처음부터 "사진 없이 직접 입력"
두 경로 모두 같은 목록 형식(state["ingredients"])으로 다음 단계에 넘긴다.
"""

import streamlit as st

import ai_client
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
        return
    st.divider()
    st.subheader(f"🧺 {rec.SOURCE_LABEL.get(state['ingredients_source'], '재료')} ({len(items)}개)")
    st.markdown("\n".join(f"{i}. {rec.escape_md(name)}" for i, name in enumerate(items, 1)))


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

    render_handoff(state)


main()
