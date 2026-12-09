# AI Practice

목포대학교 **인공지능활용실습** 1~16강 실습 저장소입니다. 프로젝트마다 독립적으로 실행됩니다.
GitHub: `DongJu3/ai-practice` (기본 브랜치 `main`)

> 모든 예시 데이터·인물·계정은 가짜입니다. 실제 개인 정보는 들어 있지 않습니다.

---

## 프로젝트 요약

| 강의 | 프로젝트 | 한 줄 설명 | 기술 스택 | 상태 |
|---|---|---|---|---|
| 1강 | [web-practice/start-page](web-practice/start-page/) | 시계·검색·서울 날씨·뉴스·할 일 시작 페이지 | HTML/CSS/JS, Open-Meteo | 완료 |
| 2강 | [web-practice/portfolio](web-practice/portfolio/) | 가상 프리랜서 마케터 포트폴리오 (PRD 포함) | HTML/CSS/JS | 완료 |
| 3강 | [handwriting-recognition](handwriting-recognition/handwriting-recognition-main/) | 손글씨 숫자(MNIST) 인식, 데스크톱·웹 버전 | Python, TensorFlow/Keras, Flask | 코드·테스트 완료, 모델 학습은 직접 실행 필요 |
| 4~5강 | [task-manager](task-manager/task-manager-main/) | 할 일 앱, 키워드 자동 분류 | React, TypeScript, Vite, Tailwind, IndexedDB, Vitest | 완료 |
| 7~8강 | [information-processing-quiz](information-processing-quiz/) | 정보처리기사 필기 퀴즈, 게임 모드, 선생님 모드 | HTML/CSS/JS, localStorage | 완료 |
| 9·11·12강 | [fridge-recipe-app](fridge-recipe-app/) | 냉장고 사진·재료로 레시피 추천 | Python, Streamlit, OpenRouter | 완료 (강별 세부 대응은 교재 확인 필요) |
| 13강 | [.claude/agents](.claude/agents/) | 서브에이전트 3개와 냉장고 앱 개선 협업 | Claude Code 서브에이전트 | 완료 |
| 14강 | [ai-dev-team](ai-dev-team/) | 에이전트 5명 팀이 만든 공감 다이어리·PDF 요약 | Python, Flask, OpenRouter, pypdf | 완료 |
| 15~16강 | [mcp-practice](mcp-practice/) | MCP 5종 실습, 쇼핑 리스트 앱 | Notion·Sequential Thinking·Context7·Playwright·GitHub MCP | 완료 |

---

## 교재 체크리스트 (1~16강)

| 강 | 내용 | 위치 | 완료 | 비고 |
|---|---|---|---|---|
| 1 | 시작 페이지 | [web-practice/start-page](web-practice/start-page/) | ✅ | 아티팩트 대신 저장소의 정적 HTML |
| 2 | 포트폴리오 | [web-practice/portfolio](web-practice/portfolio/) | ✅ | PRD 먼저 작성, 허구 인물 |
| 3 | 손글씨 인식 + CLAUDE.md | [handwriting-recognition](handwriting-recognition/handwriting-recognition-main/), [CLAUDE.md](CLAUDE.md) | ✅ | 모델 학습·실제 정확도 확인은 직접 실행 필요 |
| 4 | 할 일 앱 | [task-manager](task-manager/task-manager-main/) | ✅ | **React로 구현** (교재의 단일 HTML 대신) |
| 5 | 자동 분류 | [task-manager](task-manager/task-manager-main/) | ✅ | 키워드 방식(순수 함수 + 단위 테스트) |
| 6 | 명령어 체험 | – | ➖ | **명령어 체험 중심이라 저장소 산출물 없음** |
| 7 | 상식 퀴즈 + CLAUDE.md | [information-processing-quiz](information-processing-quiz/) | ✅ | **상식 퀴즈 대신 정보처리기사 필기 퀴즈로 대체** |
| 8 | 퀴즈 확장, 커스텀 명령어 | [information-processing-quiz](information-processing-quiz/), [.claude/commands](.claude/commands/) | ✅ | 게임 모드 3종, `/quiz-validate`, `/quiz-range` 등 |
| 9 | 냉장고 앱(AI 연동 시작) | [fridge-recipe-app](fridge-recipe-app/) | ✅ | 교재의 강 번호와 단계의 대응은 확인 필요 |
| 10 | Obsidian 작업 | – | ➖ | **외부 앱(Obsidian) 작업이라 저장소 실습에서 제외** |
| 11 | 냉장고 앱(재료 인식·PRD) | [fridge-recipe-app](fridge-recipe-app/) | ✅ | 교재의 강 번호와 단계의 대응은 확인 필요 |
| 12 | 냉장고 앱(레시피·계정·대시보드) | [fridge-recipe-app](fridge-recipe-app/) | ✅ | 교재의 강 번호와 단계의 대응은 확인 필요 |
| 13 | 서브에이전트 | [.claude/agents](.claude/agents/), [docs/practice-log.md](docs/practice-log.md) | ✅ | 3개 에이전트로 냉장고 앱 개선 |
| 14 | 에이전트 팀 | [ai-dev-team](ai-dev-team/) | ✅ | 서버가 `.env`를 읽는 방식 |
| 15 | MCP 1 (Notion, Sequential Thinking) | [mcp-practice](mcp-practice/) | ✅ | |
| 16 | MCP 2 (Context7, Playwright, GitHub) | [mcp-practice](mcp-practice/) | ✅ | GitHub MCP는 기존 저장소에 올림 |

