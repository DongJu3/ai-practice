# ai-practice 실습 기록

> 정보처리기사 퀴즈의 1~7단계 기록은 `information-processing-quiz/docs/practice-log.md`에 있다.

## fridge-recipe-app: OpenRouter 연동 테스트 (2026-12-09)

### 요청

- `fridge-recipe-app/.env` 틀 만들기 (`OPENROUTER_API_KEY`, `IMAGE_MODEL`, `TEXT_MODEL`, 값은 비움), 같은 내용의 `.env.example`
- `.env`는 깃에서 제외되고 `.env.example`은 제외되지 않는지 확인
- 사용자가 `.env`를 채운 뒤 `test_api.py`로 IMAGE_MODEL과 TEXT_MODEL을 각각 한 번씩 호출해 연동 테스트
- 기록·점검·커밋·푸시. **키 값은 읽거나 출력하지 않는다.**

### 결과

- `.env`는 `.gitignore:2:.env`로 제외되고, `.env.example`은 `.gitignore:4:!.env.example` 예외 규칙으로 포함된다 (`git check-ignore -v`로 확인).
- `test_api.py`의 동작:
  - 표준 라이브러리만 사용한다.
  - `.env`의 값은 "설정됨/비어 있음"으로만 표시한다.
  - TEXT_MODEL에는 "달걀과 양파로 만들 수 있는 요리" 질문을 보낸다 (max_tokens 60).
  - IMAGE_MODEL에는 코드로 만든 빨간 64×64 PNG를 보내고 색을 묻는다. "red"가 들어 있으면 내용까지 확인된 것으로 본다.
  - 응답이나 오류에 키 문자열이 있으면 `***`로 가린다.
- 설정된 모델: IMAGE_MODEL과 TEXT_MODEL 모두 `google/gemma-4-26b-a4b-it:free` (같은 무료 모델).
- 실행 결과 (총 3회):

  | 실행 | TEXT_MODEL | IMAGE_MODEL |
  |---|---|---|
  | 1 (재시도 없음) | 429 | 429 |
  | 2 (재시도 추가) | 429 (3번 시도) | **PASS**: 200, 2.7s, 응답 "Red", 입력 271 / 출력 1 토큰 |
  | 3 | **PASS**: 200, 1.1s, 응답 "계란 양파 볶음", 입력 23 / 출력 7 토큰 | 429 (3번 시도) |

  두 모델 모두 최소 한 번은 정상 응답했다. 키 인증(401 없음), 텍스트 응답, 이미지 입력 인식이 모두 확인되었다. 다만 한 번의 실행에서 둘 다 PASS한 적은 아직 없다.

### 문제

1. **HTTP 429 (요청 한도 초과)**: 오류 원문은 "temporarily rate-limited upstream", `limit_source: upstream_provider_shared_pool`이다. 무료 모델은 모든 사용자가 같이 쓰는 업스트림(Google AI Studio) 한도에 묶여 있어서, 키나 설정과 상관없이 일시적으로 거부된다.
2. 두 변수가 같은 무료 모델을 가리키므로 같은 한도를 함께 쓴다.
3. 키를 출력하지 않으면서도 키가 저장소에 들어가지 않았는지 확인해야 했다.

### 수정

1. 429일 때 10초·30초 뒤 최대 2번 다시 시도하도록 했다 (`Retry-After` 헤더가 있으면 그 값을 쓰되 최대 60초). 그래도 실패하면 그대로 FAIL로 보고한다. 공유 한도를 계속 두드리지 않도록 실행은 3회에서 멈췄다.
2. 모델 선택은 사용자가 정할 일이라 바꾸지 않았다. 안정적으로 테스트하려면 유료 모델을 쓰거나, 두 변수에 서로 다른 모델을 넣거나, OpenRouter에 자신의 제공자 키를 등록(BYOK)하는 방법이 있다.
3. 점검 결과:
   - 스크립트가 `.env`의 키를 메모리에서만 읽어 추적·추가 예정 파일 75개와 바이트 단위로 비교했다. 키가 들어 있는 파일은 0개이며, 개수만 출력하고 키 값은 출력하지 않았다.
   - `.env`는 추적되지 않는다.
   - `.env.example`의 값은 모두 비어 있다.
   - 알려진 키 형식(`sk-or-…`, `Bearer …`) 검색 결과도 0건이다.

## fridge-recipe-app: TEXT 모델 교체 후 재확인 (2026-12-09)

### 요청

사용자가 TEXT_MODEL을 바꾼 뒤, TEXT 모델만 다시 확인한다 (IMAGE 모델은 호출하지 않음).

### 결과

- 새 TEXT_MODEL: `meta/muse-ember-1.1:free`
- 처음 실행: HTTP 200, 0.9초였지만 **응답이 비어 FAIL** (`finish=length`, 출력 60토큰)
- 토큰 한도를 60에서 600으로 올린 뒤: **PASS** (HTTP 200, 1.3초, 응답 "양파달걀볶음", 입력 31 / 출력 291토큰, `finish=stop`)

### 문제

- 응답은 200으로 왔는데 `content`가 비어 있었다. 종료 이유는 `finish=length`였고, 출력 토큰이 한도와 같은 60개였다.

### 원인

- 이 모델은 답을 쓰기 전에 내부적으로 생각하는 **추론(reasoning) 모델**이다.
- 진단 결과(응답의 필드 이름과 길이만 확인, 내용과 키는 출력하지 않음): 응답에 `reasoning_details`가 있었다. `max_tokens=60`에서는 60토큰을 모두 생각에 쓰고 `content`가 비어 있었다(`None`). `max_tokens=600`에서는 177토큰을 쓰고 `finish=stop`으로 답("양파 달걀볶음")을 냈다.
- 모델 문제가 아니라 테스트의 토큰 한도(60)가 추론 모델에 비해 너무 작았던 것이다.

### 수정 (`test_api.py`)

1. `TEXT_MAX_TOKENS = 600` 상수를 두고, 텍스트 테스트의 `max_tokens`를 60에서 600으로 올렸다.
2. 응답이 비었고 `finish=length`이면 "추론 모델이 max_tokens를 생각에 모두 써서 답이 비었을 수 있음 (max_tokens를 늘릴 것)"이라는 안내를 출력한다.
3. `--only text` / `--only image` 옵션을 추가해 한 모델만 호출할 수 있게 했다 (옵션이 없으면 둘 다).
4. `--no-retry` 옵션을 추가했다. 지정하면 429가 나도 다시 시도하지 않고 모델마다 정확히 한 번만 호출한다.
5. 앞으로 레시피 생성 코드에서도 이 모델은 생각에 토큰을 쓰므로, 토큰 한도를 넉넉히 잡아야 한다.

## fridge-recipe-app: IMAGE 모델 단독 테스트 (2026-12-09)

- 실행: `python fridge-recipe-app/test_api.py --only image --no-retry` (호출 1회, 반복 없음)
- 이미지: 스크립트가 만든 가상 이미지(빨간 64×64 PNG). 냉장고 사진은 아직 받지 않았다.
- 모델: `google/gemma-4-26b-a4b-it:free`
- 결과: **FAIL**, HTTP 429 (0.4초). 오류 원문: "Provider returned error … google/gemma-4-26b-a4b-it:free is temporarily rate-limited upstream. Please retry shortly, or add your own provider key to use your own limits"
- 판단: 요청대로 다시 시도하지 않았다. 원인은 앞선 테스트와 같은 업스트림 공유 한도이며, 키나 설정 오류는 아니다. 같은 모델은 이전 실행 2에서 HTTP 200으로 "Red"라고 답해 정상 동작한 적이 있다.
