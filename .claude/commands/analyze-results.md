---
description: (선생님 모드) 수집한 플레이어 결과를 분석·비교한다 (반 평균 대비, 추이, 과목별·난이도별 정답률, 강점/약점). 읽기 전용.
allowed-tools: Read, Glob, Bash(python .claude/scripts/teacher_report.py:*)
---

# /analyze-results — 플레이어 분석·비교 (읽기 전용)

## 규칙
- `/collect-results`와 같은 파일만 읽고, 어떤 파일도 수정하지 않는다.
- 숫자는 스크립트 출력만 사용한다. 계산하지 않은 숫자나 데이터에 없는 원인(공부 시간, 태도 등)을 지어내지 않는다.

## 단계
1. `python .claude/scripts/teacher_report.py collect` → `PASS collect`가 아니면 멈추고 보고한다.
2. `python .claude/scripts/teacher_report.py analyze` → `PASS analyze`가 아니면 멈추고 보고한다.
3. 출력 표를 보여 주고, 아래를 3~6줄로 해석한다 (모두 표의 숫자에 근거).
   - 반 평균·중앙값과 상위/하위 플레이어
   - 성장 폭이 큰 플레이어 (첫→마지막, 최근 3회 평균)
   - 반 전체 약점 과목과 난이도별 차이
   - 기록 수가 1~2회뿐인 플레이어는 "표본이 적어 판단 보류"로 표시

분석 항목:
- 플레이어별: 평균·최고·최저 점수, 반 평균 대비, 최근 3회 평균, 첫 회→마지막 회 변화, 강점/약점 과목(과목이 2개 이상 기록된 경우)
- 과목별 정답률: 플레이어 × 과목 표와 반 전체
- 난이도별 정답률: 반 전체 (기록에 `difficultyScores`가 있는 경우)
