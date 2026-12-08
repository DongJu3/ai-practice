---
description: 하루치 문제 업데이트를 한 번에 처리한다 (구조 파악 → 분포 → 결손 → 중복 → 생성·검증 → 백업·반영 → 리포트). 단계마다 검증하고 실패하면 즉시 중단한다.
argument-hint: [추가할 문제 수 1~5, 기본 1]
allowed-tools: Read, Glob, Bash(python .claude/scripts/quiz_daily.py:*)
---

# /quiz-daily — 하루치 업데이트 통합 명령

추가할 문제 수: `$1` (비어 있으면 1, 1~5만 허용). 아래에서 `N`은 이 값이다.

## 공통 규칙
- 다루는 파일: `information-processing-quiz/data/` 안의 파일과 `information-processing-quiz/backup/` 뿐이다.
  `questions.json`을 실제로 수정하는 것은 6단계의 `apply` 스크립트 하나뿐이며, 직접 편집하지 않는다.
- 모든 단계는 도우미 스크립트 `python .claude/scripts/quiz_daily.py <단계>`로 검증한다 (저장소 루트에서 실행).
  출력 마지막 줄이 `PASS stepN`이 아니면(`FAIL stepN: ...` 또는 오류) **즉시 멈추고** 다음 단계로 가지 않는다.
  그때는 실패한 단계, 출력된 오류 원문, 파일이 바뀌었는지 여부를 보고하고 끝낸다. 스스로 데이터를 고치려 하지 않는다.
- 한 단계씩 실행하고 결과를 확인한 뒤 다음 단계로 간다. 여러 단계를 한 명령으로 묶지 않는다.
- **할루시네이션 금지**: 새 문제는 정보처리기사 필기 범위의 널리 확립된 개념(교과서·표준 정의)으로만 만든다.
  기출 회차·출처·통계·인용을 지어내지 않는다. 확신이 없으면 그 개념을 버리고 다른 개념을 고르며,
  끝내 확신할 개념이 없으면 5단계에서 멈추고 그렇게 보고한다.

## 1단계: 퀴즈 데이터 구조 파악
1. Glob으로 `information-processing-quiz/data/*`를 확인한다.
2. `python .claude/scripts/quiz_daily.py structure`
   - 파일 목록·크기, BOM/CRLF, 문제 수, 필드 순서, 들여쓰기 서식을 확인한다.
3. Read로 `information-processing-quiz/data/questions.json`의 마지막 문제를 직접 보고 필드 순서와 값의 모양을 확인한다.

## 2단계: 문항 수·분포 확인
`python .claude/scripts/quiz_daily.py check`
- 과목·난이도·정답 번호 분포, χ², verified=false 수를 확인한다.
- 기존 데이터에 형식 오류가 있으면 FAIL이다. 오류가 있는 데이터에는 추가하지 않는다.

## 3단계: 과목별 결손 파악
`python .claude/scripts/quiz_daily.py plan N`
- 문제 수가 가장 많은 과목을 기준으로 과목별 결손을 계산하고, 오늘 추가할 N개 슬롯(과목/난이도/정답 번호)을 정한다.
  - 과목: 결손이 큰 과목부터 (같으면 정해진 과목 순서)
  - 난이도: 그 과목 안에서 목표 비율(초급 40%, 중급 40%, 상급 20%)보다 가장 부족한 난이도
  - 정답 번호: 전체에서 가장 적게 쓰인 번호 (보기 편향 완화)
- 이 계획을 그대로 따른다. 임의로 바꾸지 않는다.

## 4단계: 추가 전 중복 체크
계획에 나온 과목마다 `python .claude/scripts/quiz_daily.py dupes "과목명"`
- 그 과목의 기존 문제와 정답 개념을 확인하고, **겹치지 않는 개념**을 고른다.
- 고른 개념, 기존 문제들과 다른 이유를 한 줄씩 적어 둔다.

## 5단계: 새 문제 생성 후 형식·규칙 검증
1. 슬롯마다 문제 1개를 작성한다.
   - 필드와 순서는 1단계에서 본 기존 순서 그대로, 마지막에 `"verified": false`.
   - `id` = 기존 최대 id + 1 (여러 개면 1씩 증가), `questionNumber`도 같은 방식.
   - `year` = 오늘 연도, `round` = `0` (기출이 아닌 직접 작성 문제), `subject`·`difficulty`·`answer` = 계획 값.
   - 보기 4개, 정답 하나만 맞고 나머지는 분명히 틀림, `explanation`에 정답 근거.
2. 내용 자체 검토 (스크립트가 못 하는 부분): 슬롯마다 아래를 확인하고 결과를 적는다.
   - 정답 보기가 확립된 정의와 일치하는가 / 다른 보기가 정답이 될 여지는 없는가 / 해설이 정답과 모순되지 않는가
   - 하나라도 확신이 없으면 그 문제를 버리고 다른 개념으로 다시 쓴다.
3. 형식·규칙 검증 (후보를 JSON 배열로 넘긴다):
   ```
   python .claude/scripts/quiz_daily.py validate N <<'EOF'
   [ { ...후보1... } ]
   EOF
   ```
   - 필드·순서·타입, 보기 4개, answer 범위, 계획 일치, id 연속, 기존·후보끼리 문장 유사도(0.85 이상 실패), 같은 과목 같은 정답 보기(실패)를 검사한다.
   - `WARN`이 나오면 이유를 확인하고 리포트에 적는다 (유사도 0.6~0.85는 개념이 정말 다른지 설명).
   - 실패하면 고쳐서 다시 검증하는 것은 **최대 2번**까지만. 그래도 실패하면 멈추고 보고한다.
   - 통과하면 `BACKUP_DIR <경로>`가 출력되고, 후보가 그 폴더의 `new-questions.json`에 저장된다. 이 시점까지 `questions.json`은 그대로다.

## 6단계: 전체 데이터 백업 후 반영
`python .claude/scripts/quiz_daily.py apply <BACKUP_DIR>`
- `data/` 전체를 `information-processing-quiz/backup/<날짜>/data/`로 복사하고 sha256으로 확인한 **뒤에** 반영한다
  (같은 날 두 번째 실행이면 `<날짜>_2`, `_3` … 폴더).
- 기존 서식(BOM, CRLF, 들여쓰기)을 유지한 채 배열 끝에 끼워 넣고, 다시 읽어서 확인한다:
  기존 문제 불변, 추가분이 검증한 후보와 같음, 전체 형식 오류 없음, BOM/줄바꿈 유지.
- 하나라도 실패하면 백업에서 `questions.json`을 자동 복원하고 FAIL을 낸다.
- 5단계 뒤에 파일이 바뀌었거나 이미 반영한 폴더면 실행을 거부한다.

## 7단계: 결과 리포트 출력
1. `python .claude/scripts/quiz_daily.py report <BACKUP_DIR>`
2. 스크립트 출력에 아래를 더해 사용자에게 보고한다:
   - 단계별 PASS/FAIL 요약 (1~7)
   - 추가한 문제 전체(JSON), 고른 개념과 정답 근거, 5단계 내용 검토 결과, WARN과 그 판단
   - 백업 위치, 복원 방법: `backup/<날짜>/data/questions.json`을 `data/questions.json`에 복사
   - "새 문제는 verified: false 상태이므로 사람이 검수한 뒤 true로 바꾸세요. `/quiz-check`로 다시 검증할 수 있습니다."
