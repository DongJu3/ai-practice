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
