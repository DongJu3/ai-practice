# fridge-recipe-app

냉장고에 있는 재료로 만들 수 있는 레시피를 추천하는 앱 실습 폴더입니다 (준비 중).

## API 설정과 연동 테스트

1. `.env.example`을 `.env`로 복사하고 값을 채운다 (`.env`는 깃에서 제외됨).
   - `OPENROUTER_API_KEY`: OpenRouter API 키
   - `IMAGE_MODEL`: 이미지 인식 모델 ID
   - `TEXT_MODEL`: 텍스트(레시피) 생성 모델 ID
2. `python fridge-recipe-app/test_api.py`
   - TEXT_MODEL에 짧은 질문 1번, IMAGE_MODEL에 빨간 정사각형 이미지 1번을 보내고 PASS/FAIL을 출력한다.
   - 키 값은 출력하지 않는다. 표준 라이브러리만 사용한다.
   - 무료(`:free`) 모델은 공유 한도 때문에 HTTP 429가 자주 나며, 스크립트가 10초·30초 뒤 최대 2번 다시 시도한다.

## 앱 실행 (사진 또는 직접 입력 → 재료 확인 → 레시피 → 저장·대시보드)

> ⚠️ 로컬 프로토타입: 데이터는 세션 메모리에만 있어 새로고침하면 사라질 수 있어요.
> 데모 계정 `demo1`/`demo1234`, `demo2`/`demo5678` 은 공개 정보이며 실제 인증이 아니에요.

```bash
cd fridge-recipe-app
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py              # http://localhost:8501
```

오프라인 테스트 (네트워크·실제 키 사용 안 함):

```bash
.venv\Scripts\python -m unittest test_recognition test_recipe_flow test_accounts test_ai_client test_app -v
```

| 파일 | 역할 |
|---|---|
| `app.py` | Streamlit 화면 (업로드 → 미리보기 → [재료 찾기] → 목록) |
| `accounts.py` | Step 3 로직: 데모 계정(실제 인증 아님), 프로필, 저장한 레시피(최대 50개), 통계 |
| `recipe_flow.py` | Step 2 화면 로직: 재료·옵션 검사, 버튼을 눌렀을 때만 레시피 생성, 결과 보관, 알레르기 경고 |
| `recognition.py` | 화면 로직: 업로드 검사, 사진 지문으로 결과 보관(다시 그릴 때 재호출 없음), 오류 안내 |
| `ai_client.py` | AI 호출 (재시도·안내 규칙). 재료 인식 `recognize_ingredients()`(IMAGE_MODEL), 레시피 `generate_recipe()`(TEXT_MODEL, 2000토큰, 60초) |
| `.streamlit/config.toml` | 업로드 5MB 제한, 사용 통계 전송 끔, 브라우저에 오류 상세 숨김 |
| `PRD_step1~3.md` | 단계별 요구사항 |
