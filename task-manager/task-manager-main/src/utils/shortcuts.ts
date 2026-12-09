// 키보드 단축키 해석 (순수 함수: DOM 이벤트와 같은 모양의 값만 받는다)

export const PAGE_ORDER = ['dashboard', 'tasks', 'calendar', 'statistics', 'settings'] as const;

export type ShortcutAction =
  | { type: 'new-task' }
  | { type: 'navigate'; page: (typeof PAGE_ORDER)[number] }
  | { type: 'help' }
  | { type: 'close' };

export interface KeyEventLike {
  key: string;
  ctrlKey?: boolean;
  altKey?: boolean;
  metaKey?: boolean;
  isComposing?: boolean;
  target?: EventTarget | { tagName?: string; type?: string; isContentEditable?: boolean } | null;
}

export interface ShortcutState {
  modalOpen: boolean; // 할 일 추가·수정 창
  helpOpen: boolean; // 단축키 안내 창
}

// 화면에 보여 줄 단축키 목록
export const SHORTCUT_LIST: { keys: string; description: string }[] = [
  { keys: 'N', description: '새로운 할 일 추가' },
  { keys: '1 ~ 5', description: '대시보드 · 할 일 · 캘린더 · 통계 · 설정으로 이동' },
  { keys: '?', description: '단축키 안내 열기' },
  { keys: 'Esc', description: '열려 있는 창 닫기' },
];

const TYPING_TAGS = new Set(['TEXTAREA', 'SELECT']);
// 글자를 쓰는 칸이 아닌 input (체크박스 등): 포커스가 남아 있어도 단축키를 막지 않는다
const NON_TEXT_INPUT_TYPES = new Set(['checkbox', 'radio', 'button', 'submit', 'reset', 'range', 'file', 'color', 'image']);

const isTyping = (target: KeyEventLike['target']): boolean => {
  if (!target) return false;
  const element = target as { tagName?: string; type?: string; isContentEditable?: boolean };
  const tag = (element.tagName ?? '').toUpperCase();
  if (tag === 'INPUT') return !NON_TEXT_INPUT_TYPES.has((element.type ?? 'text').toLowerCase());
  return TYPING_TAGS.has(tag) || Boolean(element.isContentEditable);
};

export function resolveShortcut(event: KeyEventLike, state: ShortcutState): ShortcutAction | null {
  if (event.isComposing) return null; // 한글 입력 조합 중에는 반응하지 않는다

  // Esc 는 입력 칸에 커서가 있어도 열린 창을 닫는다
  if (event.key === 'Escape') return state.modalOpen || state.helpOpen ? { type: 'close' } : null;

  if (event.ctrlKey || event.altKey || event.metaKey) return null; // 브라우저 단축키와 겹치지 않게
  if (isTyping(event.target)) return null; // 글을 쓰는 중에는 반응하지 않는다
  if (state.modalOpen || state.helpOpen) return null;

  if (event.key === 'n' || event.key === 'N' || event.key === 'ㅜ') return { type: 'new-task' };
  if (event.key === '?') return { type: 'help' };

  const pageIndex = Number(event.key) - 1;
  if (/^[1-5]$/.test(event.key)) return { type: 'navigate', page: PAGE_ORDER[pageIndex] };

  return null;
}
