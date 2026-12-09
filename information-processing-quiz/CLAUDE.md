# CLAUDE.md — information-processing-quiz

정보처리기사 필기 퀴즈. 빌드 없이 동작하는 HTML/CSS/JavaScript 웹 앱입니다. 서버·API 키가 필요 없습니다.

## 실행 방법

```bash
cd information-processing-quiz
python -m http.server 8000     # http://localhost:8000  (index.html 을 직접 열어도 됨)
```

## 구성

- `index.html`, `css/style.css`, `js/` (`app.js` 화면·메뉴, `quiz.js` 출제·채점, `questionManager.js` 문제 로드·통계, `storage.js` localStorage, `results.js` 순위·내보내기)
- `js/gameMode.js` 게임 모드 규칙(순수 함수, `node --test tests/gameMode.test.js`로 테스트)
- `data/questions.json` 문제 데이터, `data/results.json` 가상 플레이어 샘플
- 선생님 모드 명령어(`/teacher-dashboard` 등)와 `/quiz-*` 명령어는 저장소 루트 `.claude/commands/` 에 있다.

## 데이터 구조: questions.json

최상위는 `{"questions": [...]}` 입니다. 파일은 UTF-8 BOM으로 시작할 수 있습니다.

| 필드 | 타입 | 설명 |
|---|---|---|
| `id` | 정수 | 고유 번호 (중복 불가) |
| `year`, `round` | 정수 | 시험 연도, 회차 |
| `subject` | 문자열 | `소프트웨어 설계` / `소프트웨어 개발` / `데이터베이스 구축` / `프로그래밍 언어 활용` / `정보시스템 구축관리` |
| `questionNumber` | 정수 | 원본 시험 문제 번호 |
| `question` | 문자열 | 문제 |
| `choices` | 문자열 배열 | 보기 정확히 4개 |
| `answer` | 정수 | 정답 번호 1~4 (1부터 시작) |
| `difficulty` | 문자열 | `초급` / `중급` / `상급` |
| `explanation` | 문자열 | 해설 |
| `verified` | 불리언(선택) | `false` 이면 검수 필요. 없으면 검수된 것으로 본다 |

학습 기록은 브라우저 localStorage에 저장됩니다(프로필, 학습 기록, 오답노트). 기록 형식은 `README.md`의 results.json 절을 따릅니다.

## 규칙

- 기존 학습 기록·오답노트·순위 동작을 깨지 않는다. 기록에 새 필드를 추가해도 이전 기록(필드 없음)이 계속 읽혀야 한다.
- 화면에 넣는 문자열은 `textContent` 등으로 넣고 HTML로 해석하지 않는다.
- 파일을 고치기 전에 `data/questions.json`은 백업한다(`backup/`은 `.gitignore`).

## 교차 검증 가이드라인 (문제를 만들거나 고칠 때)

1. **출처 없는 정보는 만들지 않는다.** 근거를 댈 수 없는 사실·수치·연도·용어 정의를 지어내지 않는다. 확실하지 않으면 쓰지 않는다.
2. **최상급 표현('가장', '최초', '최대', '최소' 등)에는 기준을 명시한다.** 예: "가장 빠른" → "평균 탐색 시간 기준으로 가장 빠른". 기준이 없는 단정('항상', '반드시')도 같은 방식으로 다룬다.
3. **법령·표준·버전은 기준 연도와 버전을 적는다.** 예: "개인정보 보호법(2024년 시행 기준)", "ISO/IEC 25010(2011)".
4. **논란이 있는 내용은 정답을 확정하지 않는다.** 해당 문제는 `"verified": false` 로 두고 검수 대상으로 남긴다.
5. **새 문제는 `/quiz-check`를 통과해야 한다.** 통과하지 못하면 추가하지 않는다. 표현 점검은 `/quiz-validate`, 난이도·정답 위치 균형은 `/quiz-range` 로 확인한다.
