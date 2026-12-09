# PDF 요약 AI

PDF를 올리면 서버에서 글자를 뽑아(pypdf) AI가 [일반 요약] 또는 [간단 요약]으로 정리해 주는 로컬 웹 앱입니다.
에이전트 5명 팀(PM → 백엔드·프론트엔드·AI 연동 → QA)이 함께 만들었습니다. 요구사항은 [PRD_PDF_Summary_App.md](PRD_PDF_Summary_App.md).

> ⚠️ 개인 정보가 들어 있는 PDF는 올리지 마세요. PDF에서 뽑은 글은 요약을 위해 AI 서비스로 전송됩니다.
> AI 요약은 틀릴 수 있어요. 중요한 내용은 원문을 꼭 확인하세요.

## 결과

PDF를 올리면 일반 요약 또는 간단 요약을 돌려주는 로컬 웹 앱(오프라인 테스트 67개 통과).

## AI를 어떻게 썼는지

에이전트 5명 팀이 만들었습니다. PDF 글자 추출은 서버의 pypdf가 하고, AI 호출은 서버만 합니다. 스캔·암호·손상 PDF는 AI를 부르지 않고 안내합니다.

## 기술 스택

Python, Flask, pypdf, OpenRouter(HTTP), HTML/JS

## 실행 방법

```bash
# 1) 공유 가상환경 (ai-dev-team/.venv) — 처음 한 번
cd ai-dev-team
python -m venv .venv
.venv\Scripts\python -m pip install -r pdf-summary\requirements.txt

# 2) .env 준비 — fridge-recipe-app 의 .env 를 복사 (OPENROUTER_API_KEY, TEXT_MODEL 사용)
cd pdf-summary
copy ..\..\fridge-recipe-app\.env .env

# 3) 서버 실행 → 브라우저에서 http://127.0.0.1:5001
..\.venv\Scripts\python server.py
```

## 테스트 방법 (오프라인, 테스트 안에서 만든 PDF + 가짜 AI 응답)

```bash
..\.venv\Scripts\python -m unittest test_server -v
```

## 동작 규칙

- PDF만, 10MB 이하. 글이 12,000자를 넘으면 앞부분만 요약하고 화면에 알립니다. 200쪽까지만 읽습니다.
- 글자가 없는 스캔 PDF·암호 PDF·손상 PDF는 AI를 부르지 않고 쉬운 안내를 보여 줍니다.
- 같은 PDF·같은 모드는 결과를 보관합니다(서버 메모리 50개, 브라우저 sessionStorage 20개). 실패한 결과는 보관하지 않아 바로 다시 시도할 수 있습니다.
- 429·5xx·시간 초과는 20초 뒤 한 번 다시 시도하고, 그래도 안 되면 "지금 AI가 바빠요. 잠시 후 다시 시도해 주세요."
- 업로드 파일은 디스크에 저장하지 않고, 로그에는 파일 이름·문서 내용·키·모델 이름을 남기지 않습니다.

| 파일 | 역할 |
|---|---|
| `index_pdf.html` | 화면. 브라우저는 `POST /api/summarize` 만 호출 |
| `server.py` | Flask 로컬 서버(127.0.0.1:5001). 업로드 검증, 자르기, 결과 캐시, 오류 문구 |
| `pdf_text.py` | pypdf 텍스트 추출, 스캔·암호·손상 판별 |
| `ai.py` | OpenRouter 호출(키·모델은 `.env`), 재시도, JSON 응답 검증 |
| `test_server.py` | 오프라인 테스트 67개 |

## 스크린샷

아직 캡처가 없습니다. 둘 위치: `ai-dev-team/pdf-summary/screenshots/`. 캡처 목록은 [SCREENSHOTS.md](../../SCREENSHOTS.md)를 보세요.
