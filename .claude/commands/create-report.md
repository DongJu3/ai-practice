---
description: (선생님 모드) 플레이어별 점수·정답률·등급 보고서를 만든다. 등급은 플레이어 간 상대평가 (평균 점수 순위의 상위 20%씩 A/B/C/D/F). 인자 html 을 주면 teacher_report.html 도 생성.
argument-hint: [html]
allowed-tools: Read, Glob, Bash(python .claude/scripts/teacher_report.py:*)
---

# /create-report — 플레이어별 성적 보고서

인자: `$1` (`html`이면 HTML 파일도 만든다)

## 규칙
- 읽는 파일: `information-processing-quiz/data/results.json`, `data/results-*.json`
- 쓰는 파일: `$1`이 `html`일 때만 `information-processing-quiz/teacher_report.html` 하나
- 등급은 **플레이어 간 상대평가(상위 비율 기준)**다. 점수 구간(절대평가)으로 바꾸거나 비율을 임의로 조정하지 않는다.
  1. 플레이어를 평균 점수(각 회차 점수의 평균) 순으로 정렬한다 (같으면 정답률 → 풀이 횟수).
  2. i번째 플레이어(0부터)의 상위 백분위 = (i + 0.5) / 플레이어 수 × 100 (중간 순위 백분위)
  3. 백분위로 등급을 정한다:

     | 등급 | A | B | C | D | F |
     |---|---|---|---|---|---|
     | 상위 비율 | 0~20% | 20~40% | 40~60% | 60~80% | 80~100% |

  4. 동점(평균 점수가 소수 첫째 자리까지 같음)인 플레이어는 그 자리들의 백분위 평균을 함께 써서 같은 등급을 받는다.
  - 플레이어가 5명보다 적으면 모든 등급이 나올 수는 없다 (예: 3명 → A, C, F / 1명 → C). 보고서에도 이 점을 적는다.
  - 상대평가는 실력의 절대 수준이 아니라 **이 집단 안의 위치**다. 점수가 모두 높아도 F가 생길 수 있음을 함께 밝힌다.

- 보고서의 숫자는 스크립트 출력 그대로 쓴다. 의견은 데이터에 있는 사실(점수, 추이, 과목 정답률)로만 쓴다.

## 단계
1. `python .claude/scripts/teacher_report.py collect` → `PASS collect` 확인 (아니면 중단·보고)
2. `python .claude/scripts/teacher_report.py report` → `PASS report` 확인 (아니면 중단·보고)
3. `$1`이 `html`이면 `python .claude/scripts/teacher_report.py html` → `PASS html` 확인 후 Read로 파일 앞부분을 열어 생성 여부를 확인한다.
4. 보고서(Markdown)를 그대로 보여 준다. 표의 열은 순위, 닉네임, 등급, 상위 비율, 평균 점수, 최고 점수, 정답률, 풀이 횟수, 푼 문제 수이고, 등급 분포와 플레이어별 의견, 데이터 참고가 이어진다.
   순위는 등급 기준과 같은 평균 점수 순이며, 최고 점수 순인 앱 리더보드와 다를 수 있다는 점을 함께 적는다.
