# CLAUDE.md — ai-practice

AI와 웹 기술을 학습하는 실습 프로젝트 모음 저장소입니다. 프로젝트마다 독립적으로 실행됩니다.
GitHub: `DongJu3/ai-practice` (기본 브랜치 `main`).

## 폴더 목록

| 폴더 | 내용 |
|---|---|
| `information-processing-quiz/` | 정보처리기사 필기 퀴즈 (HTML/CSS/JS). 자체 `CLAUDE.md` 있음 |
| `handwriting-recognition/` | 손글씨 숫자 인식 (MNIST). desktop/web 버전 |
| `task-manager/task-manager-main/` | 할 일 앱 (React + Vite + TypeScript) |
| `fridge-recipe-app/` | 냉장고 재료 인식·레시피 앱 (Streamlit) |
| `ai-dev-team/` | 에이전트 팀 실습: `empathy-diary/`(5000), `pdf-summary/`(5001) (Flask) |
| `mcp-practice/` | MCP 실습 기록과 쇼핑 리스트 앱 |
| `web-practice/` | 순수 HTML 웹 실습 (시작 페이지, 포트폴리오) |
| `docs/practice-log.md` | 실습 기록 (단계마다 무엇을 했는지 적는다) |
| `.claude/` | 서브에이전트(`agents/`), 커스텀 명령어(`commands/`), 스크립트(`scripts/`) |

## 실행·테스트 명령어

```bash
# 퀴즈: 서버 없이 index.html 을 열거나
cd information-processing-quiz && python -m http.server 8000      # http://localhost:8000

# 냉장고 앱
cd fridge-recipe-app
.venv\Scripts\streamlit run app.py                                 # http://localhost:8501
.venv\Scripts\python -m unittest test_recognition test_recipe_flow test_accounts test_ai_client test_app -v

# AI 앱 (두 앱이 가상환경 ai-dev-team/.venv 를 함께 씀)
cd ai-dev-team/empathy-diary && ..\.venv\Scripts\python server.py   # http://127.0.0.1:5000
cd ai-dev-team/pdf-summary   && ..\.venv\Scripts\python server.py   # http://127.0.0.1:5001
..\.venv\Scripts\python -m unittest test_server -v                  # 각 앱 폴더에서

# 할 일 앱
cd task-manager/task-manager-main && npm install && npm run dev
npm run build
```

가상환경(`.venv`)과 `node_modules`는 커밋하지 않습니다(`.gitignore`).

## 규칙

- **키·토큰은 `.env`에만 둔다.** 코드, 문서, 로그, 커밋, 화면에 키·토큰·모델 이름을 남기지 않는다. `.env`는 열거나 출력하지 않는다. `.env.example`만 커밋한다.
- **브라우저는 AI 서비스를 직접 부르지 않는다.** 서버(`/api/...`)만 키를 쓴다.
- **429(과다 요청)와 5xx는 한 번 재시도한 뒤**(20초 대기) 실패하면 키·원문 오류 없이 쉬운 안내 문구를 보여 준다. 사용자가 누르는 즉시 연속 호출하지 않는다.
- **`git add .` 금지.** 바꾼 파일을 경로로 지정해 `git add` 한다. 저장소 안에 중첩된 `ai-practice/` 폴더가 있으면 건드리지 않는다.
- 테스트는 가짜 응답으로 오프라인에서 돌린다. 실제 AI API를 테스트에서 호출하지 않는다.
- 가짜 데이터만 쓰고 실제 개인 정보는 넣지 않는다.
- 커밋 전에 키·토큰 점검을 하고, 테스트가 실패하면 다음 단계로 넘어가지 않는다.
- 커밋 메시지 끝에는 `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` 를 붙인다.
