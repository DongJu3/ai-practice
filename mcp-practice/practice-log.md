# MCP 실습 로그 (15~16강)

기준일: 2026-12-09. 키·토큰은 기록하지 않는다. 노션 링크는 쓰지 않는다.

## 사전 점검: MCP 연결 확인

`claude mcp list` 결과, 필요한 5개가 모두 연결됨(✔ Connected): notion, sequential-thinking, playwright, context7, github.
`/mcp`는 대화형 명령이라 직접 실행하지 못했고 `claude mcp list`로 대신 확인했다.

## 15-A 노션 MCP

- 사용 MCP: 웹 검색 + 공식 changelog 페이지 읽기 → Notion MCP(`notion-create-pages`)
- 요청: "클로드 코드의 업데이트, 변경 사항을 검색하고 요약해서 노션 MCP로 노션에 저장"
- 노션 페이지 제목: **클로드 코드 업데이트·변경 사항 요약**
- 생성 결과: 성공. 기존 페이지는 수정·삭제하지 않았고, 저장 위치를 정하지 않아 비공개 초안 페이지로 만들었다.
- 내용: 최신 버전 2.1.340(2026-12-08)부터 2.1.333까지 버전별 변경, 주간 다이제스트 3주분, 확인하지 못한 부분(2.1.338, 일부는 요약 기반) 표시.

## 15-B 순차적 추론 비교

목표: 웹 포트폴리오 방문자의 체류 시간을 두 배로 늘리는 전략

1. 일반 방식 → 노션 **체류 시간 늘리기** 생성 완료
2. Sequential Thinking MCP(5단계: 문제 정의 → 원인 분석 → 실행안·우선순위 → 측정 계획 → 종합) → 노션 **체류 시간 늘리기-체계적인 구상** 생성 완료
3. 비교 (내용이 있는 줄 수 기준, 빈 줄 제외)

| 항목 | 체류 시간 늘리기 (일반) | 체계적인 구상 (Sequential Thinking) |
|---|---|---|
| 줄 수 | 약 16줄 | 약 38줄 |
| 제목(목차) 구성 | 3개: 아이디어 / 측정 / 정리 | 6개 대제목 + 4개 소제목, 목차 블록 포함 |
| 구성 방식 | 아이디어 10개를 나열 | 문제 정의 → 원인 → 우선순위별 실행안 → 측정 → 로드맵 → 한계 |
| 근거 | 아이디어에 이유가 거의 없음 | 이탈 원인과 대응 전략을 표로 연결 |
| 측정 | "분석 도구로 비교" 한 줄 | 지표 5개, 기준선, 성공 판정 조건 |
| 일정 | 없음 | 4주 로드맵 |
| 위험 | 없음 | 헤맴과 관심의 구분, 표본 부족 |

정리: 일반 방식은 빠르고 아이디어가 많지만 순서와 근거가 약하다. Sequential Thinking은 문제를 쪼개고 앞 단계 결론을 다음 단계에 이어서 분량이 2배 이상이고, 바로 실행 가능한 계획이 나왔다. 대신 시간이 더 걸린다.

## 16-A 쇼핑 리스트 앱

- 파일: `mcp-practice/shopping-list-app/shopping-list.html` (파일 하나, 외부 라이브러리 없음)
- 기능: 아이템 추가 / 삭제 / 체크(삭선). 빈 입력과 공백만 입력은 "아이템 이름을 입력해 주세요."로 거절. 목록은 `localStorage`에 저장.
- 입력값은 `textContent`로만 화면에 넣어 HTML로 해석되지 않게 했다.

## 16-B Context7

- 사용 MCP: Context7 (라이브러리 `/mdn/content`, 질의: localStorage의 setItem 예외, getItem 반환값, storage 이벤트)
- 참고한 내용 (MDN):
  - `getItem()`은 키가 없으면 `null`을 돌려준다.
  - `setItem()`은 용량 초과나 사용자 거부 시 `QuotaExceededError`를 던진다. 문자열만 저장되므로 `JSON.stringify`가 필요하다.
  - `storage` 이벤트는 같은 저장소를 쓰는 다른 문서(다른 탭)에서만 발생한다.
- 바뀐 점:
  1. 읽기: `JSON.parse(getItem())`을 try/catch로 감싸고, 배열이 아니거나 항목 모양이 틀리면 버리고 빈 목록으로 시작 (이전에는 깨진 값이면 스크립트가 멈춤).
  2. 저장: `setItem`을 try/catch로 감싸 실패해도 앱은 계속 동작하고 "저장하지 못했어요" 안내를 표시.
  3. 다른 탭 동기화: `storage` 이벤트에서 목록을 다시 읽어 화면에 반영.
