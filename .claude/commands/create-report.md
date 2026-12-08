---
description: (선생님 모드) 플레이어별 점수·정답률·등급 보고서를 만든다. 등급은 평균 점수 기준 절대평가 (A 90 / B 80 / C 70 / D 60 / F 60 미만). 인자 html 을 주면 teacher_report.html 도 생성.
argument-hint: [html]
allowed-tools: Read, Glob, Bash(python .claude/scripts/teacher_report.py:*)
---

# /create-report — 플레이어별 성적 보고서

인자: `$1` (`html`이면 HTML 파일도 만든다)

## 규칙
- 읽는 파일: `information-processing-quiz/data/results.json`, `data/results-*.json`
- 쓰는 파일: `$1`이 `html`일 때만 `information-processing-quiz/teacher_report.html` 하나
- 등급은 **평균 점수(각 회차 점수의 평균) 기준 절대평가**다. 상대평가로 바꾸거나 기준을 임의로 조정하지 않는다.

  | 등급 | A | B | C | D | F |
  |---|---|---|---|---|---|
  | 평균 점수 | 90 이상 | 80 이상 | 70 이상 | 60 이상 | 60 미만 |

- 보고서의 숫자는 스크립트 출력 그대로 쓴다. 의견은 데이터에 있는 사실(점수, 추이, 과목 정답률)로만 쓴다.

## 단계
1. `python .claude/scripts/teacher_report.py collect` → `PASS collect` 확인 (아니면 중단·보고)
2. `python .claude/scripts/teacher_report.py report` → `PASS report` 확인 (아니면 중단·보고)
3. `$1`이 `html`이면 `python .claude/scripts/teacher_report.py html` → `PASS html` 확인 후 Read로 파일 앞부분을 열어 생성 여부를 확인한다.
4. 보고서(Markdown)를 그대로 보여 준다. 표의 열은 순위, 닉네임, 등급, 평균 점수, 최고 점수, 정답률, 풀이 횟수, 푼 문제 수이고, 등급 분포와 플레이어별 의견, 데이터 참고가 이어진다.
   순위는 등급 기준과 같은 평균 점수 순이며, 최고 점수 순인 앱 리더보드와 다를 수 있다는 점을 함께 적는다.
