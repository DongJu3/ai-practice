"""냉장고를 부탁해 — Step 1: 냉장고 사진 업로드 → 재료 인식 → 목록 표시

실행:  cd fridge-recipe-app  →  streamlit run app.py
재료 인식은 ai_client.recognize_ingredients() 를 그대로 쓴다 (PRD_step1.md).
"""

import streamlit as st

import ai_client
import recognition as rec

st.set_page_config(page_title="냉장고를 부탁해", page_icon="🧊")
st.title("🧊 냉장고를 부탁해")
st.caption("냉장고 사진을 올리면 재료를 찾아 드려요")

# F1-8: 설정이 비어 있으면 업로드 대신 안내만 (값은 표시하지 않음, API 호출 없음)
if ai_client.missing_config():
    st.warning(ai_client.CONFIG_MESSAGE)
    st.stop()

state = st.session_state
rec.init_state(state)

# F1-1: 업로드 (형식·크기는 아래 check_upload 로 한 번 더 확인)
uploaded = st.file_uploader(
    f"사진 올리기 (JPG/PNG, {rec.MAX_UPLOAD_MB}MB 이하)",
    type=list(rec.ALLOWED_EXTENSIONS),
    accept_multiple_files=False,
)

if uploaded is None:
    rec.sync_photo(state, None)
    st.info("냉장고 문을 열고 안쪽이 잘 보이게 찍은 사진을 올려 주세요.")
    st.stop()

image_bytes = uploaded.getvalue()
mime_type, upload_error = rec.check_upload(uploaded.name, image_bytes)
if upload_error:
    rec.sync_photo(state, None)
    st.warning(upload_error)
    st.stop()

photo_id = rec.fingerprint(image_bytes)
rec.sync_photo(state, photo_id)  # 사진이 바뀌면 이전 결과 초기화

# F1-2: 미리보기
st.image(image_bytes, width="stretch")

# F1-3/F1-4: 버튼은 결과가 있거나 인식 중이면 비활성 (같은 사진 중복 호출 방지)
st.button(
    "🔍 재료 찾기",
    type="primary",
    disabled=rec.button_disabled(state, photo_id),
    on_click=rec.request_recognition,
    args=(state, photo_id),
)

# F1-7: 버튼을 누른 그 실행에서만 한 번 호출. 이후 다시 그릴 때는 보관된 결과를 쓴다
if rec.needs_call(state):
    with st.spinner(rec.SPINNER_TEXT):
        rec.run_pending(state, image_bytes, mime_type, ai_client.recognize_ingredients)
    st.rerun()  # 버튼 상태(비활성)와 결과를 새로 그린다

# F1-5/F1-6: 결과 또는 안내
error = state["error"]
result = rec.result_for(state, photo_id)
if error and error["photo_id"] == photo_id:
    st.warning(error["message"])
elif result is not None:
    if result["ingredients"]:
        st.success(rec.summary_text(result["ingredients"]))
        st.markdown("\n".join(f"{i}. {rec.escape_md(name)}" for i, name in enumerate(result["ingredients"], 1)))
    else:
        st.info(result["message"])
