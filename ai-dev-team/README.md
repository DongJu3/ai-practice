# ai-dev-team

여러 AI 에이전트가 역할을 나눠 함께 개발하는 팀 워크플로 실습 폴더입니다 (14강).

팀(`.claude/agents/`): product-manager-prd → backend-developer · frontend-developer → ai-integration-specialist → qa-engineer

| 앱 | 설명 | 실행 |
|---|---|---|
| [empathy-diary](empathy-diary/) | 한 줄 일기 → AI 감정 분석과 공감 메시지 | http://127.0.0.1:5000 |
| [pdf-summary](pdf-summary/) | PDF 업로드 → 일반/간단 요약 | http://127.0.0.1:5001 |

두 앱은 공유 가상환경 `ai-dev-team/.venv`(flask, pypdf)를 씁니다. 각 폴더의 README에 실행 방법이 있습니다.
