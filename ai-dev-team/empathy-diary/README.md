# AI 공감 다이어리

오늘 있었던 일을 한 줄 쓰면 AI가 감정을 알아보고 공감·위로의 말을 건네는 로컬 웹 앱입니다.
에이전트 5명 팀(PM → 백엔드·프론트엔드·AI 연동 → QA)이 함께 만들었습니다. 요구사항은 [PRD.md](PRD.md).

> ⚠️ 실제 개인 일기는 입력하지 마세요. 입력한 내용은 AI 서비스로 전송됩니다.
> AI의 답은 참고용이며 전문 상담을 대신하지 않아요.

## 결과

한 줄 일기를 쓰면 AI가 감정을 분석하고 공감·위로 메시지를 돌려주는 로컬 웹 앱(오프라인 테스트 28개 통과).

## AI를 어떻게 썼는지

에이전트 5명 팀이 만들었습니다(PM이 PRD 작성 → 백엔드·프론트엔드 → AI 연동 → QA). 앱이 실행될 때는 서버가 OpenRouter를 부르고, 브라우저는 `POST /api/analyze`만 호출합니다.

## 기술 스택

Python, Flask, OpenRouter(HTTP), HTML/JS, localStorage

## 실행 방법

```bash
# 1) 공유 가상환경 (ai-dev-team/.venv) 준비 — 처음 한 번
cd ai-dev-team
python -m venv .venv
.venv\Scripts\python -m pip install -r empathy-diary\requirements.txt

# 2) .env 준비 — fridge-recipe-app 의 .env 를 복사 (OPENROUTER_API_KEY, TEXT_MODEL 사용)
cd empathy-diary
copy ..\..\fridge-recipe-app\.env .env

# 3) 서버 실행 → 브라우저에서 http://127.0.0.1:5000
..\.venv\Scripts\python server.py
```

## 테스트 방법 (오프라인, 가짜 AI 응답)

```bash
..\.venv\Scripts\python -m unittest test_server -v
```

## 파일

| 파일 | 역할 |
|---|---|
| `index.html` | 화면. 브라우저는 `POST /api/analyze` 만 호출. 일기는 브라우저 localStorage(`empathyDiary.entries`)에 시간순 저장 |
| `server.py` | Flask 로컬 서버(127.0.0.1). 입력 검증(빈 입력, 500자), 오류를 쉬운 문구로 변환 |
| `ai.py` | OpenRouter 호출. 키·모델은 `.env` 에서만, 429/5xx/시간 초과는 20초 뒤 1회 재시도, JSON 응답 검증 |
| `test_server.py` | 오프라인 테스트 28개 |
| `.env.example` | 설정 예시 (값은 비워 둠) |

## 스크린샷

아직 캡처가 없습니다. 둘 위치: `ai-dev-team/empathy-diary/screenshots/`. 캡처 목록은 [SCREENSHOTS.md](../../SCREENSHOTS.md)를 보세요.
