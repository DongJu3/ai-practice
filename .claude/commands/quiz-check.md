---
description: questions.json의 모든 문제를 검증한다 (필드, 보기, 정답 범위, 중복, 정답 의심). 파일은 고치지 않는다.
allowed-tools: Read, Glob, Bash(python:*)
---

# /quiz-check — 문제 데이터 검증 (읽기 전용)

## 규칙
- 작업 대상은 `information-processing-quiz/data/` 안의 파일뿐이다. 다른 경로는 읽지도 쓰지도 않는다.
- **이 명령은 어떤 파일도 수정하지 않는다.** 문제를 발견해도 고치지 말고 보고만 한다.
- 스크립트가 필요하면 표준 출력으로만 결과를 내고, 파일을 새로 만들지 않는다.

## 1단계: 파일 구조 먼저 확인
1. Glob으로 `information-processing-quiz/data/*` 목록을 확인한다.
2. `information-processing-quiz/data/questions.json`을 Read로 연다.
   - 파일은 UTF-8 BOM으로 시작할 수 있다 (Python은 `encoding="utf-8-sig"`).
   - 최상위는 `{"questions": [...]}` 객체다. 구조가 다르면 거기서 멈추고 실제 구조를 보고한다.
3. 문제 1개의 실제 필드 목록을 확인한 뒤 검사를 시작한다.

## 2단계: 구조 검사 (모든 문제)
문제마다 아래를 검사한다. 필요하면 `python -c` 한 번으로 기계적 검사를 돌려도 된다.

| 검사 | 기준 |
|------|------|
| 필수 필드 | `id`, `year`, `round`, `subject`, `questionNumber`, `question`, `choices`, `answer`, `explanation`, `difficulty`가 모두 있고 비어 있지 않음 |
| 타입 | `id`, `year`, `round`, `questionNumber`, `answer`는 정수 / `question`, `explanation`, `subject`, `difficulty`는 문자열 / `choices`는 배열 |
| 보기 개수 | `choices`가 정확히 4개, 각 보기가 빈 문자열이 아님, 한 문제 안에 같은 보기 없음 |
| 정답 범위 | `answer`가 1~4 (1부터 시작하는 번호) |
| 과목명 | `소프트웨어 설계`, `소프트웨어 개발`, `데이터베이스 구축`, `프로그래밍 언어 활용`, `정보시스템 구축관리` 중 하나 |
| 난이도 | `초급`, `중급`, `상급` 중 하나 |
| id 중복 | 같은 `id`가 두 번 이상 나오지 않음 |
| 문제 중복 | 공백·문장부호를 없앤 `question` 문장이 같은 문제, 또는 같은 문제를 표현만 바꾼 것으로 보이는 문제 (후자는 "중복 의심"으로 구분) |
| verified | `"verified": false`인 문제는 오류가 아니라 "검수 필요" 목록에 따로 표시 |

## 3단계: 정답 검토 (내용 검사)
문제마다 `question`, `choices`, `answer`, `explanation`을 읽고 정보처리기사 지식으로 판단한다.
- 정답 보기(`choices[answer-1]`)가 실제로 맞는지
- 다른 보기도 정답이 될 수 있는지 (복수 정답)
- `explanation`이 정답 보기와 모순되지 않는지
- "~이 아닌 것은?" 같은 부정형 문제에서 정답 방향이 뒤집히지 않았는지

확실하지 않으면 정답이라고 단정하지 말고 "의심" 수준으로만 적는다. 근거 없이 오류라고 쓰지 않는다.

## 4단계: 보고 형식
```
## questions.json 검증 결과
- 파일: information-processing-quiz/data/questions.json
- 전체 문제: N개 / 구조 오류: N건 / 중복: N건 / 정답 의심: N건 / 검수 필요(verified=false): N개

### 구조 오류
| id | 항목 | 내용 |

### 중복 / 중복 의심
| id들 | 이유 |

### 정답이 의심되는 문제
| id | 현재 정답 | 의심 이유 | 다른 후보 |

### 검수 필요 (verified: false)
| id | 과목 | 문제 |
```
문제가 없는 항목은 "없음"으로 적는다. 마지막에 "파일은 수정하지 않았습니다."라고 밝힌다.
