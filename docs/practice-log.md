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

## fridge-recipe-app: AI 호출 모듈 (2026-12-09)

### 요청

- 무료 모델은 429(요청 한도)가 걸릴 수 있다. 429나 일시적 오류가 나면 앱이 **20초 뒤 한 번만** 다시 시도하고, 그래도 실패하면 "지금 AI가 바빠요. 잠시 후 다시 시도해 주세요."라고 쉬운 한국어로 안내한다.
- 요청 본문, 응답 원문, 키는 로그에 남기지 않는다.
- 모델 이름은 코드에 직접 쓰지 않고 `.env`의 `IMAGE_MODEL`로만 읽는다.

### 결과

| 파일 | 내용 |
|------|------|
| `fridge-recipe-app/ai_client.py` | `recognize_ingredients(image_bytes, mime_type)` → 재료 이름 목록. 실패하면 `AIError`의 하위 예외가 나고, `e.user_message`에 화면용 문장이 들어 있다 |
| `fridge-recipe-app/test_ai_client.py` | 오프라인 단위 테스트 10개 (가짜 응답, 가짜 sleep, 임시 `.env`의 가짜 키). 네트워크·실제 키·실제 대기 없음. **10/10 통과** |

**429·재시도 규칙**

| 상황 | 동작 | 사용자 안내 |
|---|---|---|
| 첫 시도 성공 | 그대로 반환 | - |
| 429, 408, 500, 502, 503, 504, 시간 초과, 네트워크 오류, 200 응답 본문 안의 `error.code` 429/5xx | 20초 뒤 **한 번만** 다시 시도 | 두 번째도 실패하면 `AIBusyError`: "지금 AI가 바빠요. 잠시 후 다시 시도해 주세요." |
| 400, 401, 403, 404 (다시 해도 소용없음) | 재시도 안 함 | `AIRequestError`: "사진에서 재료를 알아보지 못했어요. 다른 사진으로 다시 시도해 주세요." |
| 응답이 비어 있음 | 재시도 안 함 | `AIRequestError` (같은 문장) |
| `.env`에 키나 `IMAGE_MODEL`이 없음 | API를 호출하지 않음 | `AIConfigError`: "AI 설정이 아직 준비되지 않았어요. 관리자에게 알려 주세요." |

- 로그(`fridge.ai`)에는 시도 번호, HTTP 상태 코드, 걸린 시간, 오류 종류, 비어 있는 설정 이름만 남긴다. 오류 응답의 본문은 읽지 않고 닫기 때문에 원문이 로그나 예외 메시지에 들어갈 수 없다.
- 모델 이름은 매 호출마다 `.env`의 `IMAGE_MODEL`에서 읽는다 (`.env`를 바꾸면 재시작 없이 반영). `max_tokens`는 600이다 (추론 모델 대응).

### 문제

1. **앱이 아직 없음**: "앱이 다시 시도한다"는 요청이었지만 `fridge-recipe-app`에는 README, `.env.example`, `test_api.py`뿐이었다.
2. **실제 API로 재시도를 확인하기 어려움**: 429를 일부러 만들 수 없고, 무료 한도를 소모하며, 매번 20초를 기다려야 한다.
3. **`.env` 경로 고정 버그**: `_config(path=ENV_PATH)`처럼 기본값을 함수 정의 시점에 정해 두어서, 테스트나 호출하는 쪽에서 다른 `.env`를 지정해도 반영되지 않았다.
4. **테스트 오탐**: "코드에 모델 이름이 없는지" 검사하는 정규식이 MIME 형식 `"image/jpeg"`를 모델 ID로 잘못 잡아 1개 테스트가 실패했다.

### 수정

1. 앱이 가져다 쓸 호출 모듈로 규칙을 구현했다. 화면은 `e.user_message`만 보여 주면 된다.
2. `_urlopen`과 `_sleep`을 모듈 변수로 두어 테스트에서 가짜로 바꿔 끼웠다. 확인한 것:
   - 429가 두 번이면 호출 2회, 대기 `[20]`이 정확히 한 번
   - 일시적 오류 8종은 재시도하고, 재시도하면 안 되는 오류 4종은 재시도하지 않음
   - 모든 경우 로그에 가짜 키, 응답 원문, 프롬프트, base64가 없음
3. 경로를 호출 시점에 읽도록 바꿨다 (`path or ENV_PATH`).
4. 검사에서 `image/…`, `application/…` 형식은 제외했다. 이후 10/10 통과.
- 참고: `test_api.py`는 연동 진단용 도구라서 규칙이 다르다 (10초·30초 재시도, 오류 원문 출력·키는 가림). 앱은 `ai_client.py`만 쓴다.
5. 커밋 전 점검에서 테스트용 가짜 키 `sk-or-test-…`가 키 형식 검색에 걸렸다. 진짜 키는 아니지만 OpenRouter 키 형식과 같아서 비밀 정보 스캐너(GitHub push protection 등)가 진짜 유출로 오인할 수 있다. `TEST-ONLY-NOT-A-REAL-KEY-0001`로 바꾸고, 테스트 10/10 통과와 재점검 0건을 확인했다.
