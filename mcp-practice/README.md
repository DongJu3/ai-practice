# mcp-practice

MCP(Model Context Protocol) 서버 연동 실습 폴더입니다. 자세한 기록은 [practice-log.md](practice-log.md)를 보세요.

## 15~16강 결과

| 단계 | 사용 MCP | 한 일 | 결과 |
|---|---|---|---|
| 사전 점검 | (`claude mcp list`) | 5개 MCP 연결 확인 | 모두 연결됨 |
| 15-A | Notion | Claude Code 업데이트를 검색·요약해 노션 페이지로 저장 | 성공 (최신 2.1.340 기준) |
| 15-B | Notion, Sequential Thinking | 같은 주제를 일반 방식(약 16줄)과 5단계 추론(약 38줄)으로 구상해 각각 저장하고 비교 | 성공, 추론 쪽이 구조·측정·일정까지 포함 |
| 16-A | – | 쇼핑 리스트 앱 (추가·삭제·체크, 빈 입력 거절) | `shopping-list-app/shopping-list.html` |
| 16-B | Context7 | MDN 문서로 localStorage 읽기·저장 점검, 예외 처리와 탭 동기화 추가 | 앱 정상 동작 |
| 16-C | Playwright | 추가·체크·해제·삭제·새로고침·깨진 저장값 등 8개 항목 자동 테스트 | 8/8 통과, 스크린샷 4장 |
| 16-D | GitHub | 기존 저장소 같은 경로 업로드 확인, `git pull` 동기화. 보완으로 `github-mcp-test.md`를 MCP로 직접 생성 | 일치 확인 + MCP로 직접 쓰기까지 확인 |

앱 실행: `shopping-list-app/shopping-list.html` 을 브라우저로 열면 됩니다.