실습 기록: [docs/practice-log.md](docs/practice-log.md) · MCP 기록: [mcp-practice/practice-log.md](mcp-practice/practice-log.md) · 스크린샷: [SCREENSHOTS.md](SCREENSHOTS.md)

---

## 교재와 다르게 한 부분

- **OpenRouter 무료 모델 사용, 429 재시도 규칙:** 무료 모델은 공유 한도 때문에 429가 자주 납니다. 429와 5xx는 20초 기다린 뒤 한 번만 다시 시도하고, 그래도 실패하면 키·원문 오류 없이 쉬운 안내 문구를 보여 줍니다. 사용자가 누르는 즉시 연속 호출하지 않습니다.
- **14강 앱은 로컬 서버 방식:** 키 노출을 막으려고 `index.html` 단일 파일 대신 로컬 서버(`server.py`)가 `.env`를 읽고, 브라우저는 `/api/...`만 호출합니다.
- **서브에이전트 모델 선택:** 읽기 전용·역할이 분명한 에이전트는 `sonnet`, 수정 작업 에이전트(`performance-optimizer`, `ux-design-advisor`)는 `inherit`로 지정했습니다(`.claude/agents/*.md`의 `model`).
- **데모 계정은 실제 인증이 아님:** 냉장고 앱의 `demo1`/`demo2`는 공개된 연습용 계정이며 보안 기능이 아닙니다.
- **16강 GitHub MCP는 기존 저장소에 올림:** 새 저장소를 만들지 않고 이 저장소의 `mcp-practice/`에 올렸습니다.
- **시작 페이지·포트폴리오는 정적 HTML:** 아티팩트 대신 저장소의 `web-practice/`에 순수 HTML/CSS/JS로 만들었습니다.
- **7~8강은 정보처리기사 퀴즈로 대체**, **4강은 React로 구현**, **6강은 명령어 체험 중심**, **10강은 외부 앱 작업이라 제외**했습니다(위 체크리스트 참고).

---

## 보안 메모

- `.env`는 깃에 올리지 않습니다(`.gitignore`). 저장소에는 `.env.example`만 있습니다.
- 키·토큰·모델 이름은 코드, 문서, 로그, 커밋, 화면에 남기지 않습니다. 모델은 `.env`의 `IMAGE_MODEL` / `TEXT_MODEL`로만 지정합니다.
- 브라우저는 AI 서비스를 직접 부르지 않습니다. 서버(`/api/...`)만 키를 씁니다.
- 테스트는 가짜 응답으로 오프라인에서 돌립니다. 실제 AI API를 테스트에서 호출하지 않습니다.
- 커밋 전에 키·토큰 점검을 하고, `git add .` 대신 파일 경로를 지정해 추가합니다.

---

## 실행 요약

```bash
# 시작 페이지·포트폴리오: index.html 을 브라우저로 열기 (web-practice/)
# 퀴즈
cd information-processing-quiz && python -m http.server 8000      # http://localhost:8000
# 할 일 앱
cd task-manager/task-manager-main && npm install && npm run dev
# 냉장고 앱
cd fridge-recipe-app && .venv\Scripts\streamlit run app.py        # http://localhost:8501
# AI 앱 (공유 가상환경 ai-dev-team/.venv)
cd ai-dev-team/empathy-diary && ..\.venv\Scripts\python server.py # http://127.0.0.1:5000
cd ai-dev-team/pdf-summary   && ..\.venv\Scripts\python server.py # http://127.0.0.1:5001
```

필요한 것: Python 3.8+, Node.js 22.12+(할 일 앱 테스트 도구 기준), Git, 최신 브라우저. 프로젝트별 자세한 방법은 각 폴더의 README를 보세요.

---

## 디렉터리 구조 (주요 폴더)

```
ai-practice/
├── README.md, CLAUDE.md, SCREENSHOTS.md   # 이 문서, 작업 규칙, 스크린샷 목록
├── .claude/                               # agents/ 서브에이전트, commands/ 커스텀 명령어, scripts/
├── docs/                                  # practice-log.md 실습 기록
├── web-practice/                          # 1~2강 시작 페이지, 포트폴리오 (정적 HTML)
├── handwriting-recognition/               # 3강 손글씨 인식 (desktop_version, web_version)
├── task-manager/task-manager-main/        # 4~5강 할 일 앱 (React + Vite)
├── information-processing-quiz/           # 7~8강 정보처리기사 퀴즈
├── fridge-recipe-app/                     # 9~12강 냉장고 레시피 앱 (Streamlit)
├── ai-dev-team/                           # 14강 공감 다이어리, PDF 요약 (Flask)
└── mcp-practice/                          # 15~16강 MCP 실습, 쇼핑 리스트 앱
```

---

## 라이선스·개발자

학습 목적으로 만든 저장소입니다. 개발자: Dongju Kim
