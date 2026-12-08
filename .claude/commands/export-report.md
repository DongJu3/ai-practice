---
description: (선생님 모드) teacher_report.html 의 표를 읽어 report_detailed.csv 로 저장한다 (플레이어당 한 줄 + 반 전체).
allowed-tools: Read, Glob, Bash(python .claude/scripts/export_report.py:*)
---

# /export-report — 보고서 CSV 내보내기

## 규칙
- 읽는 파일: `information-processing-quiz/teacher_report.html` 하나 (data 파일을 다시 계산하지 않고, **보고서에 실린 값 그대로** 옮긴다)
- 쓰는 파일: `information-processing-quiz/report_detailed.csv` 하나 (실행할 때마다 덮어씀)
- 값을 고치거나 새로 계산하지 않는다. HTML에 없는 값은 CSV에도 넣지 않는다.

## 단계
1. Glob으로 `information-processing-quiz/teacher_report.html`이 있는지 확인한다.
   없으면 "먼저 `/create-report html` 또는 `/teacher-dashboard`를 실행하세요"라고 안내하고 멈춘다.
2. Read로 HTML 앞부분을 열어 생성 시각과 `id="players-table"`, `id="subjects-table"` 표가 있는지 확인한다.
3. `python .claude/scripts/export_report.py`
   - 마지막 줄이 `PASS export`가 아니면 멈추고 오류를 그대로 보고한다.
   - 스크립트는 두 표를 닉네임으로 합치고, 저장한 CSV를 다시 읽어 내용이 같은지 검증한다.
4. Read로 `information-processing-quiz/report_detailed.csv`를 열어 첫 몇 줄을 보여 준다.

## CSV 형식
- 인코딩 UTF-8 (BOM 포함, 엑셀에서 한글이 깨지지 않음), 쉼표 구분, 첫 줄은 머리글
- 열: 순위, 닉네임, 등급, 상위 비율(%), 평균 점수, 최고 점수, 정답률(%), 풀이 횟수, 푼 문제, 반 평균 대비, 첫→마지막, 강점 과목, 약점 과목, 정답률_<과목> × 5
  - `%`가 붙은 열은 숫자만 남기고 머리글에 `(%)`를 붙인다. `-`(값 없음)는 빈 칸으로 둔다.
- 마지막 줄은 `반 전체`이며 과목별 정답률 열만 채운다.