- 앱은 계속 동작한다 (16-C에서 추가·체크·삭제·새로고침 유지, 깨진 저장값 상태에서 시작을 확인).

## 16-C Playwright MCP

- 사용 MCP: Playwright (로컬 `python -m http.server`로 앱을 띄워 접속, 테스트 후 서버 종료)
- 결과: 모두 통과

| # | 확인 항목 | 결과 |
|---|---|---|
| 1 | 빈 입력으로 [추가] → 안내 문구 표시, 목록 0개 | 통과 |
| 2 | 사과·우유·빵 추가 → 3개가 순서대로 표시 | 통과 |
| 3 | 사과·우유 체크 → 삭선(`line-through`) 적용, 빵은 그대로 | 통과 |
| 4 | 사과 체크 해제 → 삭선 사라짐 | 통과 |
| 5 | 새로고침 → 사과(해제)·우유(체크)·빵 상태 유지 | 통과 |
| 6 | 우유 삭제 → 화면과 localStorage 모두 사과·빵만 남음, "전체 2개 · 남은 것 2개" | 통과 |
| 7 | 저장값을 깨뜨리고 새로고침 → 앱이 빈 목록으로 정상 시작 | 통과 |
| 8 | 공백만 입력 → 거절, 목록 0개 | 통과 |

- 스크린샷: `mcp-practice/shopping-list-app/screenshots/` 의 `01-added`, `02-checked`, `03-deleted`, `04-empty-rejected` (png)
- 첫 접속 때 콘솔에 favicon 404 오류가 하나 있어 `<link rel="icon" href="data:,">`를 추가했다. 이 한 줄 수정은 테스트 뒤에 넣어서 브라우저로 다시 확인하지는 않았다.
- 스크린샷이 처음에는 저장소 루트 `screenshots/`에 저장되어 지정 폴더로 옮겼다.
- `.playwright-mcp/` 폴더가 저장소 루트에 생겨 `.gitignore`에 추가했다.

## 16-D GitHub MCP

- 사용 MCP: GitHub (`get_file_contents`, `list_commits`) — 기존 저장소 `DongJu3/ai-practice`의 같은 경로 `mcp-practice/shopping-list-app/`. 새 저장소는 만들지 않았다.
- 올라갈 파일 목록 (5개): `shopping-list.html`, `screenshots/01-added.png`, `02-checked.png`, `03-deleted.png`, `04-empty-rejected.png`
- 불필요 파일 점검: `.env`·토큰·`.playwright-mcp` 없음 (`git ls-files` 확인, `.playwright-mcp/`는 `.gitignore`에 등록).
- **실습 지시와 다르게 진행한 점:** 이 파일들은 16-A~C 단계마다 `git push`로 이미 원격에 올라가 있었다. 같은 내용을 MCP로 다시 올리면 변경 없는 커밋이 되므로 파일 쓰기는 하지 않고, GitHub MCP로 원격 폴더를 조회해 파일 5개가 있는지와 `shopping-list.html`의 해시가 로컬과 같은지(`10306b2b…`) 확인했다.
- 동기화: `git fetch` 후 `git pull --ff-only` → "Already up to date", 충돌 없음, `main`이 `origin/main`과 일치.
- 올라간 커밋:
  - https://github.com/DongJu3/ai-practice/commit/67abb3d3c4967793688d08a2590458075766dd2d (앱 + localStorage 점검)
  - https://github.com/DongJu3/ai-practice/commit/cf1b00c7ec4cc2b740fb8a0f6f99e90cbe8789cd (Playwright 스크린샷)

### 16-D 보완: MCP로 직접 쓰기까지 확인

- 위 16-D에서는 파일이 이미 `git push`로 올라가 있어 MCP 쓰기를 하지 않았다. 이를 보완해 GitHub MCP(`create_or_update_file`)로 `DongJu3/ai-practice`의 `mcp-practice/github-mcp-test.md`를 새로 만들어 `main`에 올렸다 (같은 경로에 파일이 없음을 먼저 확인).
- 올리기 전에 파일 이름과 내용을 보여주고 진행했다. 내용: "이 파일은 GitHub MCP로 직접 올렸습니다. (2026-12-09)"
- 동기화: `git pull --ff-only`로 로컬에 반영, 충돌 없음, 로컬 파일 내용 일치.
- **MCP로 직접 쓰기까지 확인.**
- 커밋: https://github.com/DongJu3/ai-practice/commit/98799dfdcdb564e9253ab4e056a37a3e66ef71cb
