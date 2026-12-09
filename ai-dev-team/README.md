# ai-dev-team

여러 AI 에이전트가 역할을 나눠 함께 개발하는 팀 워크플로 실습 폴더입니다 (14강).

팀(`.claude/agents/`): product-manager-prd → backend-developer · frontend-developer → ai-integration-specialist → qa-engineer

| 앱 | 설명 | 실행 |
|---|---|---|
| [empathy-diary](empathy-diary/) | 한 줄 일기 → AI 감정 분석과 공감 메시지 | http://127.0.0.1:5000 |
| [pdf-summary](pdf-summary/) | PDF 업로드 → 일반/간단 요약 | http://127.0.0.1:5001 |

두 앱은 공유 가상환경 `ai-dev-team/.venv`(flask, pypdf)를 씁니다. 각 폴더의 README에 실행 방법이 있습니다.

## 결과

에이전트 5명 팀(PM, 백엔드, 프론트엔드, AI 연동, QA)이 만든 앱 2개: AI 공감 다이어리(5000)와 PDF 요약 AI(5001).

## AI를 어떻게 썼는지

`.claude/agents/`의 서브에이전트가 역할을 나눠 PRD → 서버·화면 → AI 연동 → QA 순으로 진행했습니다. 앱 안에서는 서버(`server.py`/`ai.py`)만 OpenRouter를 호출하며, 키와 모델은 `.env`에서만 읽습니다.

## 기술 스택

Python, Flask, pypdf(PDF 요약), OpenRouter(HTTP), HTML/JS

## 실행 방법

각 앱 폴더의 README 참고. 공통: `ai-dev-team/.venv` 가상환경, `cd empathy-diary` 또는 `cd pdf-summary` 후 `..\.venv\Scripts\python server.py`.

## 테스트 방법

각 앱 폴더에서 `..\.venv\Scripts\python -m unittest test_server -v` (공감 다이어리 28개, PDF 요약 67개, 오프라인).

## 스크린샷

아직 캡처가 없습니다. 둘 위치: `ai-dev-team/empathy-diary/screenshots/, ai-dev-team/pdf-summary/screenshots/`. 캡처 목록은 [SCREENSHOTS.md](../SCREENSHOTS.md)를 보세요.

## 상세 설명 (기존 내용)


